import os
import time
import cv2
from .ekran_algilayici import EkranDurumu


class ArayuzSifirlama:
    """
    Kaybolma veya takılma durumunda çarpı/geri okları ve Android KEYCODE_BACK ile
    Ana Üsse güvenli dönüş yapar; hata ekranlarını kota limitli (max 30) saklar.
    """

    def __init__(self, adb_istemci, insansi_girdi, sablon_eslestirici, ekran_algilayici, kok_dizin: str, log_fonk):
        self.adb = adb_istemci
        self.girdi = insansi_girdi
        self.sablon = sablon_eslestirici
        self.algilayici = ekran_algilayici
        self.log = log_fonk
        self.hata_dir = os.path.join(kok_dizin, "veri", "hata_ekranlari")
        os.makedirs(self.hata_dir, exist_ok=True)

    def _kota_temizle(self, max_dosya: int = 30):
        try:
            dosyalar = sorted(
                [os.path.join(self.hata_dir, f) for f in os.listdir(self.hata_dir) if f.endswith(".png")],
                key=os.path.getmtime,
            )
            while len(dosyalar) > max_dosya:
                os.remove(dosyalar.pop(0))
        except Exception:
            pass

    def hata_ekrani_kaydet(self, etiket: str = "takilma"):
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return None
        ts = time.strftime("%Y%m%d_%H%M%S")
        yol = os.path.join(self.hata_dir, f"{etiket}_{ts}.png")
        cv2.imwrite(yol, kare)
        self._kota_temizle(30)
        self.log(f"[HATA KAYDI] Ekran görüntüsü kaydedildi: {os.path.basename(yol)}")
        return yol

    @staticmethod
    def _ayni_nokta_mi(a, b, tolerans: int = 28) -> bool:
        return bool(a and b and abs(a[0] - b[0]) <= tolerans and abs(a[1] - b[1]) <= tolerans)

    def ana_ekrana_don(self, max_deneme: int = 6) -> bool:
        son_carpi = None
        ayni_carpi_sayaci = 0
        bina_kapat_denendi = False
        npc_deneme = 0
        npc_aktif_idi = False

        for _ in range(max_deneme):
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is None:
                return False

            durum = self.algilayici.tespit_et(kare)
            if durum in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI):
                return True

            if durum == EkranDurumu.YUKLENIYOR:
                self.log("[SIFIRLA] Yükleme ekranı bekleniyor...")
                self.girdi.bekle(2.2, 3.0)
                continue

            if durum == EkranDurumu.BINA_LISTESI:
                self.girdi.oran_dokun(0.095, 0.945, "[SIFIRLA] Bina Listesi kapatılıyor", koruma=False)
                self.girdi.bekle(0.9, 1.2)
                son_carpi = None
                ayni_carpi_sayaci = 0
                continue

            if durum == EkranDurumu.CIKIS_ONAYI:
                konum, _ = self.algilayici.ocr.metin_bul(kare, "İptal", bolge="alt")
                if not konum:
                    konum, _ = self.algilayici.ocr.metin_bul(kare, "Hayır", bolge="alt")
                if konum:
                    self.girdi.dokun(konum[0], konum[1], "[SIFIRLA] Çıkış iptal", koruma=False)
                    self.girdi.bekle(0.7, 1.0)
                    son_carpi = None
                    ayni_carpi_sayaci = 0
                    continue

            kapatildi = False
            for tpl, tpl_esik in (("carpi.png", 0.80), ("x.png", 0.80)):
                konum, _ = self.sablon.karede_bul(kare, tpl, esik=tpl_esik, coklu_olcek=True)
                if konum:
                    if self._ayni_nokta_mi(konum, son_carpi) and ayni_carpi_sayaci >= 2:
                        break
                    if self._ayni_nokta_mi(konum, son_carpi):
                        ayni_carpi_sayaci += 1
                    else:
                        son_carpi = konum
                        ayni_carpi_sayaci = 1
                    self.girdi.dokun(konum[0], konum[1], f"[SIFIRLA] {tpl}", koruma=False)
                    self.girdi.bekle(0.8, 1.1)
                    kapatildi = True
                    break

            if not kapatildi:
                h, w = kare.shape[:2]
                geri_konum, _ = self.sablon.karede_bul(kare, "geri_oku.png", esik=0.72, coklu_olcek=True)
                if not geri_konum:
                    geri_konum, _ = self.sablon.karede_bul(kare, "geri.png", esik=0.72, coklu_olcek=True)
                kose_gecerli = bool(
                    geri_konum
                    and geri_konum[0] <= int(w * 0.25)
                    and (geri_konum[1] <= int(h * 0.18) or geri_konum[1] >= int(h * 0.85))
                )
                if kose_gecerli and not self.algilayici.ocr.metin_bul(kare, ["KAHRAMANLAR", "DÜNYA", "ÜS"], bolge="alt")[0]:
                    if not (self._ayni_nokta_mi(geri_konum, son_carpi) and ayni_carpi_sayaci >= 2):
                        if self._ayni_nokta_mi(geri_konum, son_carpi):
                            ayni_carpi_sayaci += 1
                        else:
                            son_carpi = geri_konum
                            ayni_carpi_sayaci = 1
                        self.girdi.dokun(geri_konum[0], geri_konum[1], "[SIFIRLA] Geri Oku", koruma=False)
                        self.girdi.bekle(0.9, 1.2)
                        continue

                sohbet_acik = bool(
                    self.algilayici.ocr.metin_bul(kare, ["Sohbet", "Bir mesaj gönder", "Özel Sohbet", "Anılar"], bolge="ust", kontrast_yedek=False)[0]
                    or self.algilayici.ocr.metin_bul(kare, ["Bir mesaj gönder"], bolge="orta", kontrast_yedek=False)[0]
                )
                bina_secili = (not sohbet_acik) and bool(
                    self.algilayici.ocr.metin_bul(kare, ["Sv.", "Seviye"], bolge=None, kontrast_yedek=False)[0]
                )
                if not bina_kapat_denendi and bina_secili:
                    bina_kapat_denendi = True
                    son_carpi = None
                    ayni_carpi_sayaci = 0
                    self.girdi.oran_dokun(0.08, 0.16, "[SIFIRLA] Seçili bina kapatılıyor")
                    self.girdi.bekle(0.55, 0.75)
                    continue

                npc_gorundu = bool(
                    self.algilayici.ocr.metin_bul(
                        kare,
                        ["Monica", "Kum Solucanı", "ortaya çıkarsa", "Devam etmek için dokun"],
                        bolge="alt",
                        kontrast_yedek=True,
                    )[0]
                )
                if npc_gorundu and npc_deneme < 2:
                    npc_aktif_idi = True
                    npc_deneme += 1
                    son_carpi = None
                    ayni_carpi_sayaci = 0
                    self.girdi.oran_dokun(0.85, 0.92, "[SIFIRLA] NPC diyaloğu geçiliyor")
                    self.girdi.bekle(0.5, 0.7)
                    continue

                if npc_aktif_idi and npc_deneme >= 2 and not self.algilayici.ocr.metin_bul(kare, ["KAHRAMANLAR", "DÜNYA", "ÜS"], bolge="alt")[0]:
                    self.girdi.oran_dokun(0.050, 0.946, "[SIFIRLA] Zorunlu sol-alt geri ok", koruma=False)
                    self.girdi.bekle(0.9, 1.2)
                    npc_deneme = 0
                    npc_aktif_idi = False
                    continue

                if not bina_kapat_denendi:
                    bina_kapat_denendi = True
                    self.girdi.oran_dokun(0.0889, 0.9302, "[SIFIRLA] Sabit sol-alt geri oku deneniyor", koruma=False)
                    self.girdi.bekle(0.9, 1.2)
                    continue

                npc_deneme = 0
                npc_aktif_idi = False
                son_carpi = None
                ayni_carpi_sayaci = 0
                self.girdi.geri_tusu("Ana ekrana dönüş (KEYCODE_BACK)")
                self.girdi.bekle(0.9, 1.2)

        kare_son = self.adb.ekran_goruntusu_al(zorla=True)
        return self.algilayici.tespit_et(kare_son) in (EkranDurumu.ANA_US, EkranDurumu.DUNYA_HARITASI)

    def dunya_ekranina_don(self, max_deneme: int = 8) -> bool:
        """Ekran nerede olursa olsun tüm menüleri kapatıp Dünya Haritası ekranına geçer."""
        if not self.ana_ekrana_don(max_deneme=max_deneme):
            return False

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        durum = self.algilayici.tespit_et(kare)
        if durum == EkranDurumu.DUNYA_HARITASI:
            self.log("[NAV] Dünya ekranında hazır.")
            return True

        konum, _ = self.sablon.karede_bul(kare, "dunya_butonu.png", esik=0.72, coklu_olcek=True)
        if not konum:
            konum, _ = self.algilayici.ocr.metin_bul(kare, "DÜNYA", bolge="sag_alt", kontrast_yedek=True)
        if konum:
            self.girdi.dokun(konum[0], konum[1], "[NAV] Dünya ekranına geçiliyor")
        elif durum == EkranDurumu.ANA_US:
            self.girdi.oran_dokun(0.90, 0.94, "[NAV] Dünya ekranına geçiliyor")
        else:
            return False

        for i in range(6):
            self.girdi.bekle(0.9, 1.2)
            kare_yeni = self.adb.ekran_goruntusu_al(zorla=True)
            yeni_durum = self.algilayici.tespit_et(kare_yeni)
            if yeni_durum == EkranDurumu.DUNYA_HARITASI:
                self.log("[NAV] Dünya ekranına geçildi.")
                return True
            if i == 2 and yeni_durum == EkranDurumu.ANA_US:
                self.girdi.oran_dokun(0.90, 0.94, "[NAV] Dünya ekranına tekrar geçiliyor")
        return False

    def us_ekranina_don(self, max_deneme: int = 8) -> bool:
        """Ekran nerede olursa olsun tüm menüleri kapatıp Ana Üs ekranına geçer."""
        if not self.ana_ekrana_don(max_deneme=max_deneme):
            return False

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        durum = self.algilayici.tespit_et(kare)
        if durum == EkranDurumu.ANA_US:
            return True

        konum, _ = self.sablon.karede_bul(kare, "us.png", esik=0.70, coklu_olcek=True)
        if not konum:
            konum, _ = self.algilayici.ocr.metin_bul(kare, "ÜS", bolge="sag_alt", kontrast_yedek=True)
        if konum:
            self.girdi.dokun(konum[0], konum[1], "[NAV] Üs ekranına geçiliyor")
        elif durum == EkranDurumu.DUNYA_HARITASI:
            self.girdi.oran_dokun(0.90, 0.94, "[NAV] Üs ekranına geçiliyor")
        else:
            return False

        for i in range(6):
            self.girdi.bekle(0.9, 1.2)
            kare_yeni = self.adb.ekran_goruntusu_al(zorla=True)
            yeni_durum = self.algilayici.tespit_et(kare_yeni)
            if yeni_durum == EkranDurumu.ANA_US:
                self.log("[NAV] Üs ekranına geçildi.")
                return True
            if i == 2 and yeni_durum == EkranDurumu.DUNYA_HARITASI:
                self.girdi.oran_dokun(0.90, 0.94, "[NAV] Üs ekranına tekrar geçiliyor")
        return False
