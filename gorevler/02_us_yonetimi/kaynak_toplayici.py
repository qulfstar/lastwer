import json
import os
import time
from gorevler.temel_gorev import TemelGorev


class KaynakToplayici(TemelGorev):
    ad = "Üs Kaynak & Özel Makro"

    KAYITLI_ADIMLAR = [
        {
            "ad": "ziyaretci_kamyon_surukle",
            "tur": "swipe",
            "rx1": 0.263,
            "ry1": 0.6094,
            "rx2": 0.5926,
            "ry2": 0.4729,
            "sure_ms": 700,
            "bekle": 1.5,
        },
        {
            "ad": "kamyon_silahli",
            "tur": "tap",
            "rx": 0.3352,
            "ry": 0.526,
            "bekle": 1.5,
        },
        {
            "ad": "Nokta #3",
            "tur": "tap",
            "rx": 0.4889,
            "ry": 0.6875,
            "bekle": 1.5,
        },
        {
            "ad": "bosekrantikla",
            "tur": "tap",
            "rx": 0.3019,
            "ry": 0.7865,
            "bekle": 1.5,
        },
        {
            "ad": "ziyaretci_tikla",
            "tur": "tap",
            "rx": 0.5741,
            "ry": 0.4125,
            "bekle": 1.5,
        },
    ]

    @staticmethod
    def _guvenli_us_alani_mi(cx: int, cy: int, w: int, h: int) -> bool:
        if cx < int(w * 0.04) or cx > int(w * 0.94) or cy < int(h * 0.14) or cy > int(h * 0.78):
            return False
        if cx < int(w * 0.18) and cy >= int(h * 0.45):
            return False
        if cx >= int(w * 0.70) and cy >= int(h * 0.62):
            return False
        if cx >= int(w * 0.78) and cy <= int(h * 0.44):
            return False
        return True

    @staticmethod
    def _baloncuk_koordinatlari(kare) -> list:
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        x1, y1 = int(w * 0.04), int(h * 0.14)
        x2, y2 = int(w * 0.92), int(h * 0.78)
        alan = kare[y1:y2, x1:x2]
        if alan.size == 0:
            return []

        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        min_alan = max(85, int(w * h * 0.00016))
        max_alan = int(w * h * 0.0045)
        adaylar = []

        beyaz_zemin = cv2.inRange(hsv, np.array([0, 0, 208]), np.array([180, 48, 255]))
        beyaz_zemin = cv2.morphologyEx(beyaz_zemin, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        beyaz_konturlar, _ = cv2.findContours(beyaz_zemin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for k in beyaz_konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < min_alan or alan_px > max_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.036 * w <= bw <= 0.088 * w and 0.018 * h <= bh <= 0.048 * h):
                continue
            en_boy = bw / max(1.0, float(bh))
            if not (0.72 <= en_boy <= 1.45):
                continue
            if alan_px / max(1.0, float(bw * bh)) < 0.42:
                continue

            ix1 = bx + bw // 5
            ix2 = max(ix1 + 1, bx + bw - bw // 5)
            iy1 = by + bh // 5
            iy2 = max(iy1 + 1, by + bh - bh // 5)
            ic_hsv = hsv[iy1:iy2, ix1:ix2]
            ic_toplam = max(1, ic_hsv.shape[0] * ic_hsv.shape[1])

            ic_kirmizi1 = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([0, 140, 110]), np.array([8, 255, 255])))
            ic_kirmizi2 = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([168, 140, 110]), np.array([180, 255, 255])))
            if (ic_kirmizi1 + ic_kirmizi2) / ic_toplam > 0.12:
                continue

            ic_renkli = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([0, 65, 75]), np.array([180, 255, 255])))
            ic_beyaz = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([0, 0, 200]), np.array([180, 52, 255])))
            if ic_renkli / ic_toplam < 0.12 or ic_beyaz / ic_toplam < 0.15:
                continue

            cx = int(x1 + bx + bw // 2)
            cy = int(y1 + by + bh // 2)
            if KaynakToplayici._guvenli_us_alani_mi(cx, cy, w, h):
                adaylar.append((cx, cy, alan_px))

        altin = cv2.inRange(hsv, np.array([15, 145, 195]), np.array([32, 255, 255]))
        altin = cv2.morphologyEx(altin, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        konturlar, _ = cv2.findContours(altin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < min_alan or alan_px > max_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.045 * w <= bw <= 0.085 * w and 0.020 * h <= bh <= 0.044 * h):
                continue
            en_boy = bw / max(1.0, float(bh))
            if not (0.85 <= en_boy <= 1.45):
                continue

            ix1 = bx + bw // 5
            ix2 = max(ix1 + 1, bx + bw - bw // 5)
            iy1 = by + bh // 5
            iy2 = max(iy1 + 1, by + bh - bh // 5)
            ic_hsv = hsv[iy1:iy2, ix1:ix2]
            ic_toplam = max(1, ic_hsv.shape[0] * ic_hsv.shape[1])

            ic_altin = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([15, 145, 195]), np.array([32, 255, 255])))
            ic_beyaz = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([0, 0, 210]), np.array([180, 42, 255])))
            ic_mavi = cv2.countNonZero(cv2.inRange(ic_hsv, np.array([88, 95, 120]), np.array([128, 255, 255])))
            if (ic_beyaz + ic_mavi) / ic_toplam < 0.28 or (ic_altin / ic_toplam) > 0.40:
                continue

            cx = int(x1 + bx + bw // 2)
            cy = int(y1 + by + bh // 2)
            if KaynakToplayici._guvenli_us_alani_mi(cx, cy, w, h):
                adaylar.append((cx, cy, alan_px))

        adaylar.sort(key=lambda t: t[2], reverse=True)
        secilenler = []
        min_mesafe = int(w * 0.068)
        for cx, cy, _ in adaylar:
            if not any(abs(cx - sx) < min_mesafe and abs(cy - sy) < min_mesafe for sx, sy in secilenler):
                secilenler.append((cx, cy))
        return secilenler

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
    def _yesil_topla_butonu_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.24), int(h * 0.58), int(w * 0.76), int(h * 0.80)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yesil = cv2.inRange(hsv, np.array([38, 95, 95]), np.array([86, 255, 255]))
        if cv2.countNonZero(yesil) / max(1, roi.shape[0] * roi.shape[1]) < 0.16:
            return None
        ys, xs = np.where(yesil > 0)
        return int(x1 + xs.mean()), int(y1 + ys.mean())

    def _ekrandan_tek_tikla_topla(self) -> bool:
        """Ekranda görünen herhangi bir kaynak baloncuğuna 1 kez dokunur (oyun tüm madenleri otomatik toplar)."""
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False

        baloncuklar = self._baloncuk_koordinatlari(kare)
        if baloncuklar:
            tx, ty = baloncuklar[0]
            self.girdi.dokun(tx, ty, "[KAYNAK] Kaynak baloncuğuna tıklandı (tüm madenler toplanıyor)")
            self.bekle(10.0, 10.5)
            return True

        for ikon in ("shake_collect.png", "demir_topla.png", "altin_topla.png", "gida_topla.png"):
            konum, _ = self.sablon.karede_bul(kare, ikon, esik=0.72, coklu_olcek=True)
            if konum:
                self.girdi.dokun(konum[0], konum[1], f"[KAYNAK] {ikon} tıklandı (tüm madenler toplanıyor)")
                self.bekle(10.0, 10.5)
                return True
        return False

    def _bina_listesinden_madene_git_ve_topla(self) -> bool:
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        if not self.ekran_dogrula_ve_hazirla((EkranDurumu.ANA_US,)):
            return False

        self.girdi.oran_dokun(0.080, 0.768, "[KAYNAK] İnşaat (Çekiç) menüsü açılıyor", beklenen_ekranlar=(EkranDurumu.ANA_US,))
        self.bekle(10.0, 10.5)

        self.girdi.oran_dokun(0.105, 0.945, "[KAYNAK] Bina Listesi açılıyor")
        self.bekle(10.0, 10.5)

        kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
        if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
            self.girdi.oran_dokun(0.105, 0.945, "[KAYNAK] Bina Listesi tekrar deneniyor")
            self.bekle(10.0, 10.5)
            kare_liste = self.adb.ekran_goruntusu_al(zorla=True)
            if self.algilayici.tespit_et(kare_liste) != EkranDurumu.BINA_LISTESI:
                self.log("[KAYNAK] Bina Listesi ekranı doğrulanamadı.")
                return False

        self.girdi.oran_dokun(0.250, 0.100, "[KAYNAK] Bina Listesi -> Ekonomi sekmesi", beklenen_ekranlar=(EkranDurumu.BINA_LISTESI,))
        self.bekle(10.0, 10.5)

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        h, w = kare.shape[:2]
        maden_etiketleri = ["Altın", "Demir", "Dökümhane", "Eritme", "Tarla", "Maden"]
        konum, bulunan = self.ocr.metin_bul(kare, maden_etiketleri, bolge=None, kontrast_yedek=True)

        if not konum:
            self.log("[KAYNAK] Ekonomi listesinde maden bulunamadı, listeden çıkılıyor.")
            self._hata_kaydet("kaynak_maden_yok")
            self.girdi.oran_dokun(0.095, 0.945, "[KAYNAK] Bina listesinden çıkılıyor")
            self.bekle(10.0, 10.5)
            return False

        kart_x = int(konum[0])
        kart_y = max(int(h * 0.16), int(konum[1]) - int(h * 0.045))
        self.girdi.dokun(kart_x, kart_y, f'[KAYNAK] "{bulunan}" binasına gidiliyor')
        self.bekle(10.0, 10.5)

        kare_tarla = self.adb.ekran_goruntusu_al(zorla=True)
        baloncuklar = self._baloncuk_koordinatlari(kare_tarla)
        if baloncuklar:
            self.girdi.dokun(baloncuklar[0][0], baloncuklar[0][1], "[KAYNAK] Kaynak baloncuğu tıklandı (tüm madenler toplanıyor)")
            self.bekle(10.0, 10.5)
            return True

        for ikon in (
            "us_ikonlari/demir_topla.png",
            "us_ikonlari/demir_topla1.png",
            "demir_topla.png",
            "demir_topla1.png",
            "us_ikonlari/shake_collect.png",
            "shake_collect.png",
            "us_ikonlari/altin_topla.png",
            "altin_topla.png",
            "us_ikonlari/gida_topla.png",
            "gida_topla.png",
        ):
            konum_ikon, _ = self.sablon.karede_bul(kare_tarla, ikon, esik=0.70, coklu_olcek=True)
            if konum_ikon:
                self.girdi.dokun(konum_ikon[0], konum_ikon[1], f"[KAYNAK] {ikon} tıklandı (tüm madenler toplanıyor)")
                self.bekle(10.0, 10.5)
                return True

        self.girdi.oran_dokun(0.50, 0.48, "[KAYNAK] Merkezdeki madene dokunularak tüm kaynaklar toplanıyor")
        self.bekle(10.0, 10.5)
        return True

    def _kayitli_koordinatlari_calistir(self) -> bool:
        """Üs ekranına geçildikten sonra kayıtlı koordinat adımlarını sırayla uygular."""
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        self.sifirla.dunya_ekranina_don(4)
        self.sifirla.us_ekranina_don(5)
        if not self.ekran_dogrula_ve_hazirla((EkranDurumu.ANA_US,)):
            self.log("[KAYNAK] Üs ekranı doğrulanamadı, kayıtlı adımlar atlanıyor.")
            return False

        self.log("[NAV] Üs ekranına geçildi. Kayıtlı koordinat adımları başlatılıyor.")
        w, h = self.adb.cihaz_boyutu()
        for adim in self.KAYITLI_ADIMLAR:
            if not self.aktif_mi():
                break
            tur = adim.get("tur")
            ad = adim.get("ad", "adim")
            bekle_sn = float(adim.get("bekle", 1.5))

            if tur == "swipe":
                x1 = int(w * adim["rx1"])
                y1 = int(h * adim["ry1"])
                x2 = int(w * adim["rx2"])
                y2 = int(h * adim["ry2"])
                self.girdi.surukle(x1, y1, x2, y2, int(adim.get("sure_ms", 700)), f"[KAYNAK] {ad} sürükleniyor")
            elif tur == "tap":
                self.girdi.oran_dokun(adim["rx"], adim["ry"], f"[KAYNAK] {ad} tıklanıyor")

            if bekle_sn > 0:
                self.bekle(bekle_sn, bekle_sn + 0.2)

        return True

    def hizli_topla(self):
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        self.log("=== Üs İçi Kaynak & Kayıtlı Koordinat Toplama ===")
        self._kayit_sayisi = 0
        if not self.ekran_dogrula_ve_hazirla((EkranDurumu.ANA_US,)):
            self.log("[KAYNAK] Ana Üs ekranı doğrulanamadı.")
            return False

        if self.girdi.salla("[KAYNAK] Emülatör sallama tetiklendi"):
            self.bekle(10.0, 10.5)

        maden_toplandi = self._bina_listesinden_madene_git_ve_topla()
        kayitli_tamamlandi = self._kayitli_koordinatlari_calistir()

        sonuc = maden_toplandi or kayitli_tamamlandi
        self.log(f"Üs kaynak ve kayıtlı koordinat kontrolü tamamlandı (Maden: {maden_toplandi}, Kayıtlı Adımlar: {kayitli_tamamlandi}).")
        return sonuc

    def ozel_makro_calistir(self, birlik_sayisi: int = 1):
        makro_yol = os.path.join(self.kok_dizin, "makro.json")
        if not os.path.exists(makro_yol):
            self.log("Kayıtlı makro.json bulunamadı.")
            return False
        with open(makro_yol, "r", encoding="utf-8") as f:
            adimlar = json.load(f)
        if not adimlar:
            self.log("makro.json boş, önce şablon adımı ekleyin.")
            return False

        ref_w = self.ayarlar.get("cihaz", {}).get("referans_genislik", 720)
        ref_h = self.ayarlar.get("cihaz", {}).get("referans_yukseklik", 1280)
        dev_w, dev_h = self.adb.cihaz_boyutu()

        for b_idx in range(1, birlik_sayisi + 1):
            if not self.aktif_mi():
                break
            self.log(f"--- {b_idx}. Birlik için özel makro döngüsü ---")
            for idx, adim in enumerate(adimlar, 1):
                if not self.aktif_mi():
                    break
                if not self.girdi.bekle_sabit(adim.get("wait", 1.0)):
                    break
                tur = adim.get("type", "tap")
                if tur == "swipe":
                    self.girdi.kaydir(adim["x1"], adim["y1"], adim["x2"], adim["y2"], adim.get("duration", 300), f"Adım {idx}")
                elif tur == "image":
                    sablon = adim["template"]
                    esik = float(adim.get("threshold", 0.78))
                    sure = float(adim.get("timeout", 8.0))
                    if not self.akilli_tikla(sablonlar=[sablon], esik=esik, sure_sn=sure):
                        self.log(f"Şablon bulunamadı: {sablon}")
                else:
                    tx, ty = adim["x"], adim["y"]
                    norm_y = ty * (ref_h / dev_h)
                    norm_x = tx * (ref_w / dev_w)
                    if birlik_sayisi > 1 and 1090 <= norm_y <= 1170 and norm_x < 550:
                        tx = int((135 + (b_idx - 1) * 180) * (dev_w / ref_w))
                    self.girdi.dokun(tx, ty, f"Adım {idx}/{len(adimlar)}")
            if self.aktif_mi():
                self.saldiri_bildir()
            time.sleep(1.0)
        return True

    def calistir(self, mod: str = "makro", birlik_sayisi: int = 1):
        if mod == "kaynak":
            return self.hizli_topla()
        return self.ozel_makro_calistir(birlik_sayisi=birlik_sayisi)
