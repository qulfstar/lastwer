from gorevler.temel_gorev import TemelGorev


class ArastirmaMerkezi(TemelGorev):
    ad = "Araştırma Merkezi (Teknoloji)"

    @staticmethod
    def _arastirma_ikonu_bul(kare, merkez=None):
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
        mavi = cv2.inRange(hsv, np.array([92, 130, 150]), np.array([118, 255, 255]))
        maske = cv2.bitwise_or(turuncu, mavi)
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

    def _arastirma_penceresi_acik_mi(self, kare) -> bool:
        if kare is None:
            return False
        ust_metin, _ = self.ocr.metin_bul(
            kare,
            ["Teknoloji Merkezi", "Teknoloji", "Araştırma", "Tech Center"],
            bolge="ust",
            kontrast_yedek=False,
        )
        if not ust_metin:
            return False
        # Sezon binası olan Lanet Araştırma Laboratuvarı penceresini hariç tut
        if self.ocr.metin_bul(kare, ["Lanet", "Kutsanmış", "Direncini"], bolge=None, kontrast_yedek=False)[0]:
            return False
        return True

    def _arastirma_aktif_mi(self, kare) -> bool:
        if kare is None:
            return False
        # Ücretsiz tamamlama varsa elmas harcamadan tamamla
        ucretsiz, _ = self.ocr.metin_bul(kare, ["Ücretsiz", "Free"], bolge=None, kontrast_yedek=False)
        if ucretsiz:
            self.girdi.dokun(ucretsiz[0], ucretsiz[1], "[ARAŞTIRMA] Ücretsiz tamamlama")
            self.bekle(1.5, 2.0)
            return False
        if self.ocr.metin_bul(
            kare,
            ["Hızlandır", "Araştırılıyor", "Kalan Süre", "Speed Up", "Researching"],
            bolge=None,
            kontrast_yedek=True,
        )[0]:
            return True
        return False

    def _arastir_butonuna_bas(self) -> bool:
        import cv2
        import numpy as np

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h, w = kare.shape[:2]

        # Elmas / hızlandır / yetersiz kaynak koruması
        if self.ocr.metin_bul(
            kare,
            ["Hızlandır", "Tamamlamak", "Süreyi Azalt", "Şimdi bitir", "Elmas", "Yetersiz", "Gerekli"],
            bolge="alt",
            kontrast_yedek=True,
        )[0]:
            # Not: "Gerekli" tek başına ön koşul uyarısıysa dur, ama "Araştır" butonu açıkça varsa aşağıda yakalanır
            if self.ocr.metin_bul(
                kare,
                ["Hızlandır", "Tamamlamak", "Süreyi Azalt", "Şimdi bitir", "Elmas", "Yetersiz"],
                bolge="alt",
                kontrast_yedek=True,
            )[0]:
                return False

        alt_roi = kare[int(h * 0.68):int(h * 0.88), int(w * 0.38):int(w * 0.92)]
        if alt_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(alt_roi, bolge=None, min_skor=0.22, kontrast=mod)
                konum, eslesen = self.ocr._kutularda_ara(
                    kutular,
                    ["Araştır", "Araştırmaya Başla", "Research", "Geliştir"],
                )
                if konum:
                    self.girdi.dokun(
                        int(w * 0.38) + konum[0],
                        int(h * 0.68) + konum[1],
                        f'[ARAŞTIRMA] "{eslesen}" basıldı',
                    )
                    self.bekle(1.2, 1.6)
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
                            self.girdi.dokun(y_kon[0], y_kon[1], "[ARAŞTIRMA] İttifak Yardımı istendi")
                    return True

        # Sağ alt HSV mavi/yeşil CTA yedek kontrolü (yalnızca detay modalı açıksa ve hızlandırma yoksa)
        if self.ocr.metin_bul(kare, ["Süre", "Güç", "Seviye", "Lv."], bolge="merkez", kontrast_yedek=False)[0]:
            bx1, by1, bx2, by2 = int(w * 0.48), int(h * 0.72), int(w * 0.88), int(h * 0.84)
            buton_roi = kare[by1:by2, bx1:bx2]
            if buton_roi.size > 0:
                hsv = cv2.cvtColor(buton_roi, cv2.COLOR_BGR2HSV)
                mavi = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
                yesil = cv2.inRange(hsv, np.array([38, 110, 120]), np.array([85, 255, 255]))
                toplam = max(1, buton_roi.shape[0] * buton_roi.shape[1])
                for maske, renk_ad in ((mavi, "Mavi Araştır"), (yesil, "Yeşil Araştır")):
                    if cv2.countNonZero(maske) / toplam >= 0.24:
                        ys, xs = np.where(maske > 0)
                        self.girdi.dokun(
                            int(bx1 + xs.mean()),
                            int(by1 + ys.mean()),
                            f"[ARAŞTIRMA] {renk_ad} butonu",
                        )
                        return True
        return False

    def _teknoloji_agacindan_sec(self, kare) -> bool:
        """Teknoloji ağacı açıkken önerilen veya uygun bir düğümü seçip araştırmayı başlatır."""
        import cv2
        import numpy as np

        if kare is None:
            return False
        h, w = kare.shape[:2]

        # Eğer zaten detay penceresi açıksa direkt Araştır butonuna basmayı dene
        if self._arastir_butonuna_bas():
            return True

        # Teknoloji ağacında "Önerilen" veya kategori kartı ("Ekonomi", "Gelişim", "Kahraman") seçimi
        agac_roi = kare[int(h * 0.20):int(h * 0.82), int(w * 0.08):int(w * 0.92)]
        if agac_roi.size > 0:
            for mod in (0, 2):
                kutular = self.ocr.kutulari_oku(agac_roi, bolge=None, min_skor=0.25, kontrast=mod)
                konum, eslesen = self.ocr._kutularda_ara(
                    kutular,
                    ["Önerilen", "Gelişim", "Ekonomi", "Kahraman", "Birimler"],
                )
                if konum:
                    self.girdi.dokun(
                        int(w * 0.08) + konum[0],
                        int(h * 0.20) + konum[1],
                        f'[ARAŞTIRMA] Ağaç düğümü / kategori: "{eslesen}"',
                    )
                    self.bekle(10.0, 10.5)
                    if self._arastir_butonuna_bas():
                        return True

        # Önerilen yeşil/mavi vurgu (thumbs-up veya parlayan düğüm) kontrolü
        if agac_roi.size > 0:
            hsv = cv2.cvtColor(agac_roi, cv2.COLOR_BGR2HSV)
            yesil = cv2.inRange(hsv, np.array([38, 125, 135]), np.array([84, 255, 255]))
            yesil = cv2.morphologyEx(yesil, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
            konturlar, _ = cv2.findContours(yesil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            adaylar = []
            for k in konturlar:
                alan_px = cv2.contourArea(k)
                if int(w * h * 0.0012) <= alan_px <= int(w * h * 0.045):
                    bx, by, bw, bh = cv2.boundingRect(k)
                    adaylar.append((int(w * 0.08 + bx + bw // 2), int(h * 0.20 + by + bh // 2), alan_px))
            adaylar.sort(key=lambda item: item[2], reverse=True)
            for ax, ay, _ in adaylar[:3]:
                self.girdi.dokun(ax, ay, "[ARAŞTIRMA] Uygun teknoloji düğümü seçiliyor")
                self.bekle(10.0, 10.5)
                if self._arastir_butonuna_bas():
                    return True
                # Hızlıca geri çıkıp sonrakini dene
                self._modal_kapat(self.adb.ekran_goruntusu_al(zorla=True))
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
            self.girdi.dokun(carpi[0], carpi[1], "[ARAŞTIRMA] Pencere kapat")
            self.bekle(0.45, 0.70)

    def _bina_listesi_sekme_ac(self, sekme: str = "ekonomi") -> bool:
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        if not self.ekran_dogrula_ve_hazirla((EkranDurumu.ANA_US,)):
            return False

        self.girdi.oran_dokun(0.080, 0.768, "[ARAŞTIRMA] İnşaat (Çekiç) menüsü açılıyor", beklenen_ekranlar=(EkranDurumu.ANA_US,))
        self.bekle(10.0, 10.5)

        self.girdi.oran_dokun(0.105, 0.945, "[ARAŞTIRMA] Bina Listesi açılıyor")
        self.bekle(10.0, 10.5)

        kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
        if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
            self.girdi.oran_dokun(0.105, 0.945, "[ARAŞTIRMA] Bina Listesi tekrar deneniyor")
            self.bekle(10.0, 10.5)
            kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
            if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
                self.log("[ARAŞTIRMA] Bina Listesi ekranı doğrulanamadı.")
                return False

        if sekme == "askeri":
            self.girdi.oran_dokun(0.580, 0.100, "[ARAŞTIRMA] Bina Listesi -> Askeri sekmesi", beklenen_ekranlar=(EkranDurumu.BINA_LISTESI,))
        else:
            self.girdi.oran_dokun(0.250, 0.100, "[ARAŞTIRMA] Bina Listesi -> Ekonomi sekmesi", beklenen_ekranlar=(EkranDurumu.BINA_LISTESI,))
        self.bekle(10.0, 10.5)
        return True

    def _listeden_merkezleri_bul(self, kare) -> list:
        if kare is None:
            return []
        h, w = kare.shape[:2]
        kopya = kare.copy()
        bulunanlar = []

        for _ in range(8):
            konum, eslesen = self.ocr.metin_bul(
                kopya,
                ["Teknoloji Merkezi", "Araştırma Merkezi", "Tech Center", "Teknoloji", "Araştırma"],
                bolge=None,
                kontrast_yedek=True,
            )
            if not konum:
                break
            kx, ky = int(konum[0]), int(konum[1])
            y1 = max(0, ky - int(h * 0.035))
            y2 = min(h, ky + int(h * 0.035))
            x1 = max(0, kx - int(w * 0.10))
            x2 = min(w, kx + int(w * 0.10))

            # Sezon tuzağı ("Lanet Araştırma Laboratuvarı") kontrolü
            kart_roi = kopya[max(0, ky - int(h * 0.06)):min(h, ky + int(h * 0.05)), max(0, kx - int(w * 0.14)):min(w, kx + int(w * 0.14))]
            lanet_var = bool(eslesen and "lanet" in str(eslesen).lower())
            if not lanet_var and kart_roi.size > 0:
                lanet_var = bool(self.ocr.metin_bul(kart_roi, ["Lanet", "Laboratuvar"], bolge=None, kontrast_yedek=False)[0])

            kopya[y1:y2, x1:x2] = 0
            if lanet_var:
                continue

            kart_x = kx
            kart_y = max(int(h * 0.16), ky - int(h * 0.045))
            bulunanlar.append((kart_x, kart_y))

        bulunanlar.sort(key=lambda p: (round(p[1] / max(1, int(h * 0.08))), p[0]))
        return bulunanlar

    def _merkezdeki_arastirmayi_baslat(self) -> bool:
        """Bina listesinden Teknoloji Merkezine ışınlandıktan sonra tamamlananı toplayıp yeni araştırma başlatır."""
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        w, h = self.adb.cihaz_boyutu()
        merkez = (int(w * 0.50), int(h * 0.48))

        for deneme in range(3):
            self.girdi.dokun(merkez[0], merkez[1], f"[ARAŞTIRMA] Merkezdeki binaya tıklanıyor ({deneme + 1}/3)")
            self.bekle(10.0, 10.5)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False

            if self._arastirma_penceresi_acik_mi(kare):
                if self._arastirma_aktif_mi(kare):
                    self.log("[ARAŞTIRMA] Bu merkezde zaten aktif araştırma var, geçiliyor.")
                    self._modal_kapat(kare)
                    return False
                if self._teknoloji_agacindan_sec(kare):
                    return True
                self._modal_kapat(kare)
                return False

            ikon = self._arastirma_ikonu_bul(kare, merkez=merkez)
            if ikon:
                self.girdi.dokun(ikon[0], ikon[1], "[ARAŞTIRMA] Teknoloji / Araştırma ikonu")
                self.bekle(10.0, 10.5)
                kare_modal = self.adb.ekran_goruntusu_al(zorla=True)
                if self._arastirma_penceresi_acik_mi(kare_modal):
                    if self._arastirma_aktif_mi(kare_modal):
                        self.log("[ARAŞTIRMA] Bu merkezde zaten aktif araştırma var, geçiliyor.")
                        self._modal_kapat(kare_modal)
                        return False
                    if self._teknoloji_agacindan_sec(kare_modal):
                        return True
                    self._modal_kapat(kare_modal)
                    return False
                if self.algilayici.tespit_et(kare_modal) != EkranDurumu.ANA_US:
                    self.sifirla.ana_ekrana_don(3)
                return False

        self._hata_kaydet("arastirma_acilmadi")
        return False

    def calistir(self):
        self.log("=== Araştırma Merkezi (Teknoloji) Kontrolü (Bina Listesi) ===")
        self._kayit_sayisi = 0

        self.sifirla.ana_ekrana_don(3)
        if not self.sifirla.us_ekranina_don(5):
            self.log("[ARAŞTIRMA] Ana Üs ekranına geçilemedi.")
            return False

        baslatilan = 0
        secilen_kartlar = []
        aktif_sekme = "ekonomi"
        w, h = self.adb.cihaz_boyutu()

        for merkez_no in range(3):
            if not self.aktif_mi():
                break

            if not self._bina_listesi_sekme_ac(aktif_sekme):
                break

            kare = self.adb.ekran_goruntusu_al(zorla=True)
            merkezler = self._listeden_merkezleri_bul(kare)
            uygun = [
                p for p in merkezler
                if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
            ]

            if not uygun:
                self.girdi.surukle(int(w * 0.50), int(h * 0.72), int(w * 0.50), int(h * 0.28), 650, "[ARAŞTIRMA] Bina listesi aşağı kaydırılıyor")
                self.bekle(1.2, 1.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                merkezler = self._listeden_merkezleri_bul(kare)
                uygun = [
                    p for p in merkezler
                    if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
                ]

            if not uygun and merkez_no == 0 and aktif_sekme == "ekonomi":
                aktif_sekme = "askeri"
                self.girdi.oran_dokun(0.580, 0.100, "[ARAŞTIRMA] Askeri sekmesinde aranıyor")
                self.bekle(10.0, 10.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                merkezler = self._listeden_merkezleri_bul(kare)
                uygun = [
                    p for p in merkezler
                    if not any(abs(p[0] - sx) < int(w * 0.08) and abs(p[1] - sy) < int(h * 0.06) for sx, sy in secilen_kartlar)
                ]

            if not uygun:
                self.log("[ARAŞTIRMA] Listede kontrol edilmemiş başka Teknoloji Merkezi kalmadı.")
                self.girdi.oran_dokun(0.095, 0.945, "[ARAŞTIRMA] Bina listesinden çıkılıyor")
                break

            kx, ky = uygun[0]
            secilen_kartlar.append((kx, ky))
            self.girdi.dokun(kx, ky, f"[ARAŞTIRMA] Listeden {merkez_no + 1}. Teknoloji Merkezine gidiliyor")
            self.bekle(10.0, 10.5)

            if self._merkezdeki_arastirmayi_baslat():
                baslatilan += 1
                self.log(f"[ARAŞTIRMA] {merkez_no + 1}. merkezde araştırma başlatıldı.")
                self.bekle(0.6, 0.9)

        if baslatilan == 0:
            self.log("[ARAŞTIRMA] Başlatılacak yeni araştırma bulunamadı (mevcut araştırma sürüyor olabilir).")
        else:
            self.log(f"[ARAŞTIRMA] Toplam {baslatilan} merkezde araştırma başlatıldı.")

        self.sifirla.ana_ekrana_don(3)
        return baslatilan > 0
