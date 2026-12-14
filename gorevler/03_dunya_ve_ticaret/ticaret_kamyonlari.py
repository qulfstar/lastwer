from gorevler.temel_gorev import TemelGorev


class TicaretKamyonlari(TemelGorev):
    ad = "Ticaret Kamyonları"

    def _kalite_kontrol_et(self, kare, hedef_kaliteler: list) -> bool:
        if kare is None:
            return False
        h, w = kare.shape[:2]
        roi = kare[int(h * 0.32):int(h * 0.60), 0:int(w * 0.38)]
        if roi.size == 0:
            return False
        hedefler = {self.ocr.turkce_temizle(k) for k in hedef_kaliteler}
        for mod in (0, 2, 1):
            for _cx, _cy, metin, _ in self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.22, kontrast=mod):
                temiz = self.ocr.turkce_temizle(metin).strip(":.!?,")
                if temiz in hedefler:
                    return True
        return False

    def _ucretsiz_zar_bul(self, kare):
        if kare is None:
            return None
        h, w = kare.shape[:2]
        ox, oy = int(w * 0.62), int(h * 0.26)
        roi = kare[oy:int(h * 0.54), ox:w]
        if roi.size == 0:
            return None
        for mod in (0, 2, 1):
            for cx, cy, metin, _ in self.ocr.kutulari_oku(roi, bolge=None, min_skor=0.24, kontrast=mod):
                temiz = self.ocr.turkce_temizle(metin)
                if "ucretsiz" in temiz or "ücretsiz" in temiz or "yenile" in temiz:
                    return ox + cx, min(int(h * 0.50), oy + cy + int(h * 0.055))
        return None

    def _kamyonunuz_sekmesine_gec(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return False
        h, w = kare.shape[:2]
        sag_roi = kare[int(h * 0.84):h, int(w * 0.48):w]
        if sag_roi.size > 0:
            for mod in (0, 2, 1):
                kutular = self.ocr.kutulari_oku(sag_roi, bolge=None, min_skor=0.22, kontrast=mod)
                konum, eslesen = self.ocr._kutularda_ara(kutular, ["Kamyonunuz", "Kamyonlarım", "Kamyonum", "Kendi Kamyon"])
                if konum:
                    self.girdi.dokun(int(w * 0.48) + konum[0], int(h * 0.84) + konum[1], f'[KAMYON] "{eslesen}" sekmesi')
                    self.bekle(10.0, 10.5)
                    return True
        if self.ocr.metin_bul(kare, ["Başkalarının", "Savaş Alanınızdan", "Günün ticaret sayısı"], bolge="alt", kontrast_yedek=True)[0]:
            self.girdi.oran_dokun(0.79, 0.955, "[KAMYON] Kamyonunuz sekmesi")
            self.bekle(10.0, 10.5)
            return True
        return False

    @staticmethod
    def _yesil_arti_yuvalari_bul(kare) -> list:
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.22), int(h * 0.34), int(w * 0.82), int(h * 0.56)
        alan = kare[y1:y2, x1:x2]
        if alan.size == 0:
            return []
        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        yesil = cv2.inRange(hsv, np.array([38, 110, 120]), np.array([85, 255, 255]))
        konturlar, _ = cv2.findContours(yesil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        adaylar = []
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < max(35, int(w * h * 0.00010)):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.025 * w <= bw <= 0.11 * w and 0.015 * h <= bh <= 0.07 * h):
                continue
            en_boy = bw / max(1.0, float(bh))
            if not (0.65 <= en_boy <= 1.55):
                continue
            adaylar.append((int(x1 + bx + bw // 2), int(y1 + by + bh // 2), alan_px))

        adaylar.sort(key=lambda t: t[2], reverse=True)
        secilenler = []
        min_mesafe = int(w * 0.08)
        for cx, cy, _ in adaylar:
            if not any(abs(cx - sx) < min_mesafe and abs(cy - sy) < min_mesafe for sx, sy in secilenler):
                secilenler.append((cx, cy))
        return secilenler

    @staticmethod
    def _mavi_gidelim_buton_bul(kare):
        import cv2
        import numpy as np

        if kare is None:
            return None
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.22), int(h * 0.72), int(w * 0.78), int(h * 0.94)
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mavi = cv2.inRange(hsv, np.array([90, 125, 130]), np.array([118, 255, 255]))
        mavi = cv2.morphologyEx(mavi, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        konturlar, _ = cv2.findContours(mavi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        en_iyi = None
        en_buyuk = 0.0
        for k in konturlar:
            alan_px = cv2.contourArea(k)
            if alan_px < int(w * h * 0.005):
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if bw < int(w * 0.18) or bh < int(h * 0.030):
                continue
            if alan_px > en_buyuk:
                en_buyuk = alan_px
                en_iyi = (int(x1 + bx + bw // 2), int(y1 + by + bh // 2))
        return en_iyi

    def _kamyon_kurulum_acik_mi(self, kare) -> bool:
        if kare is None:
            return False
        if self.ocr.metin_bul(kare, ["Kamyon Detayları", "Savaş Geçmişi", "Ticaret Ödülü"], bolge="ust", kontrast_yedek=False)[0]:
            return False
        return bool(
            self.ocr.metin_bul(
                kare,
                ["Hadi gidelim", "Gönder", "Yola Çık", "Sevkiyat", "Ticaret Muhafızları", "Muhafızlar"],
                bolge="alt",
                kontrast_yedek=True,
            )[0]
            or self.ocr.metin_bul(
                kare,
                ["Ticaret-Kamyon", "Ticaret Kamyonu", "Ücretsiz", "Yenile"],
                bolge="ust",
                kontrast_yedek=False,
            )[0]
        )

    def _yanlis_kamyon_popup_kapat(self, kare):
        if kare is None:
            return
        if self.ocr.metin_bul(kare, ["Kamyonunuz", "Başkalarının", "Kamyonlarım"], bolge="alt", kontrast_yedek=False)[0]:
            return
        h, w = kare.shape[:2]
        sag_ust = (int(w * 0.72), 0, w, int(h * 0.38))
        carpi, _ = self.sablon.karede_bul(kare, "carpi.png", esik=0.72, bolge=sag_ust, coklu_olcek=True)
        if not carpi:
            carpi, _ = self.sablon.karede_bul(kare, "x.png", esik=0.72, bolge=sag_ust, coklu_olcek=True)
        if carpi:
            self.girdi.dokun(carpi[0], carpi[1], "[KAMYON] Detay penceresi kapat")
            self.bekle(10.0, 10.5)
            return
        self.girdi.geri_tusu("[KAMYON] Kamyon yoluna geri dön")
        self.bekle(10.0, 10.5)

    def _slot_ac(self) -> bool:
        kare_bas = self.adb.ekran_goruntusu_al(zorla=True)
        if self._kamyon_kurulum_acik_mi(kare_bas):
            return True

        for yuva_x, yuva_y in self._yesil_arti_yuvalari_bul(kare_bas)[:4]:
            if not self.aktif_mi():
                return False
            self.girdi.dokun(yuva_x, yuva_y, "[KAMYON] Boş yuva (+)")
            self.bekle(10.0, 10.5)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is not None and (self._kamyon_kurulum_acik_mi(kare) or self._mavi_gidelim_buton_bul(kare)):
                return True
            self._yanlis_kamyon_popup_kapat(kare)

        for sx, sy in ((0.3167, 0.4208), (0.4407, 0.4219), (0.5648, 0.4240), (0.6852, 0.4229)):
            if not self.aktif_mi():
                return False
            self.girdi.oran_dokun(sx, sy, f"Kamyon Yuvası ({int(sx*100)}%)")
            self.bekle(10.0, 10.5)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if kare is not None and (self._kamyon_kurulum_acik_mi(kare) or self._mavi_gidelim_buton_bul(kare)):
                return True
            self._yanlis_kamyon_popup_kapat(kare)
        return False

    @staticmethod
    def _gelmis_kamyon_balonlari_bul(kare) -> list:
        """
        Kamyonunuz yolunda görevini bitirip dönmüş kamyonların üzerindeki beyaz sandık baloncuklarını bulur.
        """
        import cv2
        import numpy as np

        if kare is None:
            return []
        h, w = kare.shape[:2]
        x1, y1, x2, y2 = int(w * 0.15), int(h * 0.22), int(w * 0.85), int(h * 0.46)
        alan = kare[y1:y2, x1:x2]
        if alan.size == 0:
            return []

        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        beyaz = cv2.inRange(hsv, np.array([0, 0, 195]), np.array([180, 60, 255]))
        beyaz = cv2.morphologyEx(beyaz, cv2.MORPH_CLOSE, np.ones((4, 4), np.uint8))
        konturlar, _ = cv2.findContours(beyaz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        min_alan = max(120, int(w * h * 0.0006))
        adaylar = []
        for k in konturlar:
            if cv2.contourArea(k) < min_alan:
                continue
            bx, by, bw, bh = cv2.boundingRect(k)
            if not (0.04 * w <= bw <= 0.22 * w and 0.03 * h <= bh <= 0.14 * h):
                continue
            kutu_hsv = hsv[by:by + bh, bx:bx + bw]
            mavi_sandik = cv2.inRange(kutu_hsv, np.array([88, 70, 90]), np.array([132, 255, 255]))
            renkli_sandik = cv2.inRange(kutu_hsv, np.array([0, 75, 90]), np.array([180, 255, 255]))
            if cv2.countNonZero(mavi_sandik) >= max(20, int(w * h * 0.00008)) or cv2.countNonZero(renkli_sandik) >= max(25, int(w * h * 0.00010)):
                adaylar.append((int(x1 + bx + bw // 2), int(y1 + by + bh // 2)))
        return adaylar

    def _gelmis_kamyonlari_topla(self) -> int:
        toplanan = 0
        for _ in range(6):
            if not self.aktif_mi():
                break
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            balonlar = self._gelmis_kamyon_balonlari_bul(kare)
            tiklandi = False

            if balonlar:
                tx, ty = balonlar[0]
                self.girdi.dokun(tx, ty, "[KAMYON] Gelmiş kamyon sandığı toplanıyor")
                tiklandi = True
            else:
                for ikon in ("tumunu_al.png", "tmn_al.png", "odul_al.png", "sandik.png"):
                    konum, _ = self.sablon.karede_bul(kare, ikon, esik=0.70, coklu_olcek=True)
                    if konum:
                        self.girdi.dokun(konum[0], konum[1], f"[KAMYON] {ikon} ile ödül toplanıyor")
                        tiklandi = True
                        break

                if not tiklandi:
                    metin_k, eslesen = self.ocr.metin_bul(
                        kare,
                        ["Ödülü Al", "Ödülleri Al", "Tamamlandı", "Topla"],
                        bolge="orta",
                        kontrast_yedek=True,
                    )
                    if metin_k:
                        self.girdi.dokun(metin_k[0], metin_k[1], f'[KAMYON] "{eslesen}" ile ödül toplanıyor')
                        tiklandi = True

            if not tiklandi:
                break

            toplanan += 1
            self.bekle(10.0, 10.5)

            for _adim in range(5):
                kare_m = self.adb.ekran_goruntusu_al(zorla=True)
                if kare_m is None:
                    break
                if self.ocr.metin_bul(kare_m, ["Başkalarının", "Savaş Alanınızdan", "Günün ticaret"], bolge="alt", kontrast_yedek=False)[0]:
                    break

                if self.ocr.metin_bul(kare_m, ["TEBRİKLER", "Tebrikler", "Kazanıldı"], bolge=None, kontrast_yedek=True)[0]:
                    self.girdi.oran_dokun(0.50, 0.86, "[KAMYON] Tebrikler kapat")
                    self.bekle(10.0, 10.5)
                    continue

                if self.akilli_tikla(
                    metin=["Ödülü Al", "Ödülleri Al", "Tümünü Al", "Hepsini Topla", "Tamam", "Devam Et", "Onayla"],
                    sablonlar=["tumunu_al.png", "tmn_al.png", "onayla.png"],
                    bolge=None,
                    esik=0.72,
                    sure_sn=0.0,
                    coklu_olcek=True,
                    ocr_oncelik=True,
                    kontrast_yedek=True,
                ):
                    self.bekle(10.0, 10.5)
                    continue

                h, w = kare_m.shape[:2]
                sol_alt = (0, int(h * 0.85), int(w * 0.25), h)
                geri, _ = self.sablon.karede_bul(kare_m, "geri_oku.png", esik=0.72, bolge=sol_alt, coklu_olcek=True)
                if not geri:
                    geri, _ = self.sablon.karede_bul(kare_m, "geri.png", esik=0.72, bolge=sol_alt, coklu_olcek=True)
                if geri:
                    self.girdi.dokun(geri[0], geri[1], "[KAMYON] Detaylardan geri dön")
                    self.bekle(10.0, 10.5)
                    continue

                carpi, _ = self.sablon.karede_bul(kare_m, "carpi.png", esik=0.74, coklu_olcek=True)
                if carpi:
                    self.girdi.dokun(carpi[0], carpi[1], "[KAMYON] Ödül penceresi kapat")
                    self.bekle(10.0, 10.5)
                    continue

                self.girdi.oran_dokun(0.09, 0.94, "[KAMYON] Kamyon yoluna geri dön")
                self.bekle(10.0, 10.5)
        return toplanan

    def calistir(self, maks_yenileme: int = 5):
        durum = self.gorev_durumu_oku()
        if int(durum.get("kalan_kamyon_hakki", 4)) <= 0:
            self.log("[KAMYON] Bugünkü kamyon hakları tamamlandı.")
            return False

        self.log("=== Ticaret Kamyonları Başlıyor ===")
        hedef_kaliteler = self.ayarlar.get("kurallar", {}).get("kamyon_hedef_kalite", ["UR", "SSR"])

        if not self.akilli_tikla(
            sablonlar=["kamyon_ikon.png", "kamyon.png", "truck.png"],
            esik=0.75,
            sure_sn=2.0,
            coklu_olcek=True,
        ):
            self.log("[KAMYON] Kamyon simgesi bulunamadı, güvenli çıkılıyor.")
            return False

        self.bekle(10.0, 10.5)
        self.ekran_bekle(
            metin=["Kamyonunuz", "Başkalarının", "Günün ticaret sayısı", "Kamyonlarım"],
            bolge="alt",
            sure_sn=5.0,
            kontrast_yedek=True,
        )
        self._kamyonunuz_sekmesine_gec()

        toplanan_kamyon = self._gelmis_kamyonlari_topla()
        if self.akilli_tikla(
            metin=["Ödülü Al", "Ödülleri Al", "Tümünü Al", "Hepsini Topla", "Tamamla"],
            sablonlar=["tumunu_al.png", "tmn_al.png"],
            bolge="alt",
            esik=0.70,
            sure_sn=0.0,
            coklu_olcek=True,
            ocr_oncelik=True,
            kontrast_yedek=True,
        ):
            toplanan_kamyon += 1
            self.bekle(10.0, 10.5)
            if self.akilli_tikla(metin=["Devam Et", "Tamam", "Kapat"], bolge="alt", sure_sn=0.0, ocr_oncelik=True):
                self.bekle(10.0, 10.5)

        if toplanan_kamyon:
            self.log(f"[KAMYON] {toplanan_kamyon} gelen kamyon ödülü toplandı.")

        kare_ust = self.adb.ekran_goruntusu_al(zorla=True)
        if kare_ust is not None and self.ocr.metin_bul(kare_ust, ["4/4"], bolge="ust", kontrast_yedek=True)[0]:
            self.log("[KAMYON] Günün ticaret sayısı (4/4) dolmuş.")
            self.sifirla.ana_ekrana_don(3)
            return False

        if not self._slot_ac():
            self.log("[KAMYON] Boş kamyon yuvası açılamadı.")
            self.sifirla.ana_ekrana_don(3)
            return False

        for deneme in range(maks_yenileme):
            if not self.aktif_mi():
                break
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if self._kalite_kontrol_et(kare, hedef_kaliteler):
                self.log(f"[KAMYON] Hedef kalite ({'/'.join(hedef_kaliteler)}) bulundu!")
                break
            zar_konum = self._ucretsiz_zar_bul(kare)
            if not zar_konum:
                if self.ocr.metin_bul(kare, ["Ücretsiz", "Ucretsiz"], bolge="ust", kontrast_yedek=True)[0]:
                    w_k, h_k = kare.shape[1], kare.shape[0]
                    zar_konum = (int(w_k * 0.8537), int(h_k * 0.3990))
                else:
                    self.log("[KAMYON] Ücretsiz zar hakkı bulunamadı, elmas harcamamak için yenileme durduruldu.")
                    break
            self.log(f"[KAMYON] Kalite ücretsiz yenileniyor ({deneme + 1}/{maks_yenileme})...")
            self.girdi.dokun(zar_konum[0], zar_konum[1], "[KAMYON] Ücretsiz Zar")
            self.bekle(10.0, 10.5)

        gonderildi = False
        gidelim_basildi = self.akilli_tikla(
            metin=["Hadi gidelim", "Gönder", "Yola Çık", "Sevkiyat"],
            sablonlar=["kamyon_baslat.png", "Yuruyus_btn.png", "yuruyus.png"],
            bolge="alt",
            esik=0.70,
            sure_sn=1.5,
            coklu_olcek=True,
            ocr_oncelik=True,
            kontrast_yedek=True,
        )
        if not gidelim_basildi:
            kare_g = self.adb.ekran_goruntusu_al(zorla=True)
            mavi_g = self._mavi_gidelim_buton_bul(kare_g)
            if mavi_g:
                self.girdi.dokun(mavi_g[0], mavi_g[1], "[KAMYON] Hadi gidelim")
                gidelim_basildi = True
            else:
                self.girdi.oran_dokun(0.4833, 0.8646, "[KAMYON] Hadi gidelim (koordinat)")
                gidelim_basildi = True

        if gidelim_basildi:
            self.bekle(10.0, 10.5)
            kare_son = self.adb.ekran_goruntusu_al(zorla=True)
            if kare_son is not None and not self.ocr.metin_bul(kare_son, ["Kamyonunuz", "Başkalarının"], bolge="alt")[0]:
                if self.akilli_tikla(
                    metin=["Yürüyüş", "Hadi gidelim", "Gönder", "Onayla"],
                    sablonlar=["Yuruyus_btn.png", "yuruyus.png"],
                    bolge="alt",
                    esik=0.70,
                    sure_sn=1.0,
                    coklu_olcek=True,
                    ocr_oncelik=True,
                ):
                    self.bekle(10.0, 10.5)
            gonderildi = True
            durum["kalan_kamyon_hakki"] = max(0, int(durum.get("kalan_kamyon_hakki", 4)) - 1)
            self.gorev_durumu_yaz(durum)
            self.log(f"[KAMYON] Kamyon gönderildi (Kalan hak: {durum['kalan_kamyon_hakki']}).")

        self.sifirla.ana_ekrana_don(4)
        return gonderildi
