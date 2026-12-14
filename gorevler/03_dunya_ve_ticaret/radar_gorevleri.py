from gorevler.temel_gorev import TemelGorev


class RadarGorevleri(TemelGorev):
    ad = "Radar Görevleri"

    @staticmethod
    def _mavi_alt_buton_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.28), int(h * 0.84), int(w * 0.72), int(h * 0.96)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mavi = cv2.inRange(hsv, np.array([90, 130, 140]), np.array([116, 255, 255]))
        if cv2.countNonZero(mavi) / max(1, roi.shape[0] * roi.shape[1]) < 0.22:
            return None
        ys, xs = np.where(mavi > 0)
        return int(x1 + xs.mean()), int(y1 + ys.mean())

    @staticmethod
    def _ipucu_yesil_onayla_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.50), int(h * 0.62), int(w * 0.86), int(h * 0.76)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yesil = cv2.inRange(hsv, np.array([42, 110, 100]), np.array([86, 255, 255]))
        if cv2.countNonZero(yesil) / max(1, roi.shape[0] * roi.shape[1]) < 0.20:
            return None
        ys, xs = np.where(yesil > 0)
        return int(x1 + xs.mean()), int(y1 + ys.mean())

    def _ipucu_onayla_tikla(self):
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h, w = kare.shape[:2]
        ipucu_acik = self.ocr.metin_bul(
            kare,
            ["İpucu", "Devam edelim mi", "hatırlatma", "İttifak Düello", "radar görevi ödüllerini"],
            bolge="orta",
            kontrast_yedek=False,
        )[0]
        if not ipucu_acik:
            return False

        # Sağ yarıdaki yeşil "Onayla" butonu (asla soldaki sarı "İptal Et"e basma)
        sag_alan = (int(w * 0.48), int(h * 0.60), int(w * 0.88), int(h * 0.78))
        konum_tpl, _ = self.sablon.karede_bul(kare, "onayla.png", esik=0.72, bolge=sag_alan, coklu_olcek=True)
        if konum_tpl:
            self.girdi.dokun(konum_tpl[0], konum_tpl[1], "[RADAR] İpucu -> Onayla (şablon)")
            return True

        roi = kare[int(h * 0.60):int(h * 0.78), int(w * 0.48):int(w * 0.88)]
        for mod in (0, 2, 1):
            kutular = self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.22, kontrast=mod)
            konum, eslesen = self.ocr._kutularda_ara(kutular, ["Onayla", "Tamam", "Evet"])
            if konum:
                self.girdi.dokun(int(w * 0.48) + konum[0], int(h * 0.60) + konum[1], f'[RADAR] İpucu -> "{eslesen}"')
                return True

        yesil = self._ipucu_yesil_onayla_bul(kare)
        if yesil:
            self.girdi.dokun(yesil[0], yesil[1], "[RADAR] İpucu -> Onayla (yeşil)")
            return True
        return False

    def _tumunu_al_tikla(self, sure_sn: float = 1.5) -> bool:
        if self.akilli_tikla(
            metin=["Tümünü Al", "Hepsini Topla", "Tümünü Topla", "Hepsini Al", "Ödülü Al", "Ödülleri Al"],
            sablonlar=["tumunu_al.png", "tmn_al.png"],
            bolge="alt",
            esik=0.70,
            sure_sn=sure_sn,
            coklu_olcek=True,
            ocr_oncelik=True,
            kontrast_yedek=True,
        ):
            self.bekle(10.0, 10.5)
            if self._ipucu_onayla_tikla():
                self.bekle(10.0, 10.5)
            kare_odul = self.adb.ekran_goruntusu_al(zorla=True)
            if kare_odul is not None and self.ocr.metin_bul(kare_odul, ["TEBRİKLER", "Tebrikler", "Kazanıldı"], bolge="orta", kontrast_yedek=False)[0]:
                self.girdi.oran_dokun(0.50, 0.86, "[RADAR] Ödül penceresi kapatılıyor")
                self.bekle(10.0, 10.5)
            if self.akilli_tikla(metin=["Devam Et", "Tamam", "Kapat"], bolge="alt", sure_sn=0.0, ocr_oncelik=True):
                self.bekle(10.0, 10.5)
            return True
        return False

    def _hizli_yurutme_tikla(self, sure_sn: float = 2.0) -> bool:
        if self.akilli_tikla(
            metin=["Hızlı Yürütme", "Hizl Yürütme", "Hızlı Yürüt", "Hizl Yurutme", "Yürütme", "Hizl"],
            sablonlar=["hizli_yurutme.png"],
            bolge="alt",
            esik=0.72,
            sure_sn=sure_sn,
            coklu_olcek=True,
            ocr_oncelik=True,
            kontrast_yedek=True,
        ):
            return True
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is not None and self.ocr.metin_bul(
            kare, ["Enerji gerektirir", "tamamlayabilirsiniz", "Hizl"], bolge="alt", kontrast_yedek=True
        )[0]:
            mavi = self._mavi_alt_buton_bul(kare)
            if mavi:
                self.girdi.dokun(mavi[0], mavi[1], "[RADAR] Hızlı Yürütme")
                return True
        return False

    def _hizli_yurutme_uygula(self, sure_sn: float = 1.2) -> bool:
        if not self._hizli_yurutme_tikla(sure_sn=sure_sn):
            return False

        self.bekle(10.0, 10.5)
        kare_e = self.adb.ekran_goruntusu_al(zorla=True)
        if kare_e is not None and self.ocr.metin_bul(
            kare_e, ["Enerjiyi geri kazan", "Dayanıklılık", "Enerji Yetersiz"], bolge="ust", kontrast_yedek=True
        )[0]:
            if self.envanter is not None and self.envanter.enerji_popup_coz(kare_e):
                self.bekle(10.0, 10.5)
                if not self._hizli_yurutme_tikla(sure_sn=1.2):
                    if self.akilli_tikla(sablonlar=["radar.png"], metin="Radar", esik=0.76, sure_sn=1.8, coklu_olcek=True):
                        self.bekle(10.0, 10.5)
                        self._hizli_yurutme_tikla(sure_sn=1.5)
                self.bekle(10.0, 10.5)
            else:
                self.akilli_tikla(sablonlar=["carpi.png", "x.png"], esik=0.72, sure_sn=1.0, coklu_olcek=True)
                self.bekle(10.0, 10.5)
                return False

        self.akilli_tikla(
            metin=["Yürüyüş", "Onayla", "Başlat", "Gönder"],
            sablonlar=["Yuruyus_btn.png", "ok.png", "confirm_btn.png"],
            bolge="alt",
            esik=0.72,
            sure_sn=0.0,
            coklu_olcek=True,
            ocr_oncelik=True,
            kontrast_yedek=False,
        )
        return True

    def calistir(self):
        self.log("=== Radar Görevleri Kontrolü ===")
        self.sifirla.dunya_ekranina_don(6)

        if self.envanter is not None:
            self.envanter.dusuk_enerji_kontrol()

        if not self.akilli_tikla(sablonlar=["radar.png"], metin="Radar", bolge="sol", esik=0.58, sure_sn=2.5, coklu_olcek=True, kontrast_yedek=True, genis_olcek=True):
            self.girdi.oran_dokun(0.068, 0.711, "[RADAR] Radar ikonu (koordinat yedeği)")
            self.bekle(10.0, 10.5)
            if not self.ekran_bekle(
                metin=["Tümünü Al", "Hızlı Yürütme", "Hizl Yürütme", "Enerji gerektirir", "tamamlayabilirsiniz", "Radar"],
                sure_sn=2.5,
                kontrast_yedek=True,
            ):
                self.log("Radar ikonu bulunamadı.")
                return False

        self.bekle(10.0, 10.5)
        self.ekran_bekle(
            metin=["Tümünü Al", "Hızlı Yürütme", "Hizl Yürütme", "Enerji gerektirir", "tamamlayabilirsiniz"],
            bolge="alt",
            sure_sn=5.5,
            kontrast_yedek=True,
        )

        # 1) Varsa Tümünü Al -> 10 saniye bekle
        if self._tumunu_al_tikla(sure_sn=0.0):
            self.log("[RADAR] Tümünü Al sonrası 10 saniye bekleniyor...")
            if not self.girdi.bekle_sabit(10.0):
                return False

        # 2) Ekranda Hızlı Yürütme varsa tıkla -> 10 sn bekle -> tekrar Tümünü Al
        if self._hizli_yurutme_uygula(sure_sn=1.2):
            self.log("[RADAR] Hızlı Yürütme sonrası 10 saniye bekleniyor...")
            if not self.girdi.bekle_sabit(10.0):
                return False
            self._tumunu_al_tikla(sure_sn=1.2)

        # 3) Tekrar Hızlı Yürütme kontrolü yap -> varsa tıkla -> 10 sn bekle -> tekrar Hepsini Topla
        if self._hizli_yurutme_uygula(sure_sn=1.2):
            self.log("[RADAR] 2. Hızlı Yürütme sonrası 10 saniye bekleniyor...")
            if not self.girdi.bekle_sabit(10.0):
                return False
            self._tumunu_al_tikla(sure_sn=1.2)

        self.sifirla.ana_ekrana_don(3)
        return True
