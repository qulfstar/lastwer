import threading
import cv2
import numpy as np
from gorevler.temel_gorev import TemelGorev

_GUNLUK_KILIT = threading.Lock()


class VipVeMagaza(TemelGorev):
    ad = "Günlük Görev Ödülleri"

    def _gunluk_ekraninda_mi(self, kare) -> bool:
        if kare is None:
            return False
        return bool(
            self.ocr.metin_bul(
                kare,
                ["Sonraki Yenileme", "Günlük Görevler", "Ana Görev", "Sezon"],
                bolge="ust",
                kontrast_yedek=True,
            )[0]
        )

    def _gunluk_penceresi_ac(self) -> bool:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if not self._gunluk_ekraninda_mi(kare):
            self.girdi.oran_dokun(0.065, 0.86, "[GÜNLÜK] Sarı telsiz ikonu")
            self.bekle(2.0, 2.4)
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            if not self._gunluk_ekraninda_mi(kare):
                self.sifirla.ana_ekrana_don(3)
                self.girdi.oran_dokun(0.065, 0.86, "[GÜNLÜK] Sarı telsiz tekrar")
                self.bekle(2.0, 2.4)
        self.girdi.oran_dokun(0.82, 0.10, "[GÜNLÜK] Günlük Görevler sekmesi")
        self.bekle(1.4, 1.8)
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        return self._gunluk_ekraninda_mi(kare)

    def _odul_ve_sandik_topla(self) -> int:
        toplanan = 0
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if kare is None:
            return 0
        h, w = kare.shape[:2]

        # 1) Tamamlanmis gorevlerin yesil "Al" butonlarini topla
        for _ in range(10):
            if not self.aktif_mi():
                break
            kare_l = self.adb.ekran_goruntusu_al(zorla=True)
            if kare_l is None:
                break
            sag_roi = kare_l[int(h * 0.34):int(h * 0.88), int(w * 0.70):int(w * 0.96)]
            al_konum = None
            if sag_roi.size > 0:
                hsv = cv2.cvtColor(sag_roi, cv2.COLOR_BGR2HSV)
                yesil = cv2.inRange(hsv, np.array([38, 100, 100]), np.array([86, 255, 255]))
                konturlar, _ = cv2.findContours(yesil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for k in konturlar:
                    if cv2.contourArea(k) >= int(w * h * 0.0025):
                        bx, by, bw, bh = cv2.boundingRect(k)
                        if bw >= int(w * 0.12) and bh >= int(h * 0.025):
                            al_konum = (int(w * 0.70) + bx + bw // 2, int(h * 0.34) + by + bh // 2)
                            break
            if not al_konum:
                break
            self.girdi.dokun(al_konum[0], al_konum[1], "[GÜNLÜK] Görev ödülü (Al)")
            toplanan += 1
            self.bekle(1.0, 1.3)

        # 2) Acik aktiflik sandiklarindan SADECE 1 tanesine dokun (tum birikmis sandiklari toplar)
        for ox in (0.26, 0.42, 0.58, 0.74, 0.90):
            if not self.aktif_mi():
                break
            self.girdi.oran_dokun(ox, 0.22, "[GÜNLÜK] Aktiflik sandığı kontrol ediliyor")
            self.bekle(1.0, 1.3)
            kare_s = self.adb.ekran_goruntusu_al(zorla=True)
            if kare_s is not None and not self.ocr.metin_bul(kare_s, ["Sonraki Yenileme", "Günlük Görevler"], bolge="ust", kontrast_yedek=False)[0]:
                self.girdi.oran_dokun(0.50, 0.85, "[GÜNLÜK] Tüm aktiflik sandıkları toplandı")
                toplanan += 1
                self.bekle(1.0, 1.3)
                break
        return toplanan

    def calistir(self):
        with _GUNLUK_KILIT:
            if not self._gunluk_penceresi_ac():
                self.log("[GÜNLÜK] Günlük Görevler penceresi açılamadı.")
                return False

            toplanan = self._odul_ve_sandik_topla()
            self.log(f"[GÜNLÜK] Kontrol tamamlandı. Toplanan ödül/sandık: {toplanan}")
            self.sifirla.ana_ekrana_don(2)
            return True
