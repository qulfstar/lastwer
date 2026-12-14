from enum import Enum
import hashlib
import time
import numpy as np


class EkranDurumu(str, Enum):
    ANA_US = "ANA_US"
    DUNYA_HARITASI = "DUNYA_HARITASI"
    BINA_LISTESI = "BINA_LISTESI"
    YUKLENIYOR = "YUKLENIYOR"
    ITTIFAK = "ITTIFAK"
    CIKIS_ONAYI = "CIKIS_ONAYI"
    POPUP = "POPUP"
    BAGLANTI_KOPTU = "BAGLANTI_KOPTU"
    BILINMIYOR = "BILINMIYOR"


class EkranAlgilayici:
    """
    Botun o an hangi oyun ekranında olduğunu belirler.
    Bilinen durumlar için kısa süreli kare parmak izi önbelleği kullanır.
    """

    ENGEL_DURUMLARI = (
        EkranDurumu.YUKLENIYOR,
        EkranDurumu.BAGLANTI_KOPTU,
        EkranDurumu.CIKIS_ONAYI,
    )

    def __init__(self, sablon_eslestirici, ocr_okuyucu):
        self.sablon = sablon_eslestirici
        self.ocr = ocr_okuyucu
        self.son_durum = EkranDurumu.BILINMIYOR
        self._son_parmak_izi = None
        self._son_tespit_ts = 0.0

    def onbellek_sifirla(self):
        self._son_parmak_izi = None
        self._son_tespit_ts = 0.0

    def _kaydet(self, durum: EkranDurumu, parmak_izi=None) -> EkranDurumu:
        self.son_durum = durum
        if parmak_izi is not None and durum != EkranDurumu.BILINMIYOR:
            self._son_parmak_izi = parmak_izi
            self._son_tespit_ts = time.time()
        return durum

    @staticmethod
    def _kare_parmak_izi(kare) -> str:
        kucuk = kare[::16, ::16]
        return hashlib.blake2b(kucuk.tobytes(), digest_size=8).hexdigest()

    @staticmethod
    def _karanlik_yukleme_ekrani_mi(kare) -> bool:
        if kare is None or kare.size == 0:
            return False
        h, w = kare.shape[:2]
        orta = kare[int(h * 0.18):int(h * 0.78), int(w * 0.15):int(w * 0.85)]
        if orta.size == 0:
            return False
        return float(np.mean(orta)) < 14.0 and float(np.std(orta)) < 12.0

    def engel_durumu_kontrol(self, kare) -> EkranDurumu:
        """
        Tıklama öncesi ultra-hafif engel kontrolü:
        Sadece Yükleniyor, Bağlantı Koptu veya Çıkış Onayı ekranlarını yakalar.
        """
        if kare is None:
            return EkranDurumu.BILINMIYOR
        parmak_izi = self._kare_parmak_izi(kare)
        if parmak_izi == self._son_parmak_izi and (time.time() - self._son_tespit_ts) < 1.5:
            if self.son_durum in self.ENGEL_DURUMLARI:
                return self.son_durum
            return EkranDurumu.BILINMIYOR

        if self._karanlik_yukleme_ekrani_mi(kare):
            return self._kaydet(EkranDurumu.YUKLENIYOR, parmak_izi)

        kutular_orta = self.ocr.kutulari_oku(kare, bolge="orta", min_skor=0.28, kontrast=0)
        if kutular_orta:
            if self.ocr._kutularda_ara(kutular_orta, ["Yeniden Bağlan", "Tekrar Dene", "Reconnect"])[0]:
                return self._kaydet(EkranDurumu.BAGLANTI_KOPTU, parmak_izi)
            if self.ocr._kutularda_ara(kutular_orta, ["Çıkmak istiyor", "Exit game"])[0]:
                return self._kaydet(EkranDurumu.CIKIS_ONAYI, parmak_izi)
            if self.ocr._kutularda_ara(
                kutular_orta,
                ["Yükleniyor", "Loading", "Bağlanıyor", "Giriş yapılıyor", "Veri senkronize", "Initializing"],
            )[0]:
                return self._kaydet(EkranDurumu.YUKLENIYOR, parmak_izi)
        return EkranDurumu.BILINMIYOR

    def tespit_et(self, kare, onbellek_kullan: bool = True) -> EkranDurumu:
        if kare is None:
            return self._kaydet(EkranDurumu.BILINMIYOR)

        parmak_izi = self._kare_parmak_izi(kare)
        if (
            onbellek_kullan
            and self.son_durum != EkranDurumu.BILINMIYOR
            and parmak_izi == self._son_parmak_izi
            and (time.time() - self._son_tespit_ts) < 1.5
        ):
            return self.son_durum

        # 0) Yükleme / Siyah geçiş ekranı kontrolü
        if self._karanlik_yukleme_ekrani_mi(kare):
            return self._kaydet(EkranDurumu.YUKLENIYOR, parmak_izi)

        # 1) Orta bölge tek OCR taraması (Bağlantı koptu, Çıkış onayı, Yükleniyor)
        kutular_orta = self.ocr.kutulari_oku(kare, bolge="orta", min_skor=0.25, kontrast=0)
        if kutular_orta:
            if self.ocr._kutularda_ara(kutular_orta, ["Yeniden Bağlan", "Tekrar Dene", "Reconnect"])[0]:
                return self._kaydet(EkranDurumu.BAGLANTI_KOPTU, parmak_izi)
            if self.ocr._kutularda_ara(kutular_orta, ["Çıkmak istiyor", "Exit game"])[0]:
                return self._kaydet(EkranDurumu.CIKIS_ONAYI, parmak_izi)
            if self.ocr._kutularda_ara(
                kutular_orta,
                ["Yükleniyor", "Loading", "Bağlanıyor", "Giriş yapılıyor", "Veri senkronize", "Initializing"],
            )[0]:
                return self._kaydet(EkranDurumu.YUKLENIYOR, parmak_izi)

        # Alt şerit yükleniyor metni kontrolü
        if self.ocr.metin_bul(kare, ["Yükleniyor", "Loading", "Sunucuya bağlanıyor"], bolge="alt", kontrast_yedek=False)[0]:
            return self._kaydet(EkranDurumu.YUKLENIYOR, parmak_izi)

        # 2) Üst bölge tek OCR taraması (Bina Listesi ve İttifak menüleri)
        kutular_ust = self.ocr.kutulari_oku(kare, bolge="ust", min_skor=0.25, kontrast=0)
        if kutular_ust:
            if self.ocr._kutularda_ara(kutular_ust, ["Bina Listesi", "Building List"])[0]:
                return self._kaydet(EkranDurumu.BINA_LISTESI, parmak_izi)
            if self.ocr._kutularda_ara(
                kutular_ust,
                ["Ekonomi", "Askeri"],
            )[0] and self.ocr.metin_bul(kare, ["İnşaat Sırası", "Sezon"], bolge="alt", kontrast_yedek=False)[0]:
                return self._kaydet(EkranDurumu.BINA_LISTESI, parmak_izi)
            if self.ocr._kutularda_ara(
                kutular_ust,
                ["İttifak Hediyeleri", "İttifak Yardımı", "İttifak Teknolojisi", "İttifak Üyeleri", "İttifak Savaşı", "İttifak Mağazası"],
            )[0]:
                return self._kaydet(EkranDurumu.ITTIFAK, parmak_izi)

        # 3) Kapatılabilir pop-up / pencere kontrolü (ana ekran ikonlarından önce)
        if self.sablon.karede_bul(kare, "carpi.png", esik=0.80, coklu_olcek=True)[0] or self.sablon.karede_bul(kare, "x.png", esik=0.80, coklu_olcek=True)[0]:
            return self._kaydet(EkranDurumu.POPUP, parmak_izi)

        # 4) Hızlı ikon kontrolleri
        if self.sablon.karede_bul(kare, "buyutec.png", esik=0.72, coklu_olcek=True)[0] or self.sablon.karede_bul(kare, "us.png", esik=0.72, coklu_olcek=True)[0]:
            return self._kaydet(EkranDurumu.DUNYA_HARITASI, parmak_izi)

        if self.sablon.karede_bul(kare, "dunya_butonu.png", esik=0.72, coklu_olcek=True)[0]:
            return self._kaydet(EkranDurumu.ANA_US, parmak_izi)

        # 5) Sağ alt & Alt OCR yedek kontrolleri
        for mod in (0, 2):
            kutular_sag = self.ocr.kutulari_oku(kare, bolge="sag_alt", min_skor=0.25, kontrast=mod)
            if not kutular_sag:
                continue
            if self.ocr._kutularda_ara(kutular_sag, ["ÜS"])[0]:
                return self._kaydet(EkranDurumu.DUNYA_HARITASI, parmak_izi)
            if self.ocr._kutularda_ara(kutular_sag, ["DÜNYA"])[0]:
                return self._kaydet(EkranDurumu.ANA_US, parmak_izi)
            if self.ocr._kutularda_ara(kutular_sag, ["Envanter"])[0]:
                if self.ocr.metin_bul(kare, "KAHRAMANLAR", bolge="alt", kontrast_yedek=False)[0]:
                    return self._kaydet(EkranDurumu.ANA_US, parmak_izi)

        return self._kaydet(EkranDurumu.BILINMIYOR, parmak_izi)
