from gorevler.temel_gorev import TemelGorev


class HastaneIyilestirme(TemelGorev):
    ad = "Hastane Yaralı İyileştirme"

    @staticmethod
    def _iyilestir_ikonu_bul(kare, merkez=None):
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
        yesil = cv2.inRange(hsv, np.array([38, 110, 120]), np.array([85, 255, 255]))
        maske = cv2.bitwise_or(turuncu, yesil)
        maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        min_alan = int(w * h * 0.0020)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < min_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.060 * w <= bw <= 0.175 * w and 0.032 * h <= bh <= 0.105 * h):
                continue
            cx, cy = int(x1 + bx + bw // 2), int(y1 + by + bh // 2)
            if merkez is not None:
                if abs(cx - merkez[0]) > int(w * 0.36) or abs(cy - merkez[1]) > int(h * 0.30):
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

    def _hastane_penceresi_acik_mi(self, kare) -> bool:
        if kare is None:
            return False
        return bool(
            self.ocr.metin_bul(
                kare,
                ["Acil Servis", "Hastane", "Yaralı", "İyileştir", "Hospital", "Heal"],
                bolge="ust",
                kontrast_yedek=False,
            )[0]
        )

    def _iyilestir_butonuna_bas(self) -> bool:
        import cv2
        import numpy as np

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h, w = kare.shape[:2]

        # Önce ücretsiz ittifak yardımı butonu varsa bas (elmas değil, ücretsiz yardım isteği)
        yardim_roi = kare[int(h * 0.70):int(h * 0.88), int(w * 0.10):int(w * 0.92)]
        if yardim_roi.size > 0:
            for mod in (0, 2):
                kutular = self.ocr.kutulari_oku(yardim_roi, bolge=None, min_skor=0.25, kontrast=mod)
                y_konum, y_eslesen = self.ocr._kutularda_ara(kutular, ["İttifak Yardımı", "Yardım İste"])
                if y_konum:
                    self.girdi.dokun(
                        int(w * 0.10) + y_konum[0],
                        int(h * 0.70) + y_konum[1],
                        f'[HASTANE] "{y_eslesen}" basıldı',
                    )
                    self.bekle(1.0, 1.4)
                    return False

        # Hızlandırma veya elmas harcama koruması
        if self.ocr.metin_bul(
            kare,
            ["Hızlandır", "Tamamlamak", "Süreyi Azalt", "Şimdi bitir", "Elmas", "Speed Up"],
            bolge="alt",
            kontrast_yedek=True,
        )[0]:
            return False

        # Yaralı yoksa veya tüm birlikler sağlıklıysa boşuna tıklama
        if self.ocr.metin_bul(
            kare,
            ["Yaralı asker yok", "Yaralı yok", "Tüm birlikler", "No wounded"],
            bolge="merkez",
            kontrast_yedek=False,
        )[0]:
            return False

        sag_roi = kare[int(h * 0.72):int(h * 0.87), int(w * 0.44):int(w * 0.92)]
        if sag_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(sag_roi, bolge=None, min_skor=0.22, kontrast=mod)
                konum, eslesen = self.ocr._kutularda_ara(
                    kutular,
                    ["İyileştir", "İyileştirmeye Başla", "Heal", "Tamamla"],
                )
                if konum:
                    self.girdi.dokun(
                        int(w * 0.44) + konum[0],
                        int(h * 0.72) + konum[1],
                        f'[HASTANE] "{eslesen}" basıldı',
                    )
                    self.bekle(1.2, 1.6)
                    # İyileştirme başladıysa çıkan İttifak Yardımı butonunu da kontrol et
                    kare_sonra = self.adb.ekran_goruntusu_al(zorla=True)
                    if kare_sonra is not None:
                        y_kon, _ = self.ocr.metin_bul(
                            kare_sonra,
                            ["İttifak Yardımı", "Yardım"],
                            bolge="alt",
                            kontrast_yedek=False,
                        )
                        if y_kon and not self.ocr.metin_bul(
                            kare_sonra, ["Hızlandır", "Elmas"], bolge="alt", kontrast_yedek=False
                        )[0]:
                            self.girdi.dokun(y_kon[0], y_kon[1], "[HASTANE] İttifak Yardımı istendi")
                    return True

        if self._hastane_penceresi_acik_mi(kare):
            bx1, by1, bx2, by2 = int(w * 0.50), int(h * 0.74), int(w * 0.88), int(h * 0.85)
            buton_roi = kare[by1:by2, bx1:bx2]
            if buton_roi.size > 0:
                hsv = cv2.cvtColor(buton_roi, cv2.COLOR_BGR2HSV)
                yesil = cv2.inRange(hsv, np.array([38, 110, 120]), np.array([85, 255, 255]))
                mavi = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
                toplam_piksel = max(1, buton_roi.shape[0] * buton_roi.shape[1])
                for maske, ad_renk in ((yesil, "Yeşil İyileştir"), (mavi, "Mavi İyileştir")):
                    if cv2.countNonZero(maske) / toplam_piksel >= 0.24:
                        ys, xs = np.where(maske > 0)
                        self.girdi.dokun(
                            int(bx1 + xs.mean()),
                            int(by1 + ys.mean()),
                            f"[HASTANE] {ad_renk} butonu",
                        )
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
            self.girdi.dokun(carpi[0], carpi[1], "[HASTANE] Pencere kapat")
            self.bekle(0.45, 0.70)

    def _bina_listesi_sekme_ac(self, sekme: str = "ekonomi") -> bool:
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        if not self.ekran_dogrula_ve_hazirla((EkranDurumu.ANA_US,)):
            return False

        self.girdi.oran_dokun(0.080, 0.768, "[HASTANE] İnşaat (Çekiç) menüsü açılıyor", beklenen_ekranlar=(EkranDurumu.ANA_US,))
        self.bekle(10.0, 10.5)

        self.girdi.oran_dokun(0.105, 0.945, "[HASTANE] Bina Listesi açılıyor")
        self.bekle(10.0, 10.5)

        kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
        if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
            self.girdi.oran_dokun(0.105, 0.945, "[HASTANE] Bina Listesi tekrar deneniyor")
            self.bekle(10.0, 10.5)
            kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
            if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
                self.log("[HASTANE] Bina Listesi ekranı doğrulanamadı.")
                return False

        if sekme == "askeri":
            self.girdi.oran_dokun(0.580, 0.100, "[HASTANE] Bina Listesi -> Askeri sekmesi", beklenen_ekranlar=(EkranDurumu.BINA_LISTESI,))
        else:
            self.girdi.oran_dokun(0.250, 0.100, "[HASTANE] Bina Listesi -> Ekonomi sekmesi", beklenen_ekranlar=(EkranDurumu.BINA_LISTESI,))
        self.bekle(10.0, 10.5)
        return True

    def _listeden_hastaneleri_bul(self, kare) -> list:
        if kare is None:
            return []
        h, w = kare.shape[:2]
        kopya = kare.copy()
        bulunanlar = []

        for _ in range(6):
            konum, _ = self.ocr.metin_bul(
                kopya,
                ["Acil Servis", "Hastane", "Hospital", "ICU"],
                bolge=None,
                kontrast_yedek=True,
            )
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

    def _merkezdeki_hastaneyi_iyilestir(self) -> bool:
        """Bina listesinden hastaneye ışınlandıktan sonra merkezdeki binayı toplayıp iyileştirmeyi başlatır."""
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        w, h = self.adb.cihaz_boyutu()
        merkez = (int(w * 0.50), int(h * 0.48))

        for deneme in range(3):
            self.girdi.dokun(merkez[0], merkez[1], f"[HASTANE] Merkezdeki hastaneye tıklanıyor ({deneme + 1}/3)")
            self.bekle(10.0, 10.5)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False

            if self._hastane_penceresi_acik_mi(kare):
                if self._iyilestir_butonuna_bas():
                    return True
                self.log("[HASTANE] Yaralı yok veya iyileştirme zaten aktif, geçiliyor.")
                self._modal_kapat(kare)
                return False

            ikon = self._iyilestir_ikonu_bul(kare, merkez=merkez)
            if ikon:
                self.girdi.dokun(ikon[0], ikon[1], "[HASTANE] İyileştirme ikonu")
                self.bekle(10.0, 10.5)
                kare_modal = self.adb.ekran_goruntusu_al(zorla=True)
                if self._hastane_penceresi_acik_mi(kare_modal):
                    if self._iyilestir_butonuna_bas():
                        return True
                    self.log("[HASTANE] Yaralı yok veya iyileştirme zaten aktif, geçiliyor.")
                    self._modal_kapat(kare_modal)
                    return False
                if self.algilayici.tespit_et(kare_modal) != EkranDurumu.ANA_US:
                    self.sifirla.ana_ekrana_don(3)
                return False

        self._hata_kaydet("hastane_acilmadi")
        return False

    def calistir(self):
        self.log("=== Hastane Yaralı İyileştirme Kontrolü (Bina Listesi) ===")
        self._kayit_sayisi = 0

        self.sifirla.ana_ekrana_don(3)
        if not self.sifirla.us_ekranina_don(5):
            self.log("[HASTANE] Ana Üs ekranına geçilemedi.")
            return False

        iyilestirilen = 0
        secilen_kartlar = []
        aktif_sekme = "ekonomi"
        w, h = self.adb.cihaz_boyutu()

        for hastane_no in range(4):
            if not self.aktif_mi():
                break

            if not self._bina_listesi_sekme_ac(aktif_sekme):
                break

            kare = self.adb.ekran_goruntusu_al(zorla=True)
            hastaneler = self._listeden_hastaneleri_bul(kare)
            uygun = [
                p for p in hastaneler
                if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
            ]

            if not uygun:
                self.girdi.surukle(int(w * 0.50), int(h * 0.72), int(w * 0.50), int(h * 0.28), 650, "[HASTANE] Bina listesi aşağı kaydırılıyor")
                self.bekle(1.2, 1.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                hastaneler = self._listeden_hastaneleri_bul(kare)
                uygun = [
                    p for p in hastaneler
                    if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
                ]

            if not uygun and hastane_no == 0 and aktif_sekme == "ekonomi":
                aktif_sekme = "askeri"
                self.girdi.oran_dokun(0.580, 0.100, "[HASTANE] Askeri sekmesinde aranıyor")
                self.bekle(10.0, 10.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                hastaneler = self._listeden_hastaneleri_bul(kare)
                uygun = [
                    p for p in hastaneler
                    if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
                ]

            if not uygun:
                self.log("[HASTANE] Listede kontrol edilmemiş başka Hastane kalmadı.")
                self.girdi.oran_dokun(0.095, 0.945, "[HASTANE] Bina listesinden çıkılıyor")
                break

            kx, ky = uygun[0]
            secilen_kartlar.append((kx, ky))
            self.girdi.dokun(kx, ky, f"[HASTANE] Listeden {hastane_no + 1}. Hastaneye gidiliyor")
            self.bekle(10.0, 10.5)

            if self._merkezdeki_hastaneyi_iyilestir():
                iyilestirilen += 1
                self.log(f"[HASTANE] {hastane_no + 1}. hastanede iyileştirme başlatıldı.")
                self.bekle(0.6, 0.9)

        if iyilestirilen == 0:
            self.log("[HASTANE] İyileştirilecek yaralı veya boş hastane bulunamadı.")
        else:
            self.log(f"[HASTANE] Toplam {iyilestirilen} hastanede iyileştirme başlatıldı.")

        self.sifirla.ana_ekrana_don(3)
        return iyilestirilen > 0
