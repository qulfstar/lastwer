import os
import cv2


class SablonEslestirici:
    """
    OpenCV çoklu ölçek (multi-scale) ikon ve buton bulma motoru.
    varliklar/ altındaki tüm klasörleri ve varsa eski templates_img/ klasörünü tarar.
    """

    def __init__(self, kok_dizin: str, varsayilan_esik: float = 0.78, olcekler=None):
        self.kok_dizin = kok_dizin
        self.varliklar_dir = os.path.join(kok_dizin, "varliklar")
        self.eski_sablon_dir = os.path.join(kok_dizin, "templates_img")
        self.varsayilan_esik = varsayilan_esik
        self.olcekler = olcekler or [1.0, 0.92, 1.08, 0.85, 1.15]
        self.genis_olcekler = [2.05, 1.90, 2.20, 1.72, 1.50, 1.32, 0.72, 0.56, 0.48]
        self._tercih_olcek = {}

        for alt in ["ui_ortak", "us_ikonlari", "dunya_ikonlari", "etkinlikler"]:
            os.makedirs(os.path.join(self.varliklar_dir, alt), exist_ok=True)

    def _dosya_yolu_bul(self, sablon_adi: str):
        temiz = os.path.basename(sablon_adi)
        if not temiz.endswith(".png"):
            temiz += ".png"

        # 1) Doğrudan alt klasör yolu verilmişse
        dogrudan = os.path.join(self.varliklar_dir, sablon_adi if sablon_adi.endswith(".png") else f"{sablon_adi}.png")
        if os.path.exists(dogrudan):
            return dogrudan

        # 2) varliklar/ alt klasörlerinde ara
        for kok, _, dosyalar in os.walk(self.varliklar_dir):
            if temiz in dosyalar:
                return os.path.join(kok, temiz)

        # 3) Eski templates_img/ klasörüyle tam geriye dönük uyumluluk
        eski_yol = os.path.join(self.eski_sablon_dir, temiz)
        if os.path.exists(eski_yol):
            return eski_yol
        return None

    def tum_sablonlari_listele(self) -> list:
        bulunanlar = set()
        for taban in (self.varliklar_dir, self.eski_sablon_dir):
            if not os.path.exists(taban):
                continue
            for kok, _, dosyalar in os.walk(taban):
                for d in dosyalar:
                    if d.endswith(".png"):
                        rel = os.path.relpath(os.path.join(kok, d), taban).replace("\\", "/")
                        bulunanlar.add(rel if taban == self.varliklar_dir else d)
        return sorted(bulunanlar)

    def sablon_yolu_getir(self, sablon_adi: str):
        return self._dosya_yolu_bul(sablon_adi)

    @staticmethod
    def _bolge_coz(ekran, bolge):
        h, w = ekran.shape[:2]
        if bolge is None:
            return 0, 0, ekran
        if isinstance(bolge, (list, tuple)) and len(bolge) == 4:
            x1, y1, x2, y2 = bolge
            ox, oy = max(0, x1), max(0, y1)
            return ox, oy, ekran[oy:y2, ox:x2]
        if isinstance(bolge, str):
            if bolge == "alt":
                y1 = int(h * 0.42)
                return 0, y1, ekran[y1:h, :]
            if bolge == "ust":
                y2 = int(h * 0.55)
                return 0, 0, ekran[:y2, :]
            if bolge == "sag_alt":
                x1, y1 = int(w * 0.45), int(h * 0.45)
                return x1, y1, ekran[y1:h, x1:w]
            if bolge == "orta":
                y1, y2 = h // 4, (3 * h) // 4
                return 0, y1, ekran[y1:y2, :]
            if bolge == "sol":
                x1, y1, x2, y2 = 0, int(h * 0.50), int(w * 0.35), int(h * 0.98)
                return x1, y1, ekran[y1:y2, x1:x2]
        return 0, 0, ekran

    @staticmethod
    def _olcekle(sablon, olcek: float):
        if olcek == 1.0:
            return sablon
        th, tw = sablon.shape[:2]
        nw, nh = max(8, int(tw * olcek)), max(8, int(th * olcek))
        interp = cv2.INTER_CUBIC if olcek > 1.0 else cv2.INTER_AREA
        return cv2.resize(sablon, (nw, nh), interpolation=interp)

    def karede_bul(self, ekran, sablon_adi: str, esik: float = None, bolge=None, coklu_olcek: bool = False, genis_olcek: bool = False):
        if ekran is None or not sablon_adi:
            return None, 0.0
        yol = self._dosya_yolu_bul(sablon_adi)
        if not yol:
            return None, 0.0

        sablon = cv2.imread(yol, cv2.IMREAD_COLOR)
        if sablon is None:
            return None, 0.0

        esik = self.varsayilan_esik if esik is None else float(esik)
        ox, oy, arama_alani = self._bolge_coz(ekran, bolge)

        sh, sw = arama_alani.shape[:2]
        th, tw = sablon.shape[:2]
        if sh == 0 or sw == 0 or th == 0 or tw == 0:
            return None, 0.0

        temiz = os.path.basename(sablon_adi)
        en_iyi_skor = 0.0
        en_iyi_merkez = None
        en_iyi_olcek = 1.0
        denenecek_olcekler = list(self.olcekler) if coklu_olcek else [1.0]
        if coklu_olcek and temiz in self._tercih_olcek:
            tercih = self._tercih_olcek[temiz]
            if tercih in denenecek_olcekler:
                denenecek_olcekler.remove(tercih)
            denenecek_olcekler.insert(0, tercih)

        denendi = set()

        def _tara(olcek_listesi, min_boyut: int = 8):
            nonlocal en_iyi_skor, en_iyi_merkez, en_iyi_olcek
            for olcek in olcek_listesi:
                if olcek in denendi:
                    continue
                denendi.add(olcek)
                hedef_sablon = self._olcekle(sablon, olcek)
                ht, wt = hedef_sablon.shape[:2]
                if ht < min_boyut or wt < min_boyut or ht > sh or wt > sw:
                    continue
                res = cv2.matchTemplate(arama_alani, hedef_sablon, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(res)
                if max_val > en_iyi_skor:
                    en_iyi_skor = float(max_val)
                    en_iyi_olcek = float(olcek)
                    en_iyi_merkez = (
                        int(ox + max_loc[0] + wt // 2),
                        int(oy + max_loc[1] + ht // 2),
                    )
                if en_iyi_skor >= max(esik, 0.86):
                    break

        _tara(denenecek_olcekler, min_boyut=8)
        if en_iyi_skor < esik and coklu_olcek and (genis_olcek or (min(th, tw) < 55 and temiz not in ("carpi.png", "x.png"))):
            _tara(self.genis_olcekler, min_boyut=14)

        if en_iyi_skor >= esik and en_iyi_merkez is not None:
            self._tercih_olcek[temiz] = en_iyi_olcek
            return en_iyi_merkez, round(en_iyi_skor, 3)
        return None, round(en_iyi_skor, 3)

    def tumunu_karede_bul(
        self,
        ekran,
        sablon_adi: str,
        esik: float = None,
        bolge=None,
        coklu_olcek: bool = False,
        maks_sonuc: int = 8,
        min_mesafe: int = 44,
        genis_olcek: bool = False,
    ) -> list:
        import numpy as np

        if ekran is None or not sablon_adi:
            return []
        yol = self._dosya_yolu_bul(sablon_adi)
        if not yol:
            return []

        sablon = cv2.imread(yol, cv2.IMREAD_COLOR)
        if sablon is None:
            return []

        esik = self.varsayilan_esik if esik is None else float(esik)
        ox, oy, arama_alani = self._bolge_coz(ekran, bolge)

        sh, sw = arama_alani.shape[:2]
        th, tw = sablon.shape[:2]
        if sh == 0 or sw == 0 or th == 0 or tw == 0:
            return []

        temiz = os.path.basename(sablon_adi)
        adaylar = []
        denendi = set()

        def _tara_liste(olcek_listesi, min_boyut: int = 8):
            for olcek in olcek_listesi:
                if olcek in denendi:
                    continue
                denendi.add(olcek)
                hedef_sablon = self._olcekle(sablon, olcek)
                ht, wt = hedef_sablon.shape[:2]
                if ht < min_boyut or wt < min_boyut or ht > sh or wt > sw:
                    continue
                res = cv2.matchTemplate(arama_alani, hedef_sablon, cv2.TM_CCOEFF_NORMED)
                ys, xs = np.where(res >= esik)
                if len(xs) == 0:
                    continue
                skorlar = res[ys, xs]
                sirali = np.argsort(skorlar)[::-1][:40]
                for idx in sirali:
                    cx = int(ox + xs[idx] + wt // 2)
                    cy = int(oy + ys[idx] + ht // 2)
                    adaylar.append((float(skorlar[idx]), cx, cy))

        denenecek_olcekler = list(self.olcekler) if coklu_olcek else [1.0]
        _tara_liste(denenecek_olcekler, min_boyut=8)
        if not adaylar and coklu_olcek and (genis_olcek or min(th, tw) < 55):
            _tara_liste(self.genis_olcekler, min_boyut=14)

        adaylar.sort(key=lambda t: t[0], reverse=True)
        sonuclar = []
        for skor, cx, cy in adaylar:
            if not any(abs(cx - sx) < min_mesafe and abs(cy - sy) < min_mesafe for sx, sy, _ in sonuclar):
                sonuclar.append((cx, cy, round(skor, 3)))
                if len(sonuclar) >= maks_sonuc:
                    break
        return sonuclar

    def kirp_ve_kaydet(self, adb_istemci, ad: str, x: int, y: int, w: int = 90, h: int = 46, alt_klasor: str = "ui_ortak") -> str:
        ekran = adb_istemci.ekran_goruntusu_al(zorla=True)
        if ekran is None:
            raise RuntimeError("Ekran görüntüsü alınamadı")

        img_h, img_w = ekran.shape[:2]
        x1 = max(0, x - w // 2)
        y1 = max(0, y - h // 2)
        x2 = min(img_w, x + w // 2)
        y2 = min(img_h, y + h // 2)

        kirpilan = ekran[y1:y2, x1:x2]
        if kirpilan.size == 0:
            raise ValueError("Kırpılan alan boş")

        hedef_klasor = os.path.join(self.varliklar_dir, alt_klasor)
        os.makedirs(hedef_klasor, exist_ok=True)
        dosya_adi = f"{ad}.png"
        cv2.imwrite(os.path.join(hedef_klasor, dosya_adi), kirpilan)
        return f"{alt_klasor}/{dosya_adi}"
