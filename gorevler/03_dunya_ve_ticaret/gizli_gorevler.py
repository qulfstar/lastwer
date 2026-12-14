import cv2
import numpy as np
from gorevler.temel_gorev import TemelGorev


class GizliGorevler(TemelGorev):
    ad = "Gizli Görevler"

    def _al_butonu_aktif_mi(self, kare) -> bool:
        """(0.854, 0.469) bölgesinde yeşil 'Al' butonu varsa True, mavi 'Git' veya boşsa False."""
        if kare is None:
            return False

        h, w = kare.shape[:2]
        cx, cy = int(w * 0.854), int(h * 0.469)
        x1, y1 = max(0, cx - int(w * 0.07)), max(0, cy - int(h * 0.035))
        x2, y2 = min(w, cx + int(w * 0.07)), min(h, cy + int(h * 0.035))
        roi = kare[y1:y2, x1:x2]
        if roi.size == 0:
            return False

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yesil = cv2.inRange(hsv, np.array([35, 80, 110]), np.array([92, 255, 255]))
        mavi = cv2.inRange(hsv, np.array([95, 110, 110]), np.array([128, 255, 255]))

        toplam_px = float(yesil.size)
        yesil_oran = float(np.count_nonzero(yesil)) / toplam_px
        mavi_oran = float(np.count_nonzero(mavi)) / toplam_px

        if mavi_oran > yesil_oran and mavi_oran >= 0.12:
            return False
        return yesil_oran >= 0.12

    def _tebrikler_kapat(self):
        self.girdi.oran_dokun(0.50, 0.86, "hepsini_begen_kapat")
        self.bekle(1.2, 1.5)

    def calistir(self):
        self.log("=== Gizli Görevler Başlıyor ===")

        self.girdi.oran_dokun(0.063, 0.635, "dunyagizligorevicon")
        self.bekle(1.5, 1.9)

        kare = self.adb.ekran_goruntusu_al(zorla=True)
        if self._al_butonu_aktif_mi(kare):
            self.girdi.oran_dokun(0.854, 0.469, "al")
            self.bekle(1.5, 1.9)
            self._tebrikler_kapat()

        self.girdi.oran_dokun(0.633, 0.939, "megakonuslandir_1")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.481, 0.822, "simdigerceklestir_1")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.912, 0.128, "konuslandirma_kapat_1")
        self.bekle(1.2, 1.5)

        self.girdi.oran_dokun(0.343, 0.943, "megayenileme")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.50, 0.675, "yenileme_onayla")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.918, 0.258, "yenileme_kapat")
        self.bekle(1.2, 1.5)

        self.girdi.oran_dokun(0.633, 0.939, "megakonuslandir_2")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.481, 0.822, "simdigerceklestir_2")
        self.bekle(1.5, 1.9)
        self.girdi.oran_dokun(0.912, 0.128, "konuslandirma_kapat_2")
        self.bekle(1.2, 1.5)

        self.sifirla.ana_ekrana_don(4)
        return True
