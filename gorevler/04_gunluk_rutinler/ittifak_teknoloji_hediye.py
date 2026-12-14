import re
import time
from gorevler.temel_gorev import TemelGorev


class IttifakTeknolojiHediye(TemelGorev):
    ad = "İttifak Hediye, Yardım & Teknoloji"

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

    def _ittifak_ici_mi(self, kare) -> bool:
        if kare is None:
            return False
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        if (
            self.sablon.karede_bul(kare, "dunya_butonu.png", esik=0.72, coklu_olcek=True)[0]
            or self.sablon.karede_bul(kare, "us.png", esik=0.72, coklu_olcek=True)[0]
            or self.sablon.karede_bul(kare, "buyutec.png", esik=0.72, coklu_olcek=True)[0]
        ):
            return False

        if self.ocr.metin_bul(
            kare,
            ["İttifak Hediyeleri", "İttifak Yardımı", "İttifak Teknolojisi", "İttifak Mağazası", "İttifak Savaşı"],
            bolge=None,
            kontrast_yedek=True,
        )[0]:
            return True
        return self.algilayici.tespit_et(kare) == EkranDurumu.ITTIFAK

    def ittifak_ac(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if self._ittifak_ici_mi(kare):
            return True

        for deneme in range(2):
            kare_simdi = self.adb.ekran_goruntusu_al(zorla=True)
            if kare_simdi is None:
                return False

            if self.ocr.metin_bul(kare_simdi, ["Sohbet", "Bir mesaj gönder"], bolge=None, kontrast_yedek=False)[0]:
                self.girdi.oran_dokun(0.0889, 0.9302, "[İTTİFAK] Açık kalan Sohbet kapatılıyor")
                self.bekle(1.2, 1.5)

            self.girdi.oran_dokun(0.913, 0.700, "[İTTİFAK] İttifak ana ekranı açılıyor -> (493, 672)")
            self.bekle(2.0, 2.5)
            kare_son = self.adb.ekran_goruntusu_al(zorla=True)
            if self._ittifak_ici_mi(kare_son):
                return True
            if deneme == 0:
                self.sifirla.ana_ekrana_don(3)

        self.log("[İTTİFAK] İttifak menüsü açılamadı.")
        self._hata_kaydet("ittifak_acilmadi")
        return False

    def _roi_bas(self, kare, hedefler: list, x1_r: float, y1_r: float, x2_r: float, y2_r: float, etiket: str) -> bool:
        if kare is None:
            return False
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * x1_r), int(h * y1_r), int(w * x2_r), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return False
        for mod in (0, 2):
            kutular = self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.20, kontrast=mod)
            konum, eslesen = self.ocr._kutularda_ara(kutular, hedefler)
            if konum:
                self.girdi.dokun(x1 + konum[0], y1 + konum[1], f'[İTTİFAK] "{eslesen}" ({etiket})')
                return True
        return False

    def _sag_yesil_buton_konum(self, kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.52), int(h * 0.705), int(w * 0.88), int(h * 0.82)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([38, 95, 90]), np.array([88, 255, 255]))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < int(w * h * 0.004):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if bw < int(w * 0.16) or bh < int(h * 0.030):
                continue
            if alan_px > en_buyuk:
                en_buyuk = alan_px
                en_iyi = (int(x1 + bx + bw // 2), int(y1 + by + bh // 2))
        return en_iyi

    def _teknoloji_penceresi_acik_mi(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        if self._sag_yesil_buton_konum(kare) is not None:
            return True
        return bool(self.ocr.metin_bul(kare, ["Bağış ödülü", "Sınırsız Deneme", "Kalan bağış"], bolge="alt", kontrast_yedek=False)[0])

    def _onerilen_teknoloji_tikla(self) -> bool:
        if self._teknoloji_penceresi_acik_mi():
            return True

        for deneme in range(2):
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False
            h, w = kare.shape[:2]

            basparmak_konum, _ = self.sablon.karede_bul(kare, "basparmak.png", esik=0.68, coklu_olcek=True)
            if basparmak_konum:
                tx = min(int(w * 0.88), basparmak_konum[0] + int(w * 0.06))
                ty = min(int(h * 0.76), basparmak_konum[1] + int(h * 0.05))
                self.girdi.dokun(tx, ty, "[TEKNOLOJİ] Önerilen kartı")
                self.bekle(1.5, 2.0)
                if self._teknoloji_penceresi_acik_mi():
                    return True

            if self._roi_bas(kare, ["Önerilen", "Tavsiye Edilen"], 0.08, 0.18, 0.92, 0.80, "Önerilen"):
                self.bekle(1.5, 2.0)
                if self._teknoloji_penceresi_acik_mi():
                    return True

            if deneme == 0:
                self.girdi.kaydir(w // 2, int(h * 0.65), w // 2, int(h * 0.40), 350)
                self.bekle(1.2, 1.5)

        self.log("[TEKNOLOJİ] Bağış penceresi açılabilen teknoloji düğümü bulunamadı.")
        self._hata_kaydet("teknoloji_dugum_yok")
        return False

    def _bagis_yap_dongusu(self):
        yapilan = 0
        for _ in range(30):
            if not self.aktif_mi():
                break
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            yesil_buton = self._sag_yesil_buton_konum(kare)
            if not yesil_buton:
                if yapilan > 0:
                    self.log("[TEKNOLOJİ] Altın bağış hakkı doldu, elmas harcamamak için durduruldu.")
                else:
                    self.log("[TEKNOLOJİ] Altın bağış butonu bulunamadı veya hakkı dolu.")
                break
            self.girdi.dokun(yesil_buton[0], yesil_buton[1], "[TEKNOLOJİ] Altın Bağış Yap")
            yapilan += 1
            time.sleep(0.35)

    def _teknoloji_ekranindan_cik(self):
        self.girdi.oran_dokun(0.15, 0.15, "[TEKNOLOJİ] Bağış penceresi kapatılıyor")
        self.bekle(1.0, 1.3)
        self.girdi.oran_dokun(0.0889, 0.9302, "[TEKNOLOJİ] Teknoloji ağacından çıkılıyor -> (48, 893)")
        self.bekle(1.2, 1.5)

    def _tumunu_al_tikla(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        hedefler = ["Tümünü Al", "Hepsini Topla", "Tümünü Topla", "Hepsini Al", "Ücretsiz Al", "Ödülü Al"]
        if self._roi_bas(kare, hedefler, 0.10, 0.50, 0.90, 0.95, "Tümünü Al"):
            return True
        if self.akilli_tikla(metin=hedefler, sablonlar=["tumunu_al.png", "tmn_al.png"], bolge="alt", esik=0.70, sure_sn=1.0, coklu_olcek=True, ocr_oncelik=True):
            return True
        return False

    def _hediye_odul_kapat(self):
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if self._roi_bas(kare, ["Devam Et", "Tamam", "Kapat"], 0.15, 0.60, 0.85, 0.95, "Ödül Kapat"):
            self.bekle(1.2, 1.5)

    def _hediye_rutini_yurut(self):
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if not self._roi_bas(kare, ["İttifak Hediyeleri", "Hediyeler"], 0.05, 0.45, 0.95, 0.96, "Hediye"):
            if not self.akilli_tikla(metin=["İttifak Hediyeleri"], sablonlar=["ittifakhediyeleri.png", "hediyeler_btn.png"], bolge="alt", sure_sn=1.5, ocr_oncelik=True):
                return False
        self.bekle(1.5, 1.8)

        if self._tumunu_al_tikla():
            self.bekle(1.2, 1.5)
            self._hediye_odul_kapat()

        kare_p = self.adb.ekran_goruntusu_al(zorla=True)
        if self._roi_bas(kare_p, ["Premium"], 0.45, 0.08, 0.95, 0.25, "Premium"):
            self.bekle(1.2, 1.5)
            if self._tumunu_al_tikla():
                self.bekle(1.2, 1.5)
                self._hediye_odul_kapat()
        return True

    def hediye_topla(self):
        self.log("=== İttifak Hediyeleri Başlıyor ===")
        self._kayit_sayisi = 0
        if not self.ittifak_ac():
            return False
        self._hediye_rutini_yurut()
        self.girdi.oran_dokun(0.0889, 0.9302, "[İTTİFAK] Hediyelerden geri dönülüyor")
        self.bekle(1.2, 1.5)
        self.sifirla.ana_ekrana_don(4)
        return True

    def teknoloji_bagisla(self):
        self.log("=== İttifak Teknolojisi Başlıyor ===")
        self._kayit_sayisi = 0
        if not self.ittifak_ac():
            return False
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if not self._roi_bas(kare, ["İttifak Teknolojisi", "Teknoloji"], 0.05, 0.45, 0.95, 0.96, "Teknoloji"):
            if not self.akilli_tikla(metin=["İttifak Teknolojisi"], sablonlar=["ittifak_teknoloji.png"], bolge="alt", sure_sn=1.5, ocr_oncelik=True):
                self.sifirla.ana_ekrana_don(4)
                return False
        self.bekle(1.5, 2.0)
        if self._onerilen_teknoloji_tikla():
            self._bagis_yap_dongusu()
            self._teknoloji_ekranindan_cik()
        self.sifirla.ana_ekrana_don(4)
        return True

    def tam_ittifak_rutini(self):
        self.log("=== Tam İttifak Rutini Başlıyor ===")
        self._kayit_sayisi = 0
        if not self.ittifak_ac():
            return False

        self.girdi.oran_dokun(0.2722, 0.5792, "[İTTİFAK] İttifak Hediyeleri -> (147, 556)")
        self.bekle(1.5, 1.8)
        if self._tumunu_al_tikla():
            self.bekle(1.2, 1.5)
            self._hediye_odul_kapat()
        kare_p = self.adb.ekran_goruntusu_al(zorla=True)
        if self._roi_bas(kare_p, ["Premium"], 0.45, 0.08, 0.95, 0.25, "Premium"):
            self.bekle(1.2, 1.5)
            if self._tumunu_al_tikla():
                self.bekle(1.2, 1.5)
                self._hediye_odul_kapat()
        self.girdi.oran_dokun(0.0889, 0.9302, "[İTTİFAK] Hediyelerden geri dönülüyor -> (48, 893)")
        self.bekle(1.5, 1.8)

        self.girdi.oran_dokun(0.750, 0.4979, "[İTTİFAK] İttifak Yardımı -> (405, 478)")
        self.bekle(1.5, 1.8)
        self.girdi.oran_dokun(0.4944, 0.7688, "[İTTİFAK] Herkese Yardım Et -> (267, 738)")
        self.bekle(1.2, 1.5)
        self.girdi.oran_dokun(0.9222, 0.1844, "[İTTİFAK] Yardım penceresi kapatılıyor (X) -> (498, 177)")
        self.bekle(1.2, 1.5)

        self.girdi.oran_dokun(0.7259, 0.6708, "[İTTİFAK] İttifak Teknolojisi -> (392, 644)")
        self.bekle(1.5, 1.8)
        if self._onerilen_teknoloji_tikla():
            self._bagis_yap_dongusu()
            self._teknoloji_ekranindan_cik()

        self.sifirla.ana_ekrana_don(4)
        return True

    def calistir(self, alt_mod: str = "tam"):
        if alt_mod == "hediye":
            return self.hediye_topla()
        if alt_mod == "teknoloji":
            return self.teknoloji_bagisla()
        return self.tam_ittifak_rutini()
