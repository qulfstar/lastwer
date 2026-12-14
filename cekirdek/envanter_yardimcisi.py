import re
import time


class EnvanterYardimcisi:
    """
    Ana HUD üzerinden canlı Enerji/Elmas değerlerini okur ve gerektiğinde
    Envanter (Özel -> Enerji 50/10, Kaynaklar -> Elmas 10/10.0K) sekmelerinden
    alt açıklama doğrulaması yaparak güvenli şekilde paket kullanır.
    """

    # 4 sütun x 4 satır Envanter ızgara merkez oranları (720x1280 referans)
    IZGARA_X = (0.145, 0.382, 0.618, 0.855)
    IZGARA_Y = (0.205, 0.348, 0.492, 0.625)

    def __init__(self, baglam: dict):
        self.baglam = baglam
        self.ayarlar = baglam["ayarlar"]
        self.adb = baglam["adb"]
        self.girdi = baglam["girdi"]
        self.ocr = baglam["ocr"]
        self.sablon = baglam["sablon"]
        self.algilayici = baglam["algilayici"]
        self.sifirla = baglam["sifirla"]
        self.log = baglam["log"]
        self.enerji_paketi_bildir = baglam.get("enerji_paketi_bildir", lambda: True)
        self.enerji_paketi_kullanilabilir_mi = baglam.get("enerji_paketi_kullanilabilir_mi", lambda: True)
        self.hud_istatistik_guncelle = baglam.get("hud_istatistik_guncelle", lambda **kw: None)
        self._alt_kontrol = baglam.get("alt_gorev_aktif_kontrol", lambda: True)

    def _aktif_mi(self) -> bool:
        return self._alt_kontrol()

    @staticmethod
    def _sayi_coz_enerji(metin: str):
        if not metin:
            return None
        temiz = metin.strip().replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
        if any(harf in temiz.upper() for harf in ("M", "K", "B", "%")):
            return None
        # İnşaat/Araştırma kuyruğu ("0/2", "1/2") gibi paydası küçük oranları enerji sanma
        if "/" in temiz:
            sol, sag = temiz.split("/", 1)
            payda_m = re.findall(r"\d+", sag)
            if payda_m and int(payda_m[0]) <= 20:
                return None
            temiz = sol.strip()
        rakamlar = re.findall(r"\b\d{1,3}\b", temiz)
        if not rakamlar:
            return None
        deger = int(rakamlar[0])
        if 0 <= deger <= 500:
            return deger
        return None

    @staticmethod
    def _sayi_coz_elmas(metin: str):
        if not metin:
            return None
        temiz = metin.strip().upper().replace(" ", "")
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*([KM])?", temiz)
        if not m:
            return None
        ham = m.group(1)
        son_ek = m.group(2)
        try:
            if son_ek == "K":
                return int(float(ham.replace(",", ".")) * 1000)
            if son_ek == "M":
                return int(float(ham.replace(",", ".")) * 1_000_000)
            # "18,015" veya "18.015" binlik ayırıcı kontrolü
            if re.match(r"^\d{1,3}([.,]\d{3})+$", ham):
                return int(ham.replace(",", "").replace(".", ""))
            return int(float(ham.replace(",", "")))
        except Exception:
            return None

    def _roi_oku(self, kare, x1_r: float, y1_r: float, x2_r: float, y2_r: float, modlar=(0, 2, 1)):
        if kare is None:
            return []
        h, w = kare.shape[:2]
        x1, y1 = max(0, int(w * x1_r)), max(0, int(h * y1_r))
        x2, y2 = min(w, int(w * x2_r)), min(h, int(h * y2_r))
        if x2 <= x1 or y2 <= y1:
            return []
        parca = kare[y1:y2, x1:x2]
        sonuclar = []
        for mod in modlar:
            kutular = self.ocr.kutulari_oku(parca, bolge=None, min_skor=0.25, kontrast=mod)
            if kutular:
                for cx, cy, metin, skor in kutular:
                    sonuclar.append((cx + x1, cy + y1, metin, skor))
                if mod == 0:
                    break
        return sonuclar

    def hud_enerji_oku(self, kare) -> int | None:
        if kare is None:
            return None
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        durum = self.algilayici.tespit_et(kare)
        if durum not in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI):
            return None

        # Hem Ana Üs hem Dünya Haritası ekranında sol-üst avatar altındaki yeşil enerji çubuğu (⚡ 141 / 151)
        # Avatar seviyesi (y<0.070) ve 0/2 inşaat satırı (y>0.118) dışarıda kalır.
        for mod in (2, 0, 1):
            for _, _, metin, _ in self._roi_oku(kare, 0.036, 0.076, 0.175, 0.114, modlar=(mod,)):
                val = self._sayi_coz_enerji(metin)
                if val is not None:
                    return val
        return None

    def hud_elmas_oku(self, kare) -> int | None:
        if kare is None:
            return None
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        durum = self.algilayici.tespit_et(kare)
        if durum not in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI):
            return None

        # Sağ-üst kırmızı elmas kutusu (18,015)
        for mod in (2, 0, 1):
            for _, _, metin, _ in self._roi_oku(kare, 0.84, 0.030, 0.995, 0.068, modlar=(mod,)):
                val = self._sayi_coz_elmas(metin)
                if val is not None:
                    return val
        return None

    def hud_guncelle(self, kare=None) -> tuple[int | None, int | None]:
        if kare is None:
            kare = self.adb.ekran_goruntusu_al(max_yas=0.45)
        if kare is None:
            return None, None
        enerji = self.hud_enerji_oku(kare)
        elmas = self.hud_elmas_oku(kare)
        if enerji is not None or elmas is not None:
            self.hud_istatistik_guncelle(enerji=enerji, elmas=elmas)
        return enerji, elmas

    def _envanterde_mi(self, kare) -> bool:
        if kare is None:
            return False
        ust_kutular = self._roi_oku(kare, 0.0, 0.0, 1.0, 0.145, modlar=(0, 1))
        baslik, _ = self.ocr._kutularda_ara(ust_kutular, ["Envanter"])
        sekme, _ = self.ocr._kutularda_ara(ust_kutular, ["Özel", "Kaynaklar", "Hızlandırma", "Kahramanlar", "Donanım", "Hediye"])
        return bool(baslik or sekme)

    def envanter_ac(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if self._envanterde_mi(kare):
            return True

        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        durum = self.algilayici.tespit_et(kare)
        if durum not in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI):
            self.sifirla.ana_ekrana_don(3)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            durum = self.algilayici.tespit_et(kare)

        if kare is not None:
            konum, eslesen = self.ocr.metin_bul(kare, "Envanter", bolge="sag_alt", kontrast_yedek=False)
            if not konum:
                konum, _ = self.sablon.karede_bul(kare, "envanter.png", esik=0.72, coklu_olcek=True)
            if not konum:
                konum, eslesen = self.ocr.metin_bul(kare, "Envanter", bolge="sag_alt", kontrast_yedek=True)
            if konum:
                self.girdi.dokun(konum[0], konum[1], f'[ENVANTER] Aç ({eslesen or "ikon"})')
            elif durum in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI):
                self.girdi.oran_dokun(0.91, 0.80, "[ENVANTER] Sağ-alt Envanter butonu")
            else:
                self.log("[ENVANTER] Ana üs/harita ekranına geçilemediği için Envanter açılamadı.")
                return False

            for _ in range(3):
                self.girdi.bekle(0.9, 1.2)
                kare2 = self.adb.ekran_goruntusu_al(zorla=True)
                if self._envanterde_mi(kare2):
                    return True
        self.log("[ENVANTER] Envanter penceresi doğrulanamadı.")
        self.sifirla.ana_ekrana_don(3)
        return False

    def _sekme_ac(self, sekme_adi: str, yedek_x_oran: float) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        kutular = self._roi_oku(kare, 0.01, 0.065, 0.99, 0.145, modlar=(1, 0, 2))
        konum, eslesen = self.ocr._kutularda_ara(kutular, [sekme_adi])
        if konum:
            self.girdi.dokun(konum[0], konum[1], f'[ENVANTER] "{eslesen}" sekmesi')
        else:
            self.girdi.oran_dokun(yedek_x_oran, 0.105, f"[ENVANTER] {sekme_adi} sekmesi")
        self.girdi.bekle(0.6, 0.9)
        return True

    def _aciklama_metni_al(self, kare) -> tuple[str, str]:
        """
        Envanter alt açıklama panelini (0.67*h .. 0.82*h) okur.
        Dönüş: (temiz_baslik, temiz_tum_aciklama)
        """
        if kare is None:
            return "", ""
        h = kare.shape[0]
        kutular = self._roi_oku(kare, 0.03, 0.67, 0.97, 0.82, modlar=(0, 2))
        if not kutular:
            return "", ""
        min_cy = min(cy for _, cy, _, _ in kutular)
        baslik_satirlari = [m for _, cy, m, _ in kutular if cy <= min_cy + int(h * 0.025)]
        tum_satirlar = [m for _, _, m, _ in kutular]
        baslik = self.ocr.turkce_temizle(" ".join(baslik_satirlari or tum_satirlar[:1]))
        aciklama = self.ocr.turkce_temizle(" ".join(tum_satirlar))
        return baslik, aciklama

    @classmethod
    def _enerji_aciklamasi_dogrula(cls, baslik: str, aciklama: str) -> bool:
        if not aciklama:
            return False
        yasakli = ("kupon", "sandik", "emoji", "beceri", "skill", "takas", "exp", "cerceve", "gorunum", "elmas", "vip", "hediye")
        if any(y in aciklama for y in yasakli):
            return False
        anahtar = ("dayaniklilik", "enerji", "stamina")
        return any(k in baslik for k in anahtar) or any(k in aciklama for k in anahtar)

    @classmethod
    def _elmas_aciklamasi_dogrula(cls, baslik: str, aciklama: str) -> bool:
        if not baslik or not aciklama:
            return False
        yasakli = ("sandik", "secim", "emoji", "gida", "demir", "altin", "tahvil", "kutusu", "kupon", "hizlandirma")
        if any(y in baslik or y in aciklama for y in yasakli):
            return False
        return ("elmas" in baslik) and ("kazanmak" in aciklama or "elmas" in aciklama)

    def _kart_enerji_adaylari(self, kare) -> list[tuple[int, int, int]]:
        """
        Özel sekmesinde (0.14*h .. 0.67*h) üst rozetinde '50'/'10' yazan veya
        mor/yeşil zemin + altın şimşek imzasına sahip kart koordinatlarını döndürür.
        """
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        adaylar = []

        # 1) Öncelik: Kartın yatay merkezindeki '50' veya '10' üst rozetleri (sağ-alt köşedeki stok adedi x olarak sağa yaslıdır)
        for ox, oy, metin, _ in self._roi_oku(kare, 0.03, 0.14, 0.97, 0.63, modlar=(0, 2)):
            temiz = self.ocr.turkce_temizle(metin)
            if temiz in ("50", "10"):
                en_yakin_x = min((int(w * rx) for rx in self.IZGARA_X), key=lambda cx_col: abs(ox - cx_col))
                if abs(ox - en_yakin_x) <= int(w * 0.038):
                    hedef_y = min(int(h * 0.64), oy + int(h * 0.042))
                    adaylar.append((150 if temiz == "50" else 140, en_yakin_x, hedef_y))

        # 2) Görsel renk imza taraması: Mor(50: ~0.64) veya Yeşil(10: ~0.49) kart + Altın merkez şimşek
        for ry in self.IZGARA_Y:
            for rx in self.IZGARA_X:
                cx, cy = int(w * rx), int(h * ry)
                kx1, ky1 = max(0, int(w * (rx - 0.085))), max(0, int(h * (ry - 0.058)))
                kx2, ky2 = min(w, int(w * (rx + 0.085))), min(h, int(h * (ry + 0.058)))
                kart = kare[ky1:ky2, kx1:kx2]
                if kart.size == 0:
                    continue
                kh, kw = kart.shape[:2]
                merkez = kart[int(kh * 0.25):int(kh * 0.80), int(kw * 0.25):int(kw * 0.75)]
                hsv_k = cv2.cvtColor(kart, cv2.COLOR_BGR2HSV)
                hsv_m = cv2.cvtColor(merkez, cv2.COLOR_BGR2HSV)

                altin_mask = cv2.inRange(hsv_m, np.array([15, 130, 185]), np.array([34, 255, 255]))
                mor_mask = cv2.inRange(hsv_k, np.array([120, 60, 80]), np.array([162, 255, 255]))
                yesil_mask = cv2.inRange(hsv_k, np.array([46, 70, 75]), np.array([88, 255, 255]))

                altin_oran = cv2.countNonZero(altin_mask) / max(1, merkez.shape[0] * merkez.shape[1])
                mor_oran = cv2.countNonZero(mor_mask) / max(1, kart.shape[0] * kart.shape[1])
                yesil_oran = cv2.countNonZero(yesil_mask) / max(1, kart.shape[0] * kart.shape[1])

                if altin_oran >= 0.36 and (mor_oran >= 0.48 or yesil_oran >= 0.42):
                    if not any(abs(cx - ax) < int(w * 0.12) and abs(cy - ay) < int(h * 0.09) for _, ax, ay in adaylar):
                        puan = 100 if mor_oran >= 0.48 else 90
                        adaylar.append((puan, cx, cy))

        adaylar.sort(key=lambda item: item[0], reverse=True)
        return adaylar

    def _kart_elmas_adaylari(self, kare) -> list[tuple[int, int, int]]:
        """
        Kaynaklar sekmesinde kırmızı kristal elmas kartlarını tespit eder.
        Küçük paketi (10 Elmas) 10.0K büyük paketine göre önceliklendirir.
        """
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        ocr_kutular = self._roi_oku(kare, 0.03, 0.14, 0.97, 0.65, modlar=(0, 2))
        adaylar = []

        for ry in self.IZGARA_Y:
            for rx in self.IZGARA_X:
                cx, cy = int(w * rx), int(h * ry)
                kx1, ky1 = max(0, int(w * (rx - 0.085))), max(0, int(h * (ry - 0.058)))
                kx2, ky2 = min(w, int(w * (rx + 0.085))), min(h, int(h * (ry + 0.058)))
                kart = kare[ky1:ky2, kx1:kx2]
                if kart.size == 0:
                    continue
                kh, kw = kart.shape[:2]
                merkez = kart[int(kh * 0.22):int(kh * 0.80), int(kw * 0.20):int(kw * 0.80)]
                hsv_m = cv2.cvtColor(merkez, cv2.COLOR_BGR2HSV)
                m1 = cv2.inRange(hsv_m, np.array([0, 135, 150]), np.array([11, 255, 255]))
                m2 = cv2.inRange(hsv_m, np.array([168, 135, 150]), np.array([180, 255, 255]))
                kirmizi_oran = cv2.countNonZero(cv2.bitwise_or(m1, m2)) / max(1, merkez.shape[0] * merkez.shape[1])
                if kirmizi_oran < 0.12:
                    continue

                # Kart üst rozetinde 10 / 100 vs 10.0K / 1.0K ayrımı
                etiket_metin = ""
                for ox, oy, metin, _ in ocr_kutular:
                    if kx1 <= ox <= kx2 and ky1 <= oy <= int(ky1 + kh * 0.45):
                        etiket_metin += " " + self.ocr.turkce_temizle(metin)
                if "10" in etiket_metin and "k" not in etiket_metin:
                    puan = 120
                elif "100" in etiket_metin and "k" not in etiket_metin:
                    puan = 110
                elif "k" in etiket_metin:
                    puan = 85
                else:
                    puan = 95
                adaylar.append((puan, cx, cy))

        adaylar.sort(key=lambda item: item[0], reverse=True)
        return adaylar

    def _envanter_kullan_butonuna_bas(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h = kare.shape[0]
        konum, eslesen = self.ocr.metin_bul(kare, "Kullan", bolge="alt", kontrast_yedek=True)
        if konum:
            self.girdi.dokun(konum[0], konum[1], f'[ENVANTER] "{eslesen}" basıldı')
        else:
            self.girdi.oran_dokun(0.50, 0.93, "[ENVANTER] Kullan butonu")
        self.girdi.bekle(0.65, 0.95)

        # Eğer 'Kullan' ikinci bir onay penceresi açtıysa (y: 0.48..0.85 aralığında onay butonu) onu da onayla
        kare2 = self.adb.ekran_goruntusu_al(zorla=True)
        if kare2 is not None:
            kutular = self._roi_oku(kare2, 0.18, 0.48, 0.82, 0.85, modlar=(0, 2, 1))
            onay, onay_m = self.ocr._kutularda_ara(kutular, ["Onayla", "Kullan", "Tamam"])
            if onay and onay[1] < int(h * 0.86):
                self.girdi.dokun(onay[0], onay[1], f'[ENVANTER] Onay "{onay_m}"')
                self.girdi.bekle(0.55, 0.85)
        return True

    def enerji_kullan_envanterden(self, paket_sayisi: int = 1) -> bool:
        if not self.enerji_paketi_kullanilabilir_mi():
            return False
        if not self.envanter_ac():
            return False

        kullanilan = 0
        try:
            self._sekme_ac("Özel", 0.11)
            for _sayfa in range(5):
                if not self._aktif_mi() or kullanilan >= paket_sayisi:
                    break
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                adaylar = self._kart_enerji_adaylari(kare)
                for _, cx, cy in adaylar:
                    if not self._aktif_mi() or not self.enerji_paketi_kullanilabilir_mi():
                        break
                    self.girdi.dokun(cx, cy, "[ENVANTER] Enerji adayı seçildi")
                    self.girdi.bekle(0.45, 0.65)
                    kare_detay = self.adb.ekran_goruntusu_al(zorla=True)
                    baslik, aciklama = self._aciklama_metni_al(kare_detay)
                    if not self._enerji_aciklamasi_dogrula(baslik, aciklama):
                        self.log(f"[ENVANTER] Doğrulama reddedildi (Enerji değil: '{baslik or aciklama[:40]}').")
                        continue
                    if not self.enerji_paketi_bildir():
                        return kullanilan > 0
                    self.log(f"[ENVANTER] Enerji paketi doğrulandı: '{baslik}'")
                    self._envanter_kullan_butonuna_bas()
                    kullanilan += 1
                    if kullanilan >= paket_sayisi:
                        return True
                if kullanilan == 0 and kare is not None:
                    h, w = kare.shape[:2]
                    self.girdi.kaydir(w // 2, int(h * 0.56), w // 2, int(h * 0.30), 750, "[ENVANTER] Özel aşağı kaydır")
                    self.girdi.bekle(0.9, 1.2)
            if kullanilan == 0:
                self.log("[ENVANTER] Özel sekmesinde doğrulanmış Enerji (50/10) öğesi bulunamadı.")
        finally:
            self.sifirla.ana_ekrana_don(3)
        return kullanilan > 0

    def elmas_kullan_envanterden(self, paket_sayisi: int = 1) -> bool:
        if not self.envanter_ac():
            return False

        kullanilan = 0
        try:
            self._sekme_ac("Kaynaklar", 0.27)
            for _sayfa in range(3):
                if not self._aktif_mi() or kullanilan >= paket_sayisi:
                    break
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                adaylar = self._kart_elmas_adaylari(kare)
                for _, cx, cy in adaylar:
                    if not self._aktif_mi():
                        break
                    self.girdi.dokun(cx, cy, "[ENVANTER] Elmas adayı seçildi")
                    self.girdi.bekle(0.45, 0.65)
                    kare_detay = self.adb.ekran_goruntusu_al(zorla=True)
                    baslik, aciklama = self._aciklama_metni_al(kare_detay)
                    if not self._elmas_aciklamasi_dogrula(baslik, aciklama):
                        self.log(f"[ENVANTER] Doğrulama reddedildi (Elmas değil: '{baslik or aciklama[:40]}').")
                        continue
                    self.log(f"[ENVANTER] Elmas paketi doğrulandı: '{baslik}'")
                    self._envanter_kullan_butonuna_bas()
                    kullanilan += 1
                    if kullanilan >= paket_sayisi:
                        return True
                if kullanilan == 0 and kare is not None:
                    h, w = kare.shape[:2]
                    self.girdi.kaydir(w // 2, int(h * 0.56), w // 2, int(h * 0.30), 750, "[ENVANTER] Kaynaklar aşağı kaydır")
                    self.girdi.bekle(0.9, 1.2)
            if kullanilan == 0:
                self.log("[ENVANTER] Kaynaklar sekmesinde doğrulanmış Elmas öğesi bulunamadı.")
        finally:
            self.sifirla.ana_ekrana_don(3)
        return kullanilan > 0

    def dusuk_enerji_kontrol(self, kare=None) -> bool:
        ayar = self.baglam.get("ayarlar", self.ayarlar)
        esik = int(ayar.get("dongu", {}).get("enerji_esigi", 20) or 0)
        if esik <= 0 or not self.enerji_paketi_kullanilabilir_mi():
            return False
        enerji, _ = self.hud_guncelle(kare)
        if enerji is None or enerji > esik:
            return False

        # Tek karelik OCR hatasını önlemek için ikinci taze kare ile doğrula
        self.girdi.bekle(0.35, 0.5)
        kare2 = self.adb.ekran_goruntusu_al(zorla=True)
        enerji2, _ = self.hud_guncelle(kare2)
        if enerji2 is not None and enerji2 > esik:
            return False

        guncel = enerji2 if enerji2 is not None else enerji
        self.log(f"[ENERJİ] Enerji düşük ({guncel} <= {esik}), Envanter -> Özel sekmesinden dolduruluyor...")
        ok = self.enerji_kullan_envanterden(paket_sayisi=1)
        if ok:
            self.hud_guncelle(self.adb.ekran_goruntusu_al(zorla=True))
        return ok

    def dusuk_elmas_kontrol(self, kare=None) -> bool:
        if kare is not None:
            elmas_uyari, _ = self.ocr.metin_bul(
                kare,
                ["Yetersiz Elmas", "Elmas yetersiz", "Elmas eksik", "Not enough Diamonds"],
                bolge=None,
                kontrast_yedek=True,
            )
            if elmas_uyari:
                self.log("[ELMAS] Yetersiz Elmas uyarısı algılandı, Envanter -> Kaynaklar'dan açılıyor...")
                carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.72, coklu_olcek=True)
                if carpi:
                    self.girdi.dokun(carpi[0], carpi[1], "[ELMAS] Uyarı penceresi kapat")
                    self.girdi.bekle(0.4, 0.6)
                self.sifirla.ana_ekrana_don(2)
                return self.elmas_kullan_envanterden(paket_sayisi=1)

        ayar = self.baglam.get("ayarlar", self.ayarlar)
        esik = int(ayar.get("dongu", {}).get("elmas_esigi", 100) or 0)
        if esik <= 0:
            return False
        _, elmas = self.hud_guncelle(kare)
        if elmas is None or elmas >= esik:
            return False

        # Tek karelik OCR hatasına karşı 2. kare doğrulaması
        self.girdi.bekle(0.35, 0.5)
        kare2 = self.adb.ekran_goruntusu_al(zorla=True)
        _, elmas2 = self.hud_guncelle(kare2)
        if elmas2 is not None and elmas2 >= esik:
            return False

        guncel = elmas2 if elmas2 is not None else elmas
        self.log(f"[ELMAS] Elmas düşük ({guncel} < {esik}), Envanter -> Kaynaklar'dan açılıyor...")
        ok = self.elmas_kullan_envanterden(paket_sayisi=1)
        if ok:
            self.hud_guncelle(self.adb.ekran_goruntusu_al(zorla=True))
        return ok

    def enerji_popup_coz(self, kare=None) -> bool:
        """
        Savaş/Ralli/Radar başlatırken 'Enerjiyi geri kazan' penceresi çıkarsa:
        önce pencere içindeki ücretsiz 'Kullan' butonunu dener (Elmasla 'Satın Al'a basmaz),
        olmazsa Envanter -> Özel sekmesine gidip 50/10 Enerji kullanır.
        """
        if kare is None:
            kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        if not self.ocr.metin_bul(kare, ["Enerjiyi geri kazan", "Dayanıklılık", "Enerji Yetersiz"], bolge="ust", kontrast_yedek=True)[0]:
            return False

        if not self.enerji_paketi_kullanilabilir_mi():
            carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.72, coklu_olcek=True)
            if carpi:
                self.girdi.dokun(carpi[0], carpi[1], "[ENERJİ] Oturum sınırı dolu, kapatılıyor")
            return False

        # Pencere içinde doğrudan 'Kullan' varsa (ve 'Satın Al' değilse) tıkla
        kutular = self._roi_oku(kare, 0.12, 0.42, 0.88, 0.88, modlar=(0, 2, 1))
        kullan_konum, kullan_m = self.ocr._kutularda_ara(kutular, ["Kullan", "Onayla"])
        satin_al, _ = self.ocr._kutularda_ara(kutular, ["Satın Al", "Al"])
        if kullan_konum and (not satin_al or max(abs(kullan_konum[0] - satin_al[0]), abs(kullan_konum[1] - satin_al[1])) > 25):
            if self.enerji_paketi_bildir():
                self.log(f'[ENERJİ] Açılır pencereden "{kullan_m}" kullanılıyor...')
                self.girdi.dokun(kullan_konum[0], kullan_konum[1], f'[OCR:"{kullan_m}"] Enerji Kullan')
                self.girdi.bekle(0.6, 0.9)
                kare_son = self.adb.ekran_goruntusu_al(zorla=True)
                carpi, _ = self.sablon.karede_bul(kare_son, "carpi.png", esik=0.72, coklu_olcek=True)
                if carpi:
                    self.girdi.dokun(carpi[0], carpi[1], "[ENERJİ] Pencere kapat")
                    self.girdi.bekle(0.5, 0.8)
                return True
            return False

        # Pencere içinde ücretsiz Kullan yoksa kapat ve Envanter -> Özel'den kullan
        self.log("[ENERJİ] Açılır pencerede ücretsiz 'Kullan' bulunamadı, Envanter -> Özel deneniyor...")
        carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.72, coklu_olcek=True)
        if carpi:
            self.girdi.dokun(carpi[0], carpi[1], "[ENERJİ] Pencere kapat")
            self.girdi.bekle(0.5, 0.8)
        return self.enerji_kullan_envanterden(paket_sayisi=1)
