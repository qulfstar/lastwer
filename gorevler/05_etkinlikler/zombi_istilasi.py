import json
import os
from gorevler.temel_gorev import TemelGorev


class ZombiIstilasi(TemelGorev):
    ad = "Zombi İstilası"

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
    def _renkli_buton_bul(kare, y1_r: float, y2_r: float):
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
        for lo, hi in (
            (np.array([92, 130, 140]), np.array([115, 255, 255])),
            (np.array([6, 145, 195]), np.array([22, 255, 255])),
            (np.array([38, 95, 95]), np.array([86, 255, 255])),
        ):
            mask = cv2.inRange(hsv, lo, hi)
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
            if en_iyi:
                return en_iyi
        return None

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
                self.girdi.dokun(x1 + konum[0], y1 + konum[1], f'[ZOMBİ] "{eslesen}" -> {aciklama}')
                return True
        return False

    def calistir(self):
        self.log("=== Zombi İstilası Kontrolü ===")
        self._kayit_sayisi = 0
        if self.envanter is not None:
            self.envanter.dusuk_enerji_kontrol()

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        etkinlik_acildi = self._roi_metin_bas(kare, ["Zombi İstilası", "Zombi"], 0.05, 0.10, 0.95, 0.88, "Zombi İstilası")
        if not etkinlik_acildi and self.akilli_tikla(
            sablonlar=["Zombi_istilasi.png", "Zombiistilasi.png", "zombi_istilasi.png"],
            metin="Zombi İstilası",
            esik=0.72,
            sure_sn=2.0,
            coklu_olcek=True,
            ocr_oncelik=True,
        ):
            etkinlik_acildi = True

        if etkinlik_acildi:
            self.bekle(10.0, 10.5)
            kare_saldir = self.adb.ekran_goruntusu_al(zorla=True)
            saldir_basildi = self._roi_metin_bas(kare_saldir, ["Saldır", "Meydan Oku", "Git"], 0.18, 0.62, 0.85, 0.94, "Saldır")
            if not saldir_basildi:
                renk_btn = self._renkli_buton_bul(kare_saldir, 0.66, 0.94)
                if renk_btn:
                    self.girdi.dokun(renk_btn[0], renk_btn[1], "[ZOMBİ] Renkli Saldır butonu")
                    saldir_basildi = True

            if saldir_basildi:
                self.bekle(10.0, 10.5)
                kare_yuru = self.adb.ekran_goruntusu_al(zorla=True)
                yuru_basildi = self._roi_metin_bas(kare_yuru, ["Yürüyüş", "Gönder", "Saldır"], 0.18, 0.66, 0.88, 0.94, "Yürüyüş")
                if not yuru_basildi:
                    renk_yuru = self._renkli_buton_bul(kare_yuru, 0.68, 0.92)
                    if renk_yuru:
                        self.girdi.dokun(renk_yuru[0], renk_yuru[1], "[ZOMBİ] Renkli Yürüyüş butonu")
                        yuru_basildi = True

                if yuru_basildi:
                    self.bekle(10.0, 10.5)
                    if self.envanter is not None and self.envanter.enerji_popup_coz():
                        self.bekle(10.0, 10.5)
                        kare_tekrar = self.adb.ekran_goruntusu_al(zorla=True)
                        if not self._roi_metin_bas(kare_tekrar, ["Yürüyüş", "Gönder"], 0.18, 0.66, 0.88, 0.94, "Yürüyüş tekrar"):
                            renk_t = self._renkli_buton_bul(kare_tekrar, 0.68, 0.92)
                            if renk_t:
                                self.girdi.dokun(renk_t[0], renk_t[1], "[ZOMBİ] Yürüyüş tekrar")
                        self.bekle(10.0, 10.5)
                    self.saldiri_bildir()
                    self.sifirla.ana_ekrana_don(3)
                    return True
            self._hata_kaydet("zombi_istilasi_buton_yok")
            self.sifirla.ana_ekrana_don(3)

        # Yedek: Kullanıcı özel makro_zombiistila.json eklediyse çalıştır
        yol = os.path.join(self.kok_dizin, "makro_zombiistila.json")
        if not os.path.exists(yol):
            self.log("[ZOMBİ] Etkinlik butonu veya makro_zombiistila.json bulunamadı.")
            return False

        with open(yol, "r", encoding="utf-8") as f:
            adimlar = json.load(f)
        self.log(f"[Zombi İstilası] {len(adimlar)} adımlık kayıt çalıştırılıyor...")
        for idx, adim in enumerate(adimlar, 1):
            if not self.aktif_mi():
                break
            if not self.girdi.bekle_sabit(adim.get("wait", 10.0)):
                break
            tur = adim.get("type", "tap")
            if tur == "swipe":
                self.girdi.kaydir(adim["x1"], adim["y1"], adim["x2"], adim["y2"], adim.get("duration", 300), f"Zombi İstilası ({idx})")
            elif tur == "image":
                self.akilli_tikla(sablonlar=[adim["template"]], esik=float(adim.get("threshold", 0.78)), sure_sn=float(adim.get("timeout", 8.0)))
            else:
                self.girdi.dokun(adim["x"], adim["y"], f"Zombi İstilası ({idx}/{len(adimlar)})")
        self.saldiri_bildir()
        return True
