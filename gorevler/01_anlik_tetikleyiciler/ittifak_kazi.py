from gorevler.temel_gorev import TemelGorev


class IttifakKazi(TemelGorev):
    ad = "İttifak Kazısı"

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
    def _renkli_topla_butonu_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.22), int(h * 0.70), int(w * 0.78), int(h * 0.92)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        for lo, hi in (
            (np.array([38, 95, 95]), np.array([86, 255, 255])),
            (np.array([92, 130, 140]), np.array([115, 255, 255])),
        ):
            mask = cv2.inRange(hsv, lo, hi)
            if cv2.countNonZero(mask) / max(1, roi.shape[0] * roi.shape[1]) >= 0.20:
                ys, xs = np.where(mask > 0)
                return int(x1 + xs.mean()), int(y1 + ys.mean())
        return None

    def calistir(self):
        self.log("=== Anlık İttifak Kazısı Kontrolü ===")
        self._kayit_sayisi = 0
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False

        h, w = kare.shape[:2]
        konum = None
        etiket = ""
        alt_roi = kare[int(h * 0.50):int(h * 0.94), 0:w]
        if alt_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(alt_roi, bolge=None, min_skor=0.22, kontrast=mod)
                k, eslesen = self.ocr._kutularda_ara(kutular, ["İttifak Kazısı", "Kazı", "Hazine Kazısı"])
                if k:
                    konum = (k[0], int(h * 0.50) + k[1])
                    etiket = f'[OCR:"{eslesen}"]'
                    break

        if not konum:
            konum, etiket = self.karede_akilli_bul(
                kare,
                sablonlar=["dig_chat.png", "kazi_ikon.png"],
                bolge="alt",
                esik=0.72,
                coklu_olcek=True,
            )

        if not konum:
            self.log("[KAZI] Aktif kazı bildirimi görülmedi.")
            return False

        self.girdi.dokun(konum[0], konum[1], f"[KAZI] {etiket} İttifak Kazısı açılıyor")
        self.bekle(10.0, 10.5)

        kare_sonra = self.adb.ekran_goruntusu_al(zorla=True)
        if kare_sonra is None:
            return True

        roi_buton = kare_sonra[int(h * 0.66):int(h * 0.94), int(w * 0.16):int(w * 0.84)]
        tiklandi = False
        if roi_buton.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(roi_buton, bolge=None, min_skor=0.20, kontrast=mod)
                k_btn, eslesen = self.ocr._kutularda_ara(kutular, ["Topla", "Tümünü Al", "Kaz", "Al", "Katıl"])
                if k_btn:
                    self.girdi.dokun(int(w * 0.16) + k_btn[0], int(h * 0.66) + k_btn[1], f'[KAZI] "{eslesen}" basıldı')
                    tiklandi = True
                    break

        if not tiklandi:
            renk_btn = self._renkli_topla_butonu_bul(kare_sonra)
            if renk_btn:
                self.girdi.dokun(renk_btn[0], renk_btn[1], "[KAZI] Renkli Kaz/Topla butonu basıldı")
                tiklandi = True

        if tiklandi:
            self.bekle(10.0, 10.5)
        else:
            self._hata_kaydet("kazi_buton_bulunamadi")
        return True
