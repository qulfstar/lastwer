import difflib
import threading
import cv2


class OcrOkuyucu:
    """
    Hızlı bölgesel (ROI) metin okuyucu.
    Öncelik: RapidOCR (rapidocr / rapidocr_onnxruntime), kurulu değilse otomatik EasyOCR yedeği.
    """

    def __init__(self, tercih: str = "otomatik"):
        self.tercih = tercih
        self._motor_turu = None
        self._motor = None
        self._lock = threading.Lock()
        self._onbellek = {}

    def _baslat(self):
        if self._motor_turu is not None:
            return self._motor_turu, self._motor
        with self._lock:
            if self._motor_turu is not None:
                return self._motor_turu, self._motor

            if self.tercih in ("otomatik", "rapidocr"):
                def _sustur_rapidocr_log():
                    try:
                        import logging
                        for lg_ad in list(logging.Logger.manager.loggerDict.keys()) + ["RapidOCR", "rapidocr"]:
                            if "rapidocr" in str(lg_ad).lower():
                                logging.getLogger(str(lg_ad)).setLevel(logging.ERROR)
                    except Exception:
                        pass

                _sustur_rapidocr_log()
                try:
                    from rapidocr import RapidOCR
                    self._motor = RapidOCR()
                    _sustur_rapidocr_log()
                    self._motor_turu = "rapidocr"
                    return self._motor_turu, self._motor
                except Exception:
                    pass
                try:
                    from rapidocr_onnxruntime import RapidOCR
                    self._motor = RapidOCR()
                    _sustur_rapidocr_log()
                    self._motor_turu = "rapidocr"
                    return self._motor_turu, self._motor
                except Exception:
                    pass

            if self.tercih in ("otomatik", "easyocr"):
                try:
                    import easyocr
                    self._motor = easyocr.Reader(["tr"], gpu=False)
                    self._motor_turu = "easyocr"
                    return self._motor_turu, self._motor
                except Exception:
                    pass

            self._motor_turu = "yok"
            self._motor = None
            return self._motor_turu, self._motor

    def hazir_motor_adi(self) -> str:
        if self._motor_turu is not None:
            return self._motor_turu
        return "hazırlanıyor"

    def motor_adi(self) -> str:
        tur, _ = self._baslat()
        return tur

    @staticmethod
    def turkce_temizle(metin: str) -> str:
        if not metin:
            return ""
        degisim = str.maketrans("İıŞşĞğÜüÖöÇç", "iissgguuoocc")
        temiz = metin.translate(degisim).lower().replace("\u0307", "").strip()
        return temiz

    @staticmethod
    def _bolge_kes(kare, bolge):
        h, w = kare.shape[:2]
        if bolge is None:
            return 0, 0, kare
        if isinstance(bolge, (list, tuple)) and len(bolge) == 4:
            x1, y1, x2, y2 = bolge
            ox, oy = max(0, x1), max(0, y1)
            return ox, oy, kare[oy:y2, ox:x2]
        if isinstance(bolge, str):
            if bolge == "alt":
                y1 = int(h * 0.42)
                return 0, y1, kare[y1:h, :]
            if bolge == "ust":
                y2 = int(h * 0.55)
                return 0, 0, kare[:y2, :]
            if bolge == "sag_alt":
                x1, y1 = int(w * 0.45), int(h * 0.45)
                return x1, y1, kare[y1:h, x1:w]
            if bolge == "orta":
                y1, y2 = h // 4, (3 * h) // 4
                return 0, y1, kare[y1:y2, :]
            if bolge == "sol":
                x1, y1, x2, y2 = 0, int(h * 0.50), int(w * 0.35), int(h * 0.98)
                return x1, y1, kare[y1:y2, x1:x2]
        return 0, 0, kare

    @staticmethod
    def _clahe_buyut(roi):
        try:
            import numpy as np
            h, w = roi.shape[:2]
            if h < 1000:
                olcek = 2.0 if h < 850 else 1.5
                roi = cv2.resize(roi, (int(w * olcek), int(h * olcek)), interpolation=cv2.INTER_CUBIC)
            lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
            l2 = clahe.apply(l)
            return cv2.cvtColor(cv2.merge((l2, a, b)), cv2.COLOR_LAB2BGR)
        except Exception:
            return roi

    @staticmethod
    def _kontrast_artir(roi):
        try:
            import numpy as np
            hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            # Sarı, yeşil ve mavi butonlardaki beyaz yazıları ayırıp beyaz zemine siyah metin yap
            maske1 = cv2.inRange(hsv, np.array([0, 0, 185]), np.array([180, 75, 255]))
            maske2 = cv2.inRange(hsv, np.array([0, 0, 212]), np.array([180, 105, 255]))
            beyaz = cv2.bitwise_or(maske1, maske2)
            siyah_zemin_ters = cv2.bitwise_not(beyaz)
            return cv2.cvtColor(siyah_zemin_ters, cv2.COLOR_GRAY2BGR)
        except Exception:
            return cv2.convertScaleAbs(roi, alpha=1.35, beta=12)

    @staticmethod
    def _kare_anahtari(kare, bolge, min_skor: float, kontrast: int):
        h, w = kare.shape[:2]
        adim = 8 if (h < 220 or w < 220) else 24
        ofset = 4 if adim == 8 else 12
        parmak_izi = (
            kare.shape,
            int(kare[::adim, ::adim].sum()),
            int(kare[ofset::adim + 8, ofset::adim + 8].sum()),
            bolge,
            round(float(min_skor), 2),
            int(kontrast),
        )
        return parmak_izi

    def kutulari_oku(self, kare, bolge=None, min_skor: float = 0.28, kontrast=False) -> list:
        if kare is None:
            return []
        tur, motor = self._baslat()
        if tur == "yok" or motor is None:
            return []

        mod = int(kontrast) if isinstance(kontrast, (int, bool)) else 0
        anahtar = self._kare_anahtari(kare, bolge, min_skor, mod)
        if anahtar in self._onbellek:
            return self._onbellek[anahtar]

        ox, oy, roi = self._bolge_kes(kare, bolge)
        if roi.size == 0:
            return []
        olcek = 1.0
        if mod == 1:
            roi = self._kontrast_artir(roi)
        elif mod == 2:
            eski_w = roi.shape[1]
            roi = self._clahe_buyut(roi)
            olcek = roi.shape[1] / max(1, eski_w)

        sonuc = []
        if tur == "rapidocr":
            cikti = motor(roi)
            if hasattr(cikti, "boxes") and hasattr(cikti, "txts") and hasattr(cikti, "scores"):
                boxes = cikti.boxes if cikti.boxes is not None else []
                txts = cikti.txts if cikti.txts is not None else []
                scores = cikti.scores if cikti.scores is not None else []
                for pts, metin, skor in zip(boxes, txts, scores):
                    s = float(skor)
                    if s < min_skor:
                        continue
                    cx = int(((pts[0][0] + pts[2][0]) / 2) / olcek) + ox
                    cy = int(((pts[0][1] + pts[2][1]) / 2) / olcek) + oy
                    sonuc.append((cx, cy, str(metin), s))
            else:
                res = cikti[0] if isinstance(cikti, tuple) else cikti
                if res:
                    for item in res:
                        pts, metin, skor = item[0], item[1], float(item[2])
                        if skor < min_skor:
                            continue
                        cx = int(((pts[0][0] + pts[2][0]) / 2) / olcek) + ox
                        cy = int(((pts[0][1] + pts[2][1]) / 2) / olcek) + oy
                        sonuc.append((cx, cy, str(metin), skor))
        elif tur == "easyocr":
            for pts, metin, skor in motor.readtext(roi):
                if float(skor) < min_skor:
                    continue
                cx = int(((pts[0][0] + pts[2][0]) / 2) / olcek) + ox
                cy = int(((pts[0][1] + pts[2][1]) / 2) / olcek) + oy
                sonuc.append((cx, cy, str(metin), float(skor)))

        if len(self._onbellek) >= 12:
            self._onbellek.clear()
        self._onbellek[anahtar] = sonuc
        return sonuc

    def _kutularda_ara(self, kutular: list, hedefler: list):
        for hedef in hedefler:
            h_temiz = self.turkce_temizle(hedef).strip(":.!?,()[]{}")
            if not h_temiz:
                continue
            h_kelimeler = [k for k in h_temiz.split() if k]
            tek_esik = 0.86 if len(h_temiz) <= 5 else (0.85 if len(h_temiz) <= 8 else 0.80)
            for cx, cy, metin, _ in kutular:
                m_temiz = self.turkce_temizle(metin)
                m_esnek = m_temiz.replace("1", "i").replace("0", "o").replace("5", "s")
                m_parcalar = [p.strip(":.!?,()[]{}") for p in m_esnek.split() if p.strip(":.!?,()[]{}")]
                m_ham_parcalar = [p.strip(":.!?,()[]{}") for p in m_temiz.split() if p.strip(":.!?,()[]{}")]
                tum_parcalar = m_parcalar + m_ham_parcalar
                if len(h_temiz) <= 3:
                    if (
                        h_temiz in tum_parcalar
                        or (h_temiz == "vip" and any(p.startswith("vip") for p in tum_parcalar))
                        or (
                            h_temiz == "sv"
                            and any(
                                p.startswith("sv") and (len(p) == 2 or p[2:].lstrip(".:").isdigit())
                                for p in m_ham_parcalar
                            )
                        )
                    ):
                        return (cx, cy), metin
                    continue
                if len(h_kelimeler) >= 2:
                    if h_temiz in m_temiz or h_temiz in m_esnek:
                        return (cx, cy), metin
                    if len(m_parcalar) == 1:
                        oran = max(
                            difflib.SequenceMatcher(None, h_temiz, m_temiz).ratio(),
                            difflib.SequenceMatcher(None, h_temiz, m_esnek).ratio(),
                        )
                        if oran >= 0.88:
                            return (cx, cy), metin
                    if tum_parcalar and all(
                        any(difflib.SequenceMatcher(None, hk, mp).ratio() >= 0.86 for mp in tum_parcalar)
                        for hk in h_kelimeler
                    ):
                        return (cx, cy), metin
                else:
                    if h_temiz in tum_parcalar:
                        return (cx, cy), metin
                    for parca in tum_parcalar:
                        if difflib.SequenceMatcher(None, h_temiz, parca).ratio() >= tek_esik:
                            return (cx, cy), metin
        return None, None

    def metin_bul(self, kare, hedef, min_skor: float = 0.28, bolge=None, kontrast_yedek: bool = False):
        if kare is None or not hedef:
            return None, None
        hedefler = list(hedef) if isinstance(hedef, (list, tuple)) else [hedef]
        kutular = self.kutulari_oku(kare, bolge=bolge, min_skor=min_skor, kontrast=0)
        konum, metin = self._kutularda_ara(kutular, hedefler)
        if konum:
            return konum, metin
        if kontrast_yedek:
            kutular_c = self.kutulari_oku(kare, bolge=bolge, min_skor=max(0.22, min_skor - 0.05), kontrast=2)
            konum, metin = self._kutularda_ara(kutular_c, hedefler)
            if konum:
                return konum, metin
            kutular_k = self.kutulari_oku(kare, bolge=bolge, min_skor=max(0.22, min_skor - 0.05), kontrast=1)
            konum, metin = self._kutularda_ara(kutular_k, hedefler)
            if konum:
                return konum, metin
        return None, None
