import time
from gorevler.temel_gorev import TemelGorev


class SilahYarisiVs(TemelGorev):
    ad = "Silah Yarışı & İttifak Düellosu (VS)"

    VS_GUN_KURALLARI = {
        0: "Pazartesi · Radar + Dayanıklılık + Kaynak",
        1: "Salı · İnşaat + Hayatta Kalan + Kamyon",
        2: "Çarşamba · Teknoloji Araştırma + Radar",
        3: "Perşembe · Kahraman Geliştirme",
        4: "Cuma · Asker Eğitimi + Hızlandırma",
        5: "Cumartesi · Düşman Öldürme / Kalkan Kontrolü",
        6: "Pazar · Dinlenme / Hazırlık",
    }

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
    def _renkli_odul_butonlari_bul(kare) -> list:
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.12), int(h * 0.25), int(w * 0.90), int(h * 0.90)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return []
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yesil = cv2.inRange(hsv, np.array([38, 95, 95]), np.array([86, 255, 255]))
        mavi = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
        mask = cv2.morphologyEx(cv2.bitwise_or(yesil, mavi), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        adaylar = []
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < int(w * h * 0.003):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if bw < int(w * 0.12) or bh < int(h * 0.025):
                continue
            adaylar.append((int(x1 + bx + bw // 2), int(y1 + by + bh // 2), alan_px))
        adaylar.sort(key=lambda t: t[2], reverse=True)
        return [(cx, cy) for cx, cy, _ in adaylar]

    def _odulleri_maskeyle_topla(self) -> int:
        toplanan = 0
        hedefler = ["Tümünü Al", "Hepsini Topla", "Ödülü Al", "Ücretsiz Al", "Sandık", "Al"]
        for _ in range(5):
            if not self.aktif_mi():
                break
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                break
            h, w = kare.shape[:2]
            kopya = kare.copy()
            tiklandi_bu_tur = False

            for _kart in range(6):
                roi = kopya[int(h * 0.25):int(h * 0.92), int(w * 0.10):int(w * 0.92)]
                konum = None
                eslesen = ""
                if roi.size > 0:
                    for mod in (0, 2, 1):
                        kutular = self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.22, kontrast=mod)
                        k, eslesen = self.ocr._kutularda_ara(kutular, hedefler)
                        if k:
                            konum = (int(w * 0.10) + k[0], int(h * 0.25) + k[1])
                            break
                if not konum:
                    break
                kx, ky = konum
                self.girdi.dokun(kx, ky, f'[VS] Ödül "{eslesen}" alınıyor')
                toplanan += 1
                tiklandi_bu_tur = True
                kopya[max(0, ky - int(h * 0.03)):min(h, ky + int(h * 0.03)), max(0, kx - int(w * 0.10)):min(w, kx + int(w * 0.10))] = 0
                self.bekle(10.0, 10.5)
                break

            if not tiklandi_bu_tur:
                renkli = self._renkli_odul_butonlari_bul(kare)
                if renkli and self.ocr.metin_bul(kare, ["Silahlanma", "Silah Yarışı", "Düello", "VS", "Sandık"], bolge="ust", kontrast_yedek=True)[0]:
                    self.girdi.dokun(renkli[0][0], renkli[0][1], "[VS] Renkli ödül butonu basıldı")
                    toplanan += 1
                    self.bekle(10.0, 10.5)
                    continue
                break
        return toplanan

    def calistir(self):
        gun = time.localtime().tm_wday
        kural = self.VS_GUN_KURALLARI.get(gun, "Standart Gün")
        self.log(f"[VS KURALI] Bugünün odağı: {kural}")
        self._kayit_sayisi = 0

        self.sifirla.ana_ekrana_don(3)
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False

        h, w = kare.shape[:2]
        konum = None
        etiket = ""
        sag_roi = kare[int(h * 0.12):int(h * 0.45), int(w * 0.72):w]
        if sag_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(sag_roi, bolge=None, min_skor=0.22, kontrast=mod)
                k, eslesen = self.ocr._kutularda_ara(kutular, ["Silahlanma Yarışı", "Silah Yarışı", "VS"])
                if k:
                    konum = (int(w * 0.72) + k[0], int(h * 0.12) + k[1])
                    etiket = f'[OCR:"{eslesen}"]'
                    break

        if not konum:
            konum, etiket = self.karede_akilli_bul(
                kare,
                sablonlar=["arms_race_icon.png", "silahlanma_yarisi.png", "vs_duel_icon.png", "VS.png"],
                metin=["Silahlanma Yarışı", "Silah Yarışı", "VS"],
                esik=0.72,
                coklu_olcek=True,
                kontrast_yedek=True,
            )

        if not konum:
            self.log("[VS] Silah Yarışı / VS ikonu bulunamadı.")
            self._hata_kaydet("vs_ikon_bulunamadi")
            return False

        self.girdi.dokun(konum[0], konum[1], f"[VS] {etiket} Etkinlik açılıyor")
        self.bekle(10.0, 10.5)

        toplanan = self._odulleri_maskeyle_topla()
        if toplanan:
            self.log(f"[VS] {toplanan} ödül toplandı.")

        self.sifirla.ana_ekrana_don(3)
        return True
