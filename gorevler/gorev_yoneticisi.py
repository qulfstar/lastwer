import importlib.util
import os
from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

GOREV_KATALOGU = [
    {"kod": "ittifak", "ad": "İttifak (Hediye + Yardım + Teknoloji)"},
    {"kod": "ittifak_kazi", "ad": "İttifak Kazısı (Sohbet + Harita)"},
    {"kod": "ittifak_yardim", "ad": "İttifak Yardımı (Tekil)"},
    {"kod": "ittifak_hediye", "ad": "İttifak Hediyeleri (Tekil)"},
    {"kod": "ittifak_teknoloji", "ad": "İttifak Teknolojisi (Tekil)"},
    {"kod": "vip", "ad": "VIP Sandık (Günlük)"},
    {"kod": "kaynak", "ad": "Üs Kaynakları Toplama"},
    {"kod": "asker", "ad": "Asker Eğitimi (Kışla)"},
    {"kod": "hastane", "ad": "Hastane (Yaralı İyileştirme)"},
    {"kod": "arastirma", "ad": "Araştırma Merkezi (Teknoloji)"},
    {"kod": "radar", "ad": "Radar Görevleri (VS Korumalı)"},
    {"kod": "gizli", "ad": "Gizli Görevler"},
    {"kod": "kamyon", "ad": "Ticaret Kamyonları (UR / SSR)"},
    {"kod": "kiyamet", "ad": "Kıyamet Eliti Rallisi"},
    {"kod": "ralli", "ad": "İttifak Rallisine Katıl"},
    {"kod": "patron", "ad": "Aranan Patron"},
    {"kod": "ittifak_savasi", "ad": "İttifak Savaşı"},
    {"kod": "zombi_istilasi", "ad": "Zombi İstilası"},
    {"kod": "silah_yarisi", "ad": "Silah Yarışı / VS Kontrolü"},
    {"kod": "ozel_makro", "ad": "Özel Makro (makro.json)"},
]

GOREV_ADLARI = {g["kod"]: g["ad"] for g in GOREV_KATALOGU}

ONERILEN_GOREVLER = [
    "ittifak",
    "ittifak_kazi",
    "vip",
    "kaynak",
    "asker",
    "hastane",
    "arastirma",
    "radar",
    "gizli",
    "kamyon",
    "kiyamet",
    "silah_yarisi",
]


def _sinif_yukle(dosya_yolu: str, sinif_adi: str):
    spec = importlib.util.spec_from_file_location(sinif_adi, dosya_yolu)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return getattr(modul, sinif_adi)


class GorevYoneticisi:
    """
    Tüm modüler görev klasörlerini (00_korumalar .. 05_etkinlikler) yükler ve
    tek bir merkezi arayüzden yönetir.
    """

    def __init__(self, baglam: dict):
        self.baglam = baglam
        kok = os.path.join(baglam["kok_dizin"], "gorevler")

        self.pencere_kapatma = _sinif_yukle(os.path.join(kok, "00_korumalar", "pencere_kapatma.py"), "PencereKapatma")(baglam)
        self.baglanti_koruma = _sinif_yukle(os.path.join(kok, "00_korumalar", "baglanti_koruma.py"), "BaglantiKoruma")(baglam)
        self.kalkan_koruma = _sinif_yukle(os.path.join(kok, "00_korumalar", "kalkan_koruma.py"), "KalkanKoruma")(baglam)

        self.ittifak_kazi = _sinif_yukle(os.path.join(kok, "01_anlik_tetikleyiciler", "ittifak_kazi.py"), "IttifakKazi")(baglam)
        self.ittifak_yardim = _sinif_yukle(os.path.join(kok, "01_anlik_tetikleyiciler", "ittifak_yardim.py"), "IttifakYardim")(baglam)
        self.otomatik_ralli = _sinif_yukle(os.path.join(kok, "01_anlik_tetikleyiciler", "otomatik_ralli.py"), "OtomatikRalli")(baglam)

        self.kaynak_toplayici = _sinif_yukle(os.path.join(kok, "02_us_yonetimi", "kaynak_toplayici.py"), "KaynakToplayici")(baglam)
        self.asker_egitimi = _sinif_yukle(os.path.join(kok, "02_us_yonetimi", "asker_egitimi.py"), "AskerEgitimi")(baglam)
        self.hastane_iyilestirme = _sinif_yukle(os.path.join(kok, "02_us_yonetimi", "hastane_iyilestirme.py"), "HastaneIyilestirme")(baglam)
        self.arastirma_merkezi = _sinif_yukle(os.path.join(kok, "02_us_yonetimi", "arastirma_merkezi.py"), "ArastirmaMerkezi")(baglam)

        self.ticaret_kamyonlari = _sinif_yukle(os.path.join(kok, "03_dunya_ve_ticaret", "ticaret_kamyonlari.py"), "TicaretKamyonlari")(baglam)
        self.gizli_gorevler = _sinif_yukle(os.path.join(kok, "03_dunya_ve_ticaret", "gizli_gorevler.py"), "GizliGorevler")(baglam)
        self.radar_gorevleri = _sinif_yukle(os.path.join(kok, "03_dunya_ve_ticaret", "radar_gorevleri.py"), "RadarGorevleri")(baglam)

        self.ittifak_rutin = _sinif_yukle(os.path.join(kok, "04_gunluk_rutinler", "ittifak_teknoloji_hediye.py"), "IttifakTeknolojiHediye")(baglam)
        self.aranan_patron = _sinif_yukle(os.path.join(kok, "04_gunluk_rutinler", "aranan_patron.py"), "ArananPatron")(baglam)
        self.vip_ve_magaza = _sinif_yukle(os.path.join(kok, "04_gunluk_rutinler", "vip_ve_magaza.py"), "VipVeMagaza")(baglam)

        self.ittifak_savasi = _sinif_yukle(os.path.join(kok, "05_etkinlikler", "ittifak_savasi.py"), "IttifakSavasi")(baglam)
        self.zombi_istilasi = _sinif_yukle(os.path.join(kok, "05_etkinlikler", "zombi_istilasi.py"), "ZombiIstilasi")(baglam)
        self.silah_yarisi_vs = _sinif_yukle(os.path.join(kok, "05_etkinlikler", "silah_yarisi_vs.py"), "SilahYarisiVs")(baglam)

        # Her görevin başında zorunlu "Doğru ekranda mıyım?" Durum Makinesi beklentileri
        ana_ekranlar = (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI)
        self.asker_egitimi.gereken_ekran = (EkranDurumu.ANA_US,)
        self.hastane_iyilestirme.gereken_ekran = (EkranDurumu.ANA_US,)
        self.arastirma_merkezi.gereken_ekran = (EkranDurumu.ANA_US,)
        self.ticaret_kamyonlari.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.gizli_gorevler.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.radar_gorevleri.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.otomatik_ralli.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.aranan_patron.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.zombi_istilasi.gereken_ekran = (EkranDurumu.DUNYA_HARITASI,)
        self.ittifak_kazi.gereken_ekran = ana_ekranlar
        self.ittifak_yardim.gereken_ekran = ana_ekranlar
        self.ittifak_rutin.gereken_ekran = ana_ekranlar
        self.vip_ve_magaza.gereken_ekran = ana_ekranlar
        self.ittifak_savasi.gereken_ekran = ana_ekranlar
        self.silah_yarisi_vs.gereken_ekran = ana_ekranlar

    def guvenlik_kontrolu_yap(self):
        self.baglanti_koruma.guvenli_calistir()
        self.kalkan_koruma.guvenli_calistir()
        env = self.baglam.get("envanter")
        if env is not None:
            env.hud_guncelle()
            env.dusuk_elmas_kontrol()
            env.dusuk_enerji_kontrol()

    def anlik_izleme_adimi(self):
        """
        Döngü aralarındaki boş bekleme sırasında tek ortak ADB karesiyle
        sadece hafif yerel tetikleyicileri (Hızlı Yardım + Kazı + Bağlantı) kontrol eder.
        """
        kare = self.baglam["adb"].ekran_goruntusu_al(max_yas=0.45)
        if kare is None:
            return
        self.baglanti_koruma.guvenli_calistir()
        yardim_konum = None
        for y_ad in ("hizliyardim.png", "el_sikisma.png", "help_quick.png"):
            yardim_konum, _ = self.baglam["sablon"].karede_bul(kare, y_ad, esik=0.78)
            if yardim_konum:
                break
        if yardim_konum:
            self.baglam["girdi"].dokun(yardim_konum[0], yardim_konum[1], "[ANLIK] Hızlı İttifak Yardımı")
            return

        kazi_konum, _ = self.baglam["sablon"].karede_bul(kare, "dig_chat.png", esik=0.78)
        if not kazi_konum:
            kazi_konum, _ = self.baglam["sablon"].karede_bul(kare, "kazi_ikon.png", esik=0.78)
        if kazi_konum:
            self.ittifak_kazi.guvenli_calistir()

    def _tek_adim_calistir(self, kod: str, ralli_turu: int, birlik_sayisi: int, ittifak_savasi_turu: int):
        alt_baslat = self.baglam.get("alt_gorev_baslat", lambda k: None)
        alt_bitir = self.baglam.get("alt_gorev_bitir", lambda k: None)
        alt_baslat(kod)
        try:
            if kod == "ittifak":
                return self.ittifak_rutin.guvenli_calistir(alt_mod="tam")
            if kod == "ittifak_hediye":
                return self.ittifak_rutin.guvenli_calistir(alt_mod="hediye")
            if kod == "ittifak_yardim":
                return self.ittifak_yardim.guvenli_calistir()
            if kod == "ittifak_teknoloji":
                return self.ittifak_rutin.guvenli_calistir(alt_mod="teknoloji")
            if kod == "ittifak_kazi":
                return self.ittifak_kazi.guvenli_calistir()
            if kod == "gizli":
                return self.gizli_gorevler.guvenli_calistir()
            if kod == "kiyamet":
                return self.otomatik_ralli.guvenli_calistir(tur_sayisi=ralli_turu, sadece_katil=False)
            if kod == "ralli":
                return self.otomatik_ralli.guvenli_calistir(sadece_katil=True)
            if kod == "patron":
                return self.aranan_patron.guvenli_calistir()
            if kod == "kamyon":
                return self.ticaret_kamyonlari.guvenli_calistir()
            if kod == "radar":
                return self.radar_gorevleri.guvenli_calistir()
            if kod == "vip":
                return self.vip_ve_magaza.guvenli_calistir()
            if kod == "kaynak":
                return self.kaynak_toplayici.guvenli_calistir(mod="kaynak")
            if kod == "asker":
                return self.asker_egitimi.guvenli_calistir()
            if kod == "hastane":
                return self.hastane_iyilestirme.guvenli_calistir()
            if kod == "arastirma":
                return self.arastirma_merkezi.guvenli_calistir()
            if kod == "ittifak_savasi":
                return self.ittifak_savasi.guvenli_calistir(tur=ittifak_savasi_turu)
            if kod == "zombi_istilasi":
                return self.zombi_istilasi.guvenli_calistir()
            if kod == "silah_yarisi":
                return self.silah_yarisi_vs.guvenli_calistir()
            if kod == "ozel_makro":
                return self.kaynak_toplayici.guvenli_calistir(mod="makro", birlik_sayisi=birlik_sayisi)

            self.baglam["log"](f"Bilinmeyen görev kodu: {kod}")
            return False
        finally:
            alt_bitir(kod)

    def gorev_calistir(self, kod: str, ralli_turu: int = 2, birlik_sayisi: int = 1, ittifak_savasi_turu: int = 4):
        self.guvenlik_kontrolu_yap()

        if kod == "hepsi":
            aktif_liste = self.baglam.get("ayarlar", {}).get("aktif_gorevler")
            if not isinstance(aktif_liste, list) or not aktif_liste:
                aktif_liste = list(ONERILEN_GOREVLER)
            atlandi_mi = self.baglam.get("atlandi_mi", lambda k: False)
            alt_iptal_temizle = self.baglam.get("alt_iptal_temizle", lambda: False)

            for alt_kod in aktif_liste:
                if not self.baglam["kilit"].aktif_mi():
                    break
                if atlandi_mi(alt_kod):
                    continue
                self._tek_adim_calistir(alt_kod, ralli_turu, birlik_sayisi, ittifak_savasi_turu)
                if alt_iptal_temizle():
                    self.baglam["sifirla"].ana_ekrana_don(2)
            return True

        return self._tek_adim_calistir(kod, ralli_turu, birlik_sayisi, ittifak_savasi_turu)
