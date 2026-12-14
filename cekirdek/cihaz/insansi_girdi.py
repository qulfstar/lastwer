import random
import time


class InsansiGirdi:
    """
    Rastgele piksel sapması, kesilebilir insan benzeri bekleme süreleri ve
    tıklama öncesi durum makinesi (Yükleniyor / Bağlantı / Çıkış Onayı) koruması.
    """

    def __init__(self, adb_istemci, log_fonk=None, aktif_kontrol=None, sapma_px: int = 4, algilayici=None):
        self.adb = adb_istemci
        self.log = log_fonk or (lambda m: None)
        self.aktif_kontrol = aktif_kontrol or (lambda: True)
        self.sapma_px = sapma_px
        self.algilayici = algilayici
        self._koruma_icinde = False

    def _tiklama_oncesi_koruma(self, beklenen_ekranlar=None) -> bool:
        if self.algilayici is None or self._koruma_icinde:
            return True

        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        self._koruma_icinde = True
        try:
            for _ in range(4):
                if not self.aktif_kontrol():
                    return False
                kare = self.adb.ekran_goruntusu_al(max_yas=0.45)
                if kare is None:
                    return True

                if beklenen_ekranlar:
                    durum = self.algilayici.tespit_et(kare)
                else:
                    durum = self.algilayici.engel_durumu_kontrol(kare)

                if durum == EkranDurumu.YUKLENIYOR:
                    self.log("[DURUM KORUMA] Oyun yükleniyor, tıklama öncesi bekleniyor...")
                    if not self.bekle(2.2, 2.8):
                        return False
                    continue

                if durum == EkranDurumu.BAGLANTI_KOPTU:
                    konum, _ = self.algilayici.ocr.metin_bul(
                        kare, ["Yeniden Bağlan", "Tekrar Dene", "Reconnect"], bolge="orta"
                    )
                    if konum:
                        self.log("[DURUM KORUMA] Bağlantı kopması yakalandı, yeniden bağlanılıyor...")
                        self.adb.dokun(int(konum[0]), int(konum[1]))
                        self.bekle(4.0, 5.0)
                        continue

                if durum == EkranDurumu.CIKIS_ONAYI:
                    konum, _ = self.algilayici.ocr.metin_bul(kare, ["İptal", "Hayır"], bolge="alt")
                    if konum:
                        self.log("[DURUM KORUMA] Çıkış onayı penceresi iptal ediliyor...")
                        self.adb.dokun(int(konum[0]), int(konum[1]))
                        self.bekle(0.8, 1.1)
                        continue

                if beklenen_ekranlar and durum not in beklenen_ekranlar:
                    beklenen_str = ", ".join(e.value for e in beklenen_ekranlar)
                    self.log(f"[DURUM KORUMA] Yanlış ekran ({durum.value} != {beklenen_str}), tıklama iptal edildi.")
                    return False
                return True
            return False if beklenen_ekranlar else True
        finally:
            self._koruma_icinde = False

    def bekle(self, min_sn: float = 0.7, max_sn: float = 1.2) -> bool:
        hedef = time.time() + random.uniform(min_sn, max_sn)
        while time.time() < hedef:
            if not self.aktif_kontrol():
                return False
            time.sleep(min(0.15, max(0.03, hedef - time.time())))
        return True

    def bekle_sabit(self, saniye: float) -> bool:
        hedef = time.time() + max(0.0, float(saniye))
        while time.time() < hedef:
            if not self.aktif_kontrol():
                return False
            time.sleep(min(0.25, max(0.04, hedef - time.time())))
        return True

    def dokun(self, x: int, y: int, aciklama: str = "", sapma: bool = True, beklenen_ekranlar=None, koruma: bool = True) -> bool:
        if koruma and not self._tiklama_oncesi_koruma(beklenen_ekranlar=beklenen_ekranlar):
            return False
        dx = random.randint(-self.sapma_px, self.sapma_px) if sapma else 0
        dy = random.randint(-self.sapma_px, self.sapma_px) if sapma else 0
        tx, ty = max(0, int(x) + dx), max(0, int(y) + dy)
        self.adb.dokun(tx, ty)
        if aciklama:
            self.log(f"{aciklama} -> ({tx}, {ty})")
        return True

    def oran_dokun(self, rx: float, ry: float, aciklama: str = "Oran", beklenen_ekranlar=None, koruma: bool = True) -> bool:
        if not self.aktif_kontrol():
            return False
        if koruma and not self._tiklama_oncesi_koruma(beklenen_ekranlar=beklenen_ekranlar):
            return False
        kare = self.adb.ekran_goruntusu_al(max_yas=0.45)
        if kare is None:
            w, h = self.adb.cihaz_boyutu()
        else:
            h, w = kare.shape[:2]
        return self.dokun(int(w * rx), int(h * ry), f"[ORAN] {aciklama}", koruma=False)

    def kaydir(self, x1: int, y1: int, x2: int, y2: int, sure_ms: int = 700, aciklama: str = ""):
        self.adb.kaydir(x1, y1, x2, y2, sure_ms)
        if aciklama:
            self.log(f"{aciklama} -> ({x1},{y1}) -> ({x2},{y2})")

    def surukle(self, x1: int, y1: int, x2: int, y2: int, sure_ms: int = 1150, aciklama: str = ""):
        self.adb.surukle(x1, y1, x2, y2, sure_ms)
        if aciklama:
            self.log(f"{aciklama} -> ({x1},{y1}) -> ({x2},{y2})")

    def oran_kaydir(self, rx1: float, ry1: float, rx2: float, ry2: float, sure_ms: int = 700, aciklama: str = "Kaydır"):
        w, h = self.adb.cihaz_boyutu()
        self.kaydir(int(w * rx1), int(h * ry1), int(w * rx2), int(h * ry2), sure_ms, f"[ORAN] {aciklama}")

    def geri_tusu(self, aciklama: str = "Sistem Geri Tuşu"):
        self.adb.geri_tusu()
        if aciklama:
            self.log(f"[NAV] {aciklama}")

    def salla(self, aciklama: str = "[SENSÖR] Cihaz sallanıyor") -> bool:
        if self.adb.salla():
            if aciklama:
                self.log(aciklama)
            return True
        return False
