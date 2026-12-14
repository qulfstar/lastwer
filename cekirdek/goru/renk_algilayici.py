import cv2
import numpy as np


class RenkAlgilayici:
    """
    Kırmızı bildirim noktası, saldırı uyarısı yanıp sönmesi ve piksel renk kontrolü.
    """

    @staticmethod
    def kirmizi_nokta_var_mi(ekran, bolge=None, min_piksel: int = 18) -> bool:
        if ekran is None:
            return False
        alan = ekran
        if bolge is not None:
            x1, y1, x2, y2 = bolge
            alan = ekran[max(0, y1):y2, max(0, x1):x2]
        if alan.size == 0:
            return False

        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(hsv, np.array([0, 140, 120]), np.array([10, 255, 255]))
        mask2 = cv2.inRange(hsv, np.array([170, 140, 120]), np.array([180, 255, 255]))
        kirmizi_maske = cv2.bitwise_or(mask1, mask2)
        return int(cv2.countNonZero(kirmizi_maske)) >= min_piksel

    @staticmethod
    def kirmizi_nokta_koordinatlari(ekran, bolge=None, min_alan: int = 15) -> list:
        if ekran is None:
            return []
        ox, oy = 0, 0
        alan = ekran
        if bolge is not None:
            x1, y1, x2, y2 = bolge
            ox, oy = max(0, x1), max(0, y1)
            alan = ekran[oy:y2, ox:x2]
        if alan.size == 0:
            return []

        hsv = cv2.cvtColor(alan, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(hsv, np.array([0, 90, 85]), np.array([12, 255, 255]))
        mask2 = cv2.inRange(hsv, np.array([168, 90, 85]), np.array([180, 255, 255]))
        mask = cv2.bitwise_or(mask1, mask2)
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)

        konturlar, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        noktalar = []
        for k in konturlar:
            if cv2.contourArea(k) < min_alan:
                continue
            x, y, w, h = cv2.boundingRect(k)
            noktalar.append((int(ox + x + w // 2), int(oy + y + h // 2)))
        return noktalar
