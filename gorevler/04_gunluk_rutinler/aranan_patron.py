from gorevler.temel_gorev import TemelGorev


class ArananPatron(TemelGorev):
    ad = "Aranan Patron"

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
    def _en_sol_turuncu_kilic_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.22), int(h * 0.45), int(w * 0.72), int(h * 0.74)
        alan = kare[y1:y2, x1:x2]
        if alan.size == 0:
            return None
        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        turuncu = cv2.inRange(hsv, np.array([4, 130, 150]), np.array([24, 255, 255]))
        turuncu = cv2.morphologyEx(turuncu, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(turuncu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        adaylar = []
        min_alan = int(w * h * 0.0018)
        for k in konturlar:
            if cv2.contourArea(k) < min_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if 0.055 * w <= bw <= 0.16 * w and 0.03 * h <= bh <= 0.10 * h:
                adaylar.append((int(x1 + bx + bw // 2), int(y1 + by + bh // 2)))
        if not adaylar:
            return None
        adaylar.sort(key=lambda pt: pt[0])
        return adaylar[0]

    @staticmethod
    def _mavi_buton_bul(kare, y1_r: float, y2_r: float):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.28), int(h * y1_r), int(w * 0.72), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mavi = cv2.inRange(hsv, np.array([90, 130, 140]), np.array([116, 255, 255]))
        if cv2.countNonZero(mavi) / max(1, roi.shape[0] * roi.shape[1]) < 0.18:
            return None
        ys, xs = np.where(mavi > 0)
        return int(x1 + xs.mean()), int(y1 + ys.mean())

    def _roi_bas(self, kare, hedefler: list, x1_r: float, y1_r: float, x2_r: float, y2_r: float, etiket: str) -> bool:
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
                self.girdi.dokun(x1 + konum[0], y1 + konum[1], f'[PATRON] "{eslesen}" -> {etiket}')
                return True
        return False

    def _patron_sayfasini_ac(self) -> bool:
        for deneme in range(3):
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False
            if self.ocr.metin_bul(kare, ["Aranan Patrona", "Kod ", "Sunucu Saatinde"], bolge=None, kontrast_yedek=True)[0]:
                return True

            if self._roi_bas(kare, ["Aranan Patron", "Aranan", "Patron"], 0.0, 0.04, 1.0, 0.22, "Aranan Patron sekmesi"):
                self.bekle(10.0, 10.5)
                return True

            h, w = kare.shape[:2]
            ust_alan = (0, int(h * 0.04), w, int(h * 0.22))
            konum, _ = self.sablon.karede_bul(kare, "aranan_patron.png", esik=0.66, bolge=ust_alan, coklu_olcek=True)
            if konum:
                self.girdi.dokun(konum[0], konum[1], "[PATRON] Aranan Patron sekmesi")
                self.bekle(10.0, 10.5)
                return True

            if deneme == 0:
                for rx in (0.72, 0.50):
                    self.girdi.oran_dokun(rx, 0.105, "[PATRON] Etkinlik sekmesi")
                    self.bekle(10.0, 10.5)
                    k2 = self.adb.ekran_goruntusu_al(zorla=True)
                    if k2 is not None and self.ocr.metin_bul(k2, ["Aranan Patrona", "Kod ", "Sunucu Saatinde"], bolge=None, kontrast_yedek=True)[0]:
                        return True
            elif deneme == 1:
                self.girdi.oran_kaydir(0.75, 0.11, 0.15, 0.11, 320, "Etkinlik Sekmeleri Kaydır")
                self.bekle(10.0, 10.5)
        return False

    def calistir(self):
        self.log("=== Aranan Patron Saldırısı ===")
        self._kayit_sayisi = 0
        if self.envanter is not None:
            self.envanter.dusuk_enerji_kontrol()

        kare_bas = self.adb.ekran_goruntusu_al(zorla=True)
        etkinlik_ok = self._roi_bas(kare_bas, ["Etkinlikler", "Etkinlik"], 0.0, 0.05, 1.0, 0.45, "Etkinlikler")
        if not etkinlik_ok and not self.akilli_tikla(
            sablonlar=["patron_ikon.png", "etkinlikler.png", "etkinlik.png"],
            metin="Etkinlikler",
            bolge="ust",
            esik=0.72,
            sure_sn=2.0,
            coklu_olcek=True,
        ):
            self.log("[PATRON] Etkinlik ikonu bulunamadı.")
            self._hata_kaydet("patron_etkinlik_yok")
            return False
        self.bekle(10.0, 10.5)

        if not self._patron_sayfasini_ac():
            self.log("[PATRON] Aranan Patron sekmesi açılamadı.")
            self._hata_kaydet("patron_sekme_yok")
            self.sifirla.ana_ekrana_don(3)
            return False

        kare_p = self.adb.ekran_goruntusu_al(zorla=True)
        git_basildi = self._roi_bas(kare_p, ["Git", "Meydan Oku", "Saldır"], 0.22, 0.78, 0.78, 0.97, "Git")
        if not git_basildi:
            git_mavi = self._mavi_buton_bul(kare_p, 0.84, 0.97)
            if git_mavi:
                self.girdi.dokun(git_mavi[0], git_mavi[1], "[PATRON] Git butonu")
                git_basildi = True
        if not git_basildi:
            self._hata_kaydet("patron_git_yok")
            self.sifirla.ana_ekrana_don(3)
            return False

        self.bekle(10.0, 10.5)
        kare_dunya = self.adb.ekran_goruntusu_al(zorla=True)
        kilic = self._en_sol_turuncu_kilic_bul(kare_dunya)
        if kilic:
            self.girdi.dokun(kilic[0], kilic[1], "[PATRON] Saldırı Kılıcı (⚔)")
        else:
            if not self._roi_bas(kare_dunya, ["Saldır", "Meydan Oku"], 0.20, 0.42, 0.75, 0.75, "Saldır"):
                self.girdi.oran_dokun(0.42, 0.59, "[PATRON] Saldırı alanı")

        self.bekle(10.0, 10.5)
        kare_y = self.adb.ekran_goruntusu_al(zorla=True)
        yuruyus_ok = self._roi_bas(kare_y, ["Yürüyüş", "Saldır", "Gönder"], 0.20, 0.66, 0.85, 0.90, "Yürüyüş")
        if not yuruyus_ok:
            mavi_y = self._mavi_buton_bul(kare_y, 0.68, 0.82)
            if mavi_y:
                self.girdi.dokun(mavi_y[0], mavi_y[1], "[PATRON] Yürüyüş butonu")
                yuruyus_ok = True

        if yuruyus_ok:
            self.bekle(10.0, 10.5)
            if self.envanter is not None and self.envanter.enerji_popup_coz():
                self.bekle(10.0, 10.5)
            self.saldiri_bildir()
        else:
            self._hata_kaydet("patron_yuruyus_yok")

        self.sifirla.ana_ekrana_don(4)
        return yuruyus_ok
