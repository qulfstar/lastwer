from gorevler.temel_gorev import TemelGorev


class AskerEgitimi(TemelGorev):
    ad = "Kışla Asker Eğitimi"

    @staticmethod
    def _silah_butonu_bul(kare, merkez=None):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.12), int(h * 0.18), int(w * 0.94), int(h * 0.82)
        alan = kare[y1:y2, x1:x2]
        if alan.size == 0:
            return None

        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        turuncu = cv2.inRange(hsv, np.array([6, 145, 195]), np.array([22, 255, 255]))
        turuncu = cv2.morphologyEx(turuncu, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(turuncu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        min_alan = int(w * h * 0.0022)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < min_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.065 * w <= bw <= 0.165 * w and 0.035 * h <= bh <= 0.10 * h):
                continue
            cx, cy = int(x1 + bx + bw // 2), int(y1 + by + bh // 2)
            if merkez is not None:
                if abs(cx - merkez[0]) > int(w * 0.35) or abs(cy - merkez[1]) > int(h * 0.28):
                    continue
            if alan_px > en_buyuk:
                en_buyuk = alan_px
                en_iyi = (cx, cy)
        return en_iyi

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

    def _egitim_penceresi_acik_mi(self, kare) -> bool:
        if kare is None:
            return False
        return bool(self.ocr.metin_bul(kare, ["Birimleri Eğit", "Şimdi bitir", "Savaş Gücü"], bolge="ust", kontrast_yedek=False)[0])

    def _egit_butonuna_bas(self) -> bool:
        import cv2
        import numpy as np

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h, w = kare.shape[:2]

        sag_roi = kare[int(h * 0.72):int(h * 0.85), int(w * 0.48):int(w * 0.90)]
        if sag_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(sag_roi, bolge=None, min_skor=0.22, kontrast=mod)
                konum, eslesen = self.ocr._kutularda_ara(kutular, ["Eğit", "Eğitime Başla"])
                if konum:
                    self.girdi.dokun(int(w * 0.48) + konum[0], int(h * 0.72) + konum[1], f'[KIŞLA] "{eslesen}" basıldı')
                    return True

        if self.ocr.metin_bul(kare, ["Hızlandır", "Tamamlamak", "Süreyi Azalt", "İttifak Yardımı"], bolge="alt", kontrast_yedek=True)[0]:
            return False

        if self._egitim_penceresi_acik_mi(kare):
            bx1, by1, bx2, by2 = int(w * 0.52), int(h * 0.74), int(w * 0.86), int(h * 0.83)
            buton_roi = kare[by1:by2, bx1:bx2]
            if buton_roi.size > 0:
                hsv = cv2.cvtColor(buton_roi, cv2.COLOR_BGR2HSV)
                mavi = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
                if cv2.countNonZero(mavi) / max(1, buton_roi.shape[0] * buton_roi.shape[1]) >= 0.25:
                    ys, xs = np.where(mavi > 0)
                    self.girdi.dokun(int(bx1 + xs.mean()), int(by1 + ys.mean()), "[KIŞLA] Mavi Eğit butonu")
                    return True
        return False

    def _modal_kapat(self, kare):
        if kare is None:
            return
        h, w = kare.shape[:2]
        sag_ust = (int(w * 0.65), 0, w, int(h * 0.38))
        carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.72, bolge=sag_ust, coklu_olcek=True)
        if not carpi:
            carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.74, coklu_olcek=True)
        if carpi:
            self.girdi.dokun(carpi[0], carpi[1], "[KIŞLA] Pencere kapat")
            self.bekle(0.45, 0.70)

    def _bina_listesi_askeri_ac(self) -> bool:
        self.girdi.oran_dokun(0.080, 0.768, "[KIŞLA] İnşaat (Çekiç) menüsü açılıyor")
        self.bekle(10.0, 10.5)

        self.girdi.oran_dokun(0.105, 0.945, "[KIŞLA] Bina Listesi açılıyor")
        self.bekle(10.0, 10.5)

        self.girdi.oran_dokun(0.580, 0.100, "[KIŞLA] Bina Listesi -> Askeri sekmesi")
        self.bekle(10.0, 10.5)
        return True

    def _listeden_kislalari_bul(self, kare) -> list:
        if kare is None:
            return []
        h, w = kare.shape[:2]
        kopya = kare.copy()
        bulunanlar = []

        for _ in range(6):
            konum, _ = self.ocr.metin_bul(kopya, ["Kışla", "Kisla", "Barracks"], bolge=None, kontrast_yedek=True)
            if not konum:
                break
            kx, ky = int(konum[0]), int(konum[1])
            kart_x = kx
            kart_y = max(int(h * 0.16), ky - int(h * 0.045))
            bulunanlar.append((kart_x, kart_y))
            y1 = max(0, ky - int(h * 0.03))
            y2 = min(h, ky + int(h * 0.03))
            x1 = max(0, kx - int(w * 0.09))
            x2 = min(w, kx + int(w * 0.09))
            kopya[y1:y2, x1:x2] = 0

        bulunanlar.sort(key=lambda p: (round(p[1] / max(1, int(h * 0.08))), p[0]))
        return bulunanlar

    def _merkezdeki_kislayi_egit(self) -> bool:
        """Bina listesinden kışlaya ışınlandıktan sonra ekran merkezindeki kışlayı toplayıp eğitimi başlatır."""
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        w, h = self.adb.cihaz_boyutu()
        merkez = (int(w * 0.50), int(h * 0.48))

        for deneme in range(3):
            self.girdi.dokun(merkez[0], merkez[1], f"[KIŞLA] Merkezdeki kışlaya tıklanıyor ({deneme + 1}/3)")
            self.bekle(10.0, 10.5)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False

            if self._egitim_penceresi_acik_mi(kare):
                if self._egit_butonuna_bas():
                    return True
                self.log("[KIŞLA] Bu kışlada zaten aktif eğitim var, geçiliyor.")
                self._modal_kapat(kare)
                return False

            silah = self._silah_butonu_bul(kare, merkez=merkez)
            if silah:
                self.girdi.dokun(silah[0], silah[1], "[KIŞLA] Silah / Eğitim ikonu")
                self.bekle(10.0, 10.5)
                kare_modal = self.adb.ekran_goruntusu_al(zorla=True)
                if self._egitim_penceresi_acik_mi(kare_modal):
                    if self._egit_butonuna_bas():
                        return True
                    self.log("[KIŞLA] Bu kışlada zaten aktif eğitim var, geçiliyor.")
                    self._modal_kapat(kare_modal)
                    return False
                if self.algilayici.tespit_et(kare_modal) != EkranDurumu.ANA_US:
                    self.sifirla.ana_ekrana_don(3)
                return False

        return False

    def calistir(self):
        self.log("=== Kışla Asker Eğitimi Kontrolü (Bina Listesi) ===")
        self._kayit_sayisi = 0

        self.sifirla.ana_ekrana_don(3)
        if not self.sifirla.us_ekranina_don(5):
            self.log("[KIŞLA] Ana Üs ekranına geçilemedi.")
            return False

        egitilen_sayisi = 0
        secilen_kartlar = []
        w, h = self.adb.cihaz_boyutu()

        for kisla_no in range(4):
            if not self.aktif_mi():
                break

            if not self._bina_listesi_askeri_ac():
                break

            kare = self.adb.ekran_goruntusu_al(zorla=True)
            kislalar = self._listeden_kislalari_bul(kare)
            uygun = [p for p in kislalar if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)]

            if not uygun:
                self.girdi.surukle(int(w * 0.50), int(h * 0.72), int(w * 0.50), int(h * 0.28), 650, "[KIŞLA] Bina listesi aşağı kaydırılıyor")
                self.bekle(1.2, 1.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                kislalar = self._listeden_kislalari_bul(kare)
                uygun = [p for p in kislalar if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)]

            if not uygun:
                self.log("[KIŞLA] Listede kontrol edilmemiş başka Kışla kalmadı.")
                self.girdi.oran_dokun(0.095, 0.945, "[KIŞLA] Bina listesinden çıkılıyor")
                break

            kx, ky = uygun[0]
            secilen_kartlar.append((kx, ky))
            self.girdi.dokun(kx, ky, f"[KIŞLA] Listeden {kisla_no + 1}. Kışlaya gidiliyor")
            self.bekle(10.0, 10.5)

            if self._merkezdeki_kislayi_egit():
                egitilen_sayisi += 1
                self.log(f"[KIŞLA] {kisla_no + 1}. kışlada eğitim başlatıldı.")
                self.bekle(0.6, 0.9)

        if egitilen_sayisi == 0:
            self.log("[KIŞLA] Eğitime hazır boş kışla bulunamadı (hepsi aktif olabilir).")
        else:
            self.log(f"[KIŞLA] Toplam {egitilen_sayisi} kışlada eğitim başlatıldı.")

        self.sifirla.ana_ekrana_don(3)
        return egitilen_sayisi > 0
