from gorevler.temel_gorev import TemelGorev


class KalkanKoruma(TemelGorev):
    ad = "Acil Kalkan Koruma"

    def calistir(self):
        kurallar = self.ayarlar.get("kurallar", {})
        if not kurallar.get("acil_kalkan_korumasi", True):
            return False

        kare = self.adb.ekran_goruntusu_al(max_yas=0.5)
        if kare is None:
            return False

        h, w = kare.shape[:2]
        # Ekranın üst kenarında kırmızı saldırı uyarısı piksel + metin kontrolü
        ust_serit = (0, 0, w, int(h * 0.12))
        uyari_var = self.renk.kirmizi_nokta_var_mi(kare, bolge=ust_serit, min_piksel=380)
        if not uyari_var:
            return False

        saldiri_metni = self.ocr.metin_bul(kare, "Saldırı", bolge="ust")[0] or self.ocr.metin_bul(kare, "Attack", bolge="ust")[0]
        if not saldiri_metni:
            return False

        self.log("[ACİL UYARI] Ekranda saldırı alarmı algılandı!")
        self.bildirim_gonder("saldiri_uyarisi", "Ekranda saldırı alarmı algılandı!")
        if not kurallar.get("acil_kalkan_otomatik_ac", False):
            self.log("[KALKAN] Otomatik kalkan kapalı; yanlış kalkan harcamamak için yalnızca uyarı verildi.")
            return False

        # Kör oran tıklaması yok: yalnızca kalkan şablonu/metni kesin bulunursa aç
        if self.akilli_tikla(metin="Kalkan", sablonlar=["kalkan.png"], bolge="ust", esik=0.82, sure_sn=2.0):
            self.bekle(10.0, 10.5)
            if self.akilli_tikla(metin="Kullan", sablonlar=["confirm_btn.png", "ok.png"], bolge="alt", esik=0.82, sure_sn=2.0):
                self.bekle(10.0, 10.5)
                self.log("[KALKAN] Acil kalkan aktive edildi.")
                return True
        return False
