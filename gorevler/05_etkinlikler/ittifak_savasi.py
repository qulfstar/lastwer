from gorevler.temel_gorev import TemelGorev


class IttifakSavasi(TemelGorev):
    ad = "İttifak Savaşı"

    def _hata_kaydet(self, etiket: str):
        if not self.ayarlar.get("kurallar", {}).get("hata_ekrani_kaydet", True):
            return
        if getattr(self, "_kayit_sayisi", 0) >= 4:
            return
        self._kayit_sayisi = getattr(self, "_kayit_sayisi", 0) + 1
        try:
            self.sifirla.hata_ekrani_kaydet(etiket)
        except Exception:
            pass

    @staticmethod
    def _renkli_buton_bul(kare, y1_r: float, y2_r: float, renk: str = "mavi"):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.20), int(h * y1_r), int(w * 0.85), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        if renk == "yesil":
            mask = cv2.inRange(hsv, np.array([38, 95, 95]), np.array([86, 255, 255]))
        elif renk == "turuncu":
            mask = cv2.inRange(hsv, np.array([6, 145, 195]), np.array([22, 255, 255]))
        else:
            mask = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < int(w * h * 0.0035):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if bw < int(w * 0.14) or bh < int(h * 0.028):
                continue
            if alan_px > en_buyuk:
                en_buyuk = alan_px
                en_iyi = (int(x1 + bx + bw // 2), int(y1 + by + bh // 2))
        return en_iyi

    def _roi_metin_bas(self, kare, hedefler: list, x1_r: float, y1_r: float, x2_r: float, y2_r: float, aciklama: str) -> bool:
        if kare is None:
            return False
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * x1_r), int(h * y1_r), int(w * x2_r), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return False
        for mod in (0, 2, 1):
            kutular = self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.20, kontrast=mod)
            konum, eslesen = self.ocr._kutularda_ara(kutular, hedefler)
            if konum:
                self.girdi.dokun(x1 + konum[0], y1 + konum[1], f'[SAVAŞ] "{eslesen}" -> {aciklama}')
                return True
        return False

    def _ittifak_savasi_ac(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if self._roi_metin_bas(kare, ["İttifak Savaşı", "Savaş"], 0.05, 0.10, 0.95, 0.90, "İttifak Savaşı"):
            self.bekle(10.0, 10.5)
            return True

        konum_s, _ = self.sablon.karede_bul(kare, "ittifak_savasi.png", esik=0.70, coklu_olcek=True)
        if not konum_s:
            konum_s, _ = self.sablon.karede_bul(kare, "ittifaksavasi.png", esik=0.70, coklu_olcek=True)
        if konum_s:
            self.girdi.dokun(konum_s[0], konum_s[1], "[SAVAŞ] İttifak Savaşı ikonu")
            self.bekle(10.0, 10.5)
            return True

        # İttifak menüsüne girip İttifak Savaşı kartını dene
        self.girdi.oran_dokun(0.415, 0.945, "[SAVAŞ] İttifak menüsü açılıyor")
        self.bekle(10.0, 10.5)
        kare_itf = self.adb.ekran_goruntusu_al(zorla=True)
        if self._roi_metin_bas(kare_itf, ["İttifak Savaşı", "Savaş"], 0.05, 0.35, 0.95, 0.94, "İttifak Savaşı"):
            self.bekle(10.0, 10.5)
            return True
        return False

    def calistir(self, tur: int = 4):
        self.log(f"=== İttifak Savaşı ({tur} Tur) ===")
        self._kayit_sayisi = 0
        basarili = 0

        for i in range(1, tur + 1):
            if not self.aktif_mi():
                break
            self.log(f"[SAVAŞ] Tur {i}/{tur}")
            if not self._ittifak_savasi_ac():
                self.log("[SAVAŞ] Etkinlik ekranı açılamadı, durduruluyor.")
                self._hata_kaydet("savas_acilmadi")
                break

            kare_katil = self.adb.ekran_goruntusu_al(zorla=True)
            katil_basildi = self._roi_metin_bas(kare_katil, ["Katıl", "Ralliye Katıl", "Saldır", "Savaşa Katıl"], 0.10, 0.14, 0.95, 0.85, "Katıl")
            if not katil_basildi:
                renk_katil = self._renkli_buton_bul(kare_katil, 0.18, 0.78, renk="yesil") or self._renkli_buton_bul(kare_katil, 0.18, 0.78, renk="turuncu")
                if renk_katil:
                    self.girdi.dokun(renk_katil[0], renk_katil[1], "[SAVAŞ] Renkli Katıl butonu")
                    katil_basildi = True
            if not katil_basildi:
                self.log("[SAVAŞ] Katıl butonu bulunamadı.")
                self._hata_kaydet("savas_katil_yok")
                break
            self.bekle(10.0, 10.5)

            kare_yuru = self.adb.ekran_goruntusu_al(zorla=True)
            yuru_basildi = self._roi_metin_bas(kare_yuru, ["Yürüyüş", "Saldır", "Gönder"], 0.18, 0.68, 0.90, 0.92, "Yürüyüş")
            if not yuru_basildi:
                mavi = self._renkli_buton_bul(kare_yuru, 0.68, 0.92, renk="mavi") or self._renkli_buton_bul(kare_yuru, 0.68, 0.92, renk="turuncu")
                if mavi:
                    self.girdi.dokun(mavi[0], mavi[1], "[SAVAŞ] Renkli Yürüyüş butonu")
                    yuru_basildi = True
            if yuru_basildi:
                basarili += 1
                self.saldiri_bildir()
                self.bekle(10.0, 10.5)

        self.sifirla.ana_ekrana_don(3)
        return basarili > 0
