from gorevler.temel_gorev import TemelGorev


class OtomatikRalli(TemelGorev):
    ad = "Kıyamet Eliti & Ralli"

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
    def _renkli_buton_bul(kare, x1_r: float, y1_r: float, x2_r: float, y2_r: float, renk: str = "mavi"):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * x1_r), int(h * y1_r), int(w * x2_r), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        if renk == "turuncu":
            mask = cv2.inRange(hsv, np.array([6, 145, 195]), np.array([22, 255, 255]))
        elif renk == "yesil":
            mask = cv2.inRange(hsv, np.array([38, 95, 95]), np.array([86, 255, 255]))
        else:
            mask = cv2.inRange(hsv, np.array([92, 130, 140]), np.array([115, 255, 255]))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < int(w * h * 0.0020):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if bw < int(w * 0.065) or bh < int(h * 0.025):
                continue
            if alan_px > en_buyuk:
                en_buyuk = alan_px
                en_iyi = (int(x1 + bx + bw // 2), int(y1 + by + bh // 2))
        return en_iyi

    def _roi_bas(self, kare, hedefler: list, x1_r: float, y1_r: float, x2_r: float, y2_r: float, etiket: str) -> bool:
        if kare is None:
            return False
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * x1_r), int(h * y1_r), int(w * x2_r), int(h * y2_r)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return False
        for mod in (0, 2, 1):
            kutular = self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.20, kontrast=mod)
            konum, eslesen = self.ocr._kutularda_ara(kutular, hedefler)
            if konum:
                self.girdi.dokun(x1 + konum[0], y1 + konum[1], f'[RALLİ] "{eslesen}" -> {etiket}')
                return True
        return False

    def kiyamet_eliti_calistir(self, tur_sayisi: int = 2):
        self.log(f"=== Kıyamet Eliti Rallisi ({tur_sayisi} tur) ===")
        self._kayit_sayisi = 0
        if self.envanter is not None:
            self.envanter.dusuk_enerji_kontrol()

        if not self.sifirla.dunya_ekranina_don(6):
            self.log("[RALLİ] Dünya haritasına geçilemedi.")
            return False
        self.bekle(10.0, 10.5)

        for tur in range(tur_sayisi):
            if not self.aktif_mi():
                break
            self.log(f"[RALLİ] Tur: {tur + 1}/{tur_sayisi}")
            if not self.akilli_tikla(sablonlar=["buyutec.png"], esik=0.70, sure_sn=3.0, coklu_olcek=True):
                self.girdi.oran_dokun(0.068, 0.805, "[RALLİ] Arama (Büyüteç) butonu")
            self.bekle(10.0, 10.5)

            kare_arama = self.adb.ekran_goruntusu_al(zorla=True)
            sekme_bulundu = self._roi_bas(kare_arama, ["Kıyamet Eliti", "Kıyamet"], 0.45, 0.55, 0.98, 0.90, "Kıyamet Eliti")
            if not sekme_bulundu and kare_arama is not None:
                h_a, w_a = kare_arama.shape[:2]
                konum_z, _ = self.ocr.metin_bul(kare_arama, ["Zombiler", "Toplama"], bolge="alt", kontrast_yedek=True)
                if konum_z:
                    self.girdi.dokun(int(w_a * 0.83), konum_z[1], "[RALLİ] Kıyamet Eliti sekmesi")
                    sekme_bulundu = True

            if not sekme_bulundu:
                self.log("[RALLİ] Arama panelinde 'Kıyamet Eliti' sekmesi bulunamadı.")
                self._hata_kaydet("ralli_sekme_yok")
                self.sifirla.ana_ekrana_don(3)
                continue

            self.bekle(10.0, 10.5)
            kare_ara = self.adb.ekran_goruntusu_al(zorla=True)
            ara_ok = self._roi_bas(kare_ara, ["Ara"], 0.25, 0.72, 0.75, 0.96, "Ara")
            if not ara_ok:
                mavi_ara = self._renkli_buton_bul(kare_ara, 0.25, 0.72, 0.75, 0.96, renk="mavi")
                if mavi_ara:
                    self.girdi.dokun(mavi_ara[0], mavi_ara[1], "[RALLİ] Mavi Ara butonu")
                    ara_ok = True
            if not ara_ok:
                self._hata_kaydet("ralli_ara_yok")
                self.sifirla.ana_ekrana_don(3)
                continue
            self.bekle(10.0, 10.5)

            kare_hedef = self.adb.ekran_goruntusu_al(zorla=True)
            bayrak_tiklandi = self._roi_bas(kare_hedef, ["Ralli"], 0.15, 0.28, 0.85, 0.78, "Ralli")
            if not bayrak_tiklandi:
                bayrak_k = self._renkli_buton_bul(kare_hedef, 0.18, 0.30, 0.82, 0.76, renk="turuncu")
                if bayrak_k:
                    self.girdi.dokun(bayrak_k[0], bayrak_k[1], "[RALLİ] Turuncu Ralli ikonu")
                    bayrak_tiklandi = True

            if not bayrak_tiklandi:
                for hx, hy in ((0.50, 0.48), (0.50, 0.50)):
                    self.girdi.oran_dokun(hx, hy, "[RALLİ] Merkez hedefe dokunuluyor")
                    self.bekle(10.0, 10.5)
                    kare_merkez = self.adb.ekran_goruntusu_al(zorla=True)
                    if self._roi_bas(kare_merkez, ["Ralli"], 0.15, 0.28, 0.85, 0.78, "Ralli"):
                        bayrak_tiklandi = True
                        break
                    bayrak_k = self._renkli_buton_bul(kare_merkez, 0.18, 0.30, 0.82, 0.76, renk="turuncu")
                    if bayrak_k:
                        self.girdi.dokun(bayrak_k[0], bayrak_k[1], "[RALLİ] Turuncu Ralli ikonu")
                        bayrak_tiklandi = True
                        break

            ralli_baslatildi = False
            if bayrak_tiklandi:
                self.bekle(10.0, 10.5)
                kare = self.adb.ekran_goruntusu_al(zorla=True)
                zor_mu = self.ocr.metin_bul(kare, ["Yenilgi", "Çok Zor", "Tehlikeli"], bolge=None)[0]
                if zor_mu:
                    self.log("[RALLİ] Hedef riskli göründü, atlanıyor.")
                else:
                    baslat_ok = self._roi_bas(kare, ["Ralli Başlat", "Ralli", "Yürüyüş"], 0.20, 0.65, 0.85, 0.94, "Ralli Başlat")
                    if not baslat_ok:
                        mavi_b = self._renkli_buton_bul(kare, 0.20, 0.65, 0.85, 0.94, renk="mavi") or self._renkli_buton_bul(
                            kare, 0.20, 0.65, 0.85, 0.94, renk="turuncu"
                        )
                        if mavi_b:
                            self.girdi.dokun(mavi_b[0], mavi_b[1], "[RALLİ] Ralli Başlat butonu")
                            baslat_ok = True

                    if baslat_ok:
                        self.bekle(10.0, 10.5)
                        kare2 = self.adb.ekran_goruntusu_al(zorla=True)
                        if self.ocr.metin_bul(kare2, ["Enerjiyi geri kazan", "Dayanıklılık", "Enerji Yetersiz"], bolge="ust", kontrast_yedek=True)[0]:
                            yenilendi = self.envanter.enerji_popup_coz(kare2) if self.envanter is not None else False
                            if not yenilendi:
                                self.akilli_tikla(sablonlar=["carpi.png", "x.png"], esik=0.72, sure_sn=1.2, coklu_olcek=True)
                                self.bekle(10.0, 10.5)
                                continue
                            self.bekle(10.0, 10.5)
                            kare3 = self.adb.ekran_goruntusu_al(zorla=True)
                            if not self._roi_bas(kare3, ["Ralli Başlat", "Ralli", "Yürüyüş"], 0.20, 0.65, 0.85, 0.94, "Ralli Başlat tekrar"):
                                continue
                            self.bekle(10.0, 10.5)
                        self.saldiri_bildir()
                        ralli_baslatildi = True
            else:
                self.log("[RALLİ] Ralli ikonu bulunamadı.")
                self._hata_kaydet("ralli_bayrak_yok")

            if ralli_baslatildi and tur < tur_sayisi - 1:
                self.log("[RALLİ] Ralli dönüşü bekleniyor (65 sn)...")
                self.girdi.bekle_sabit(65.0)
        return True

    def ralli_katil_calistir(self):
        self.log("=== Otomatik Ralli Katılımı ===")
        self._kayit_sayisi = 0
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        bildirim_ok = self._roi_bas(kare, ["Ralli", "Katıl"], 0.05, 0.15, 0.95, 0.90, "Ralli Bildirimi")
        if not bildirim_ok and not self.akilli_tikla(sablonlar=["ralli_bildirim.png", "ralli_bayrak.png"], esik=0.70, sure_sn=2.0, coklu_olcek=True):
            self.log("[RALLİ] Aktif ralli bildirimi bulunamadı.")
            return False

        self.bekle(10.0, 10.5)
        kare_k = self.adb.ekran_goruntusu_al(zorla=True)
        katil_ok = self._roi_bas(kare_k, ["Ralliye Katıl", "Katıl"], 0.15, 0.55, 0.88, 0.95, "Ralliye Katıl")
        if not katil_ok:
            renk_k = self._renkli_buton_bul(kare_k, 0.20, 0.60, 0.85, 0.94, renk="yesil") or self._renkli_buton_bul(
                kare_k, 0.20, 0.60, 0.85, 0.94, renk="mavi"
            )
            if renk_k:
                self.girdi.dokun(renk_k[0], renk_k[1], "[RALLİ] Katıl butonu")
                katil_ok = True
        if not katil_ok:
            self.sifirla.ana_ekrana_don(3)
            return False

        self.bekle(10.0, 10.5)
        kare_y = self.adb.ekran_goruntusu_al(zorla=True)
        yuru_ok = self._roi_bas(kare_y, ["Yürüyüş", "Gönder", "Saldır"], 0.18, 0.66, 0.88, 0.94, "Yürüyüş")
        if not yuru_ok:
            mavi_y = self._renkli_buton_bul(kare_y, 0.20, 0.68, 0.85, 0.92, renk="mavi") or self._renkli_buton_bul(
                kare_y, 0.20, 0.68, 0.85, 0.92, renk="turuncu"
            )
            if mavi_y:
                self.girdi.dokun(mavi_y[0], mavi_y[1], "[RALLİ] Yürüyüş butonu")
                yuru_ok = True
        if yuru_ok:
            self.saldiri_bildir()
            self.bekle(10.0, 10.5)
            return True

        self.sifirla.ana_ekrana_don(3)
        return False

    def calistir(self, tur_sayisi: int = 2, sadece_katil: bool = False):
        if sadece_katil:
            return self.ralli_katil_calistir()
        return self.kiyamet_eliti_calistir(tur_sayisi=tur_sayisi)
