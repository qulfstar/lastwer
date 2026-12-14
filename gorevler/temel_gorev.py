import json
import os
import time


class TemelGorev:
    """
    Tüm oyun görevlerinin miras aldığı ana şablon (Kilit, Tekrar, Akıllı Tıklama, Durum Kaydı).
    """

    ad = "Temel Görev"
    gereken_ekran = None

    def __init__(self, baglam: dict):
        self.baglam = baglam
        self.kok_dizin = baglam["kok_dizin"]
        self.ayarlar = baglam["ayarlar"]
        self.kilit = baglam["kilit"]
        self.adb = baglam["adb"]
        self.girdi = baglam["girdi"]
        self.sablon = baglam["sablon"]
        self.renk = baglam["renk"]
        self.ocr = baglam["ocr"]
        self.algilayici = baglam["algilayici"]
        self.sifirla = baglam["sifirla"]
        self.envanter = baglam.get("envanter")
        self.log = baglam["log"]
        self.saldiri_bildir = baglam.get("saldiri_bildir", lambda: None)
        self.enerji_paketi_bildir = baglam.get("enerji_paketi_bildir", lambda: True)
        self.bildirim_gonder = baglam.get("bildirim_gonder", lambda olay, msg: None)
        self._alt_kontrol = baglam.get("alt_gorev_aktif_kontrol", self.kilit.aktif_mi)

    def aktif_mi(self) -> bool:
        return self._alt_kontrol()

    def bekle(self, min_sn: float = 0.7, max_sn: float = 1.2) -> bool:
        return self.girdi.bekle(min_sn, max_sn)

    def karede_akilli_bul(
        self,
        kare,
        sablonlar=None,
        metin=None,
        bolge=None,
        esik: float = 0.78,
        coklu_olcek: bool = False,
        ocr_oncelik: bool = False,
        kontrast_yedek: bool = False,
        genis_olcek: bool = False,
    ):
        if ocr_oncelik and metin:
            konum, eslesen = self.ocr.metin_bul(kare, metin, bolge=bolge, kontrast_yedek=kontrast_yedek)
            if konum:
                return konum, f'[OCR:"{eslesen}"]'
        if sablonlar:
            for s in sablonlar:
                konum, skor = self.sablon.karede_bul(
                    kare,
                    s,
                    esik=esik,
                    bolge=bolge if isinstance(bolge, (list, tuple)) else None,
                    coklu_olcek=coklu_olcek,
                    genis_olcek=genis_olcek,
                )
                if konum:
                    return konum, f"[İKON:{s} %{int(skor * 100)}]"
        if (not ocr_oncelik) and metin:
            konum, eslesen = self.ocr.metin_bul(kare, metin, bolge=bolge, kontrast_yedek=kontrast_yedek)
            if konum:
                return konum, f'[OCR:"{eslesen}"]'
        return None, None

    def akilli_tikla(
        self,
        metin=None,
        sablonlar=None,
        bolge=None,
        esik: float = 0.78,
        oran=None,
        sure_sn: float = 0.0,
        coklu_olcek: bool = False,
        ocr_oncelik: bool = False,
        kontrast_yedek: bool = False,
        genis_olcek: bool = False,
    ) -> bool:
        bitis = time.time() + max(0.0, float(sure_sn))
        hedef_etiket = metin[0] if isinstance(metin, (list, tuple)) else (metin or "")
        min_deneme = 2 if float(sure_sn) >= 1.0 else 1
        deneme = 0
        son_kare = None
        while True:
            if not self.aktif_mi():
                return False
            deneme += 1
            kare = self.adb.ekran_goruntusu_al(max_yas=0.25)
            son_kare = kare
            yedek_kullan = bool(kontrast_yedek) and (deneme >= min_deneme or float(sure_sn) < 1.0)
            konum, etiket = self.karede_akilli_bul(
                kare,
                sablonlar=sablonlar,
                metin=metin,
                bolge=bolge,
                esik=esik,
                coklu_olcek=coklu_olcek,
                ocr_oncelik=ocr_oncelik,
                kontrast_yedek=yedek_kullan,
                genis_olcek=genis_olcek,
            )
            if konum:
                self.girdi.dokun(konum[0], konum[1], f"{etiket} {hedef_etiket}".strip())
                return True
            if deneme >= min_deneme and time.time() >= bitis:
                break
            time.sleep(0.45)

        if metin and kontrast_yedek and float(sure_sn) >= 1.0 and self.aktif_mi() and son_kare is not None:
            ornek = [k[2] for k in self.ocr.kutulari_oku(son_kare, bolge=bolge, kontrast=0)[:8]]
            if not ornek:
                ornek = [k[2] for k in self.ocr.kutulari_oku(son_kare, bolge=bolge, kontrast=2)[:8]]
            self.log(f"[OCR BULAMADI: {hedef_etiket}] Bölge({bolge or 'tam'}) yazıları: {ornek or 'yok'}")

        if oran is not None and self.aktif_mi():
            return self.girdi.oran_dokun(oran[0], oran[1], hedef_etiket or (sablonlar[0] if sablonlar else "Buton"))
        return False

    def ekran_bekle(self, sablonlar=None, metin=None, bolge=None, esik: float = 0.78, sure_sn: float = 6.0, kontrast_yedek: bool = False) -> bool:
        bitis = time.time() + sure_sn
        while time.time() < bitis:
            if not self.aktif_mi():
                return False
            kare = self.adb.ekran_goruntusu_al(max_yas=0.25)
            konum, _ = self.karede_akilli_bul(
                kare,
                sablonlar=sablonlar,
                metin=metin,
                bolge=bolge,
                esik=esik,
                kontrast_yedek=kontrast_yedek,
            )
            if konum:
                return True
            time.sleep(0.35)
        return False

    def gorev_durumu_oku(self) -> dict:
        yol = os.path.join(self.kok_dizin, "veri", "gorev_durumu.json")
        bugun = time.strftime("%Y-%m-%d")
        varsayilan = {
            "son_sifirlama_tarihi": bugun,
            "vip_alindi": False,
            "ittifak_hediye_alindi": False,
            "kalan_kamyon_hakki": 4,
            "kalan_yagma_hakki": 4,
            "stamina_haklari_alindi": [],
        }
        if os.path.exists(yol):
            try:
                with open(yol, "r", encoding="utf-8") as f:
                    veri = json.load(f)
                if veri.get("son_sifirlama_tarihi") != bugun:
                    self.gorev_durumu_yaz(varsayilan)
                    return varsayilan
                return veri
            except Exception:
                pass
        self.gorev_durumu_yaz(varsayilan)
        return varsayilan

    def gorev_durumu_yaz(self, veri: dict):
        yol = os.path.join(self.kok_dizin, "veri", "gorev_durumu.json")
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        gecici = f"{yol}.tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)

    def ekran_dogrula_ve_hazirla(self, beklenen_ekranlar=None) -> bool:
        """
        Her görev başında 'Doğru ekranda mıyım?' doğrulaması yapar.
        Yükleme ekranında bekler, bağlantı kopması/pop-up varsa toparlar,
        hedef ekranda değilse ilgili ekrana yönlendirip sonucu tekrar doğrular.
        """
        from cekirdek.navigasyon.ekran_algilayici import EkranDurumu

        hedefler = beklenen_ekranlar or self.gereken_ekran
        if not hedefler:
            return True
        if isinstance(hedefler, EkranDurumu):
            hedefler = (hedefler,)

        for _ in range(4):
            if not self.aktif_mi():
                return False
            kare = self.adb.ekran_goruntusu_al(max_yas=0.4)
            if kare is None:
                return False
            durum = self.algilayici.tespit_et(kare)
            if durum == EkranDurumu.YUKLENIYOR:
                self.log(f"[{self.ad}] Yükleme ekranı algılandı, bekleniyor...")
                self.bekle(2.5, 3.2)
                continue
            if durum == EkranDurumu.BAGLANTI_KOPTU:
                konum, _ = self.ocr.metin_bul(kare, ["Yeniden Bağlan", "Tekrar Dene", "Reconnect"], bolge="orta")
                if konum:
                    self.girdi.dokun(konum[0], konum[1], f"[{self.ad}] Bağlantı yenileniyor", koruma=False)
                    self.bekle(8.0, 9.5)
                    continue
            if durum in hedefler:
                return True

            self.log(f"[{self.ad}] Durum Makinesi: Mevcut ekran {durum.value}, hedefe geçiliyor...")
            ulasilabildi = False
            if EkranDurumu.ANA_US in hedefler and EkranDurumu.DUNYA_HARITASI not in hedefler:
                ulasilabildi = self.sifirla.us_ekranina_don(6)
            elif EkranDurumu.DUNYA_HARITASI in hedefler and EkranDurumu.ANA_US not in hedefler:
                ulasilabildi = self.sifirla.dunya_ekranina_don(6)
            else:
                ulasilabildi = self.sifirla.ana_ekrana_don(6)

            if ulasilabildi:
                return True

            kare_sonra = self.adb.ekran_goruntusu_al(zorla=True)
            if self.algilayici.tespit_et(kare_sonra) in hedefler:
                return True

        self.log(f"[{self.ad}] Durum Makinesi doğrulaması başarısız; yanlış ekranda tıklama yapılmayacak.")
        return False

    def guvenli_calistir(self, *args, **kwargs):
        try:
            if self.gereken_ekran and not self.ekran_dogrula_ve_hazirla(self.gereken_ekran):
                return False
            return self.calistir(*args, **kwargs)
        except Exception as exc:
            self.log(f"[{self.ad}] Hata: {exc}")
            if self.ayarlar.get("kurallar", {}).get("hata_ekrani_kaydet", True):
                self.sifirla.hata_ekrani_kaydet(self.ad.replace(" ", "_").lower())
            self.sifirla.ana_ekrana_don(2)
            return False

    def calistir(self, *args, **kwargs):
        raise NotImplementedError
