import shutil
import struct
import subprocess
import threading
import time
import cv2
import numpy as np


class AdbIstemci:
    """
    Emülatör/cihaz bağlantısı (LDPlayer / BlueStacks / Redroid / Docker Android ADB),
    ham screencap hızlandırması ve akıllı kare önbelleği (max_yas) yönetimi.
    """

    def __init__(
        self,
        hedef: str = "android-oyun:5555",
        ref_w: int = 720,
        ref_h: int = 1280,
        varsayilan_max_yas: float = 0.35,
        hizli_screencap: bool = True,
    ):
        self.hedef = hedef
        self.ref_w = ref_w
        self.ref_h = ref_h
        self.varsayilan_max_yas = max(0.05, float(varsayilan_max_yas))
        self.hizli_screencap = bool(hizli_screencap)
        self._adb_lock = threading.RLock()
        self._kare_onbellek = {"ts": 0.0, "cv": None, "png": None}
        self._durum_onbellek = {"ts": 0.0, "ok": False}
        self._boyut_onbellek = None
        self._surukle_modu = None
        self._raw_destek = True if self.hizli_screencap else False
        self._raw_hata_sayisi = 0
        self._son_girdi_ts = 0.0
        self._son_kare_sure_ms = 0.0
        self.son_hata = ""

    def hedef_degistir(self, yeni_hedef: str):
        with self._adb_lock:
            self.hedef = yeni_hedef.strip()
            self._durum_onbellek["ts"] = 0.0
            self._boyut_onbellek = None
            self._surukle_modu = None
            self._raw_destek = bool(self.hizli_screencap)
            self._raw_hata_sayisi = 0
            self.son_hata = ""
            self.onbellek_temizle()

    def onbellek_temizle(self, girdi_tetiklendi: bool = False):
        with self._adb_lock:
            self._kare_onbellek["ts"] = 0.0
            self._kare_onbellek["png"] = None
            if girdi_tetiklendi:
                self._son_girdi_ts = time.time()

    def mevcut_cihazlar(self) -> list:
        try:
            res = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=3)
            cihazlar = []
            for satir in res.stdout.splitlines()[1:]:
                parca = satir.strip().split()
                if len(parca) >= 2:
                    cihazlar.append(f"{parca[0]} ({parca[1]})")
            return cihazlar
        except Exception:
            return []

    def baglan(self) -> bool:
        if not shutil.which("adb"):
            self.son_hata = "Sistemde 'adb' komutu bulunamadı (android-tools-adb kurulu mu?)."
            self._durum_onbellek = {"ts": time.time(), "ok": False}
            return False

        try:
            if ":" in self.hedef:
                conn = subprocess.run(["adb", "connect", self.hedef], capture_output=True, text=True, timeout=5)
                cikti = (conn.stdout or conn.stderr or "").strip()
                if cikti and ("unable" in cikti.lower() or "failed" in cikti.lower() or "refused" in cikti.lower()):
                    self.son_hata = cikti
        except Exception as exc:
            self.son_hata = str(exc)

        self._durum_onbellek["ts"] = 0.0
        ok = self.bagli_mi(otomatik_baglan=False)
        if not ok and not self.son_hata:
            cihazlar = self.mevcut_cihazlar()
            if cihazlar:
                self.son_hata = f"Hedef aktif değil. Bulunan ADB cihazları: {', '.join(cihazlar)}"
            else:
                self.son_hata = f"'{self.hedef}' cihazına ulaşılamadı."
        elif ok:
            self.son_hata = ""
        return ok

    def bagli_mi(self, otomatik_baglan: bool = True) -> bool:
        now = time.time()
        ttl = 6.0 if self._durum_onbellek["ok"] else 2.0
        if now - self._durum_onbellek["ts"] < ttl:
            return self._durum_onbellek["ok"]
        if not shutil.which("adb"):
            self.son_hata = "'adb' komutu bulunamadı."
            self._durum_onbellek = {"ts": now, "ok": False}
            return False

        try:
            res = subprocess.run(
                ["adb", "-s", self.hedef, "get-state"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            ok = res.returncode == 0
            if not ok and otomatik_baglan and ":" in self.hedef:
                subprocess.run(["adb", "connect", self.hedef], capture_output=True, text=True, timeout=3)
                res2 = subprocess.run(
                    ["adb", "-s", self.hedef, "get-state"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                ok = res2.returncode == 0
                if not ok:
                    self.son_hata = (res2.stderr or res.stderr or "").strip()
            elif not ok:
                self.son_hata = (res.stderr or "").strip()
            else:
                self.son_hata = ""
        except Exception as exc:
            ok = False
            self.son_hata = str(exc)

        self._durum_onbellek["ts"] = now
        self._durum_onbellek["ok"] = ok
        return ok

    def cihaz_boyutu(self) -> tuple:
        if self._boyut_onbellek is not None:
            return self._boyut_onbellek
        try:
            res = subprocess.run(
                ["adb", "-s", self.hedef, "shell", "wm", "size"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            for line in res.stdout.splitlines():
                if "Override size" in line or "Physical size" in line:
                    parts = line.split(":")[-1].strip().split("x")
                    if len(parts) == 2:
                        self._boyut_onbellek = (int(parts[0]), int(parts[1]))
                        return self._boyut_onbellek
        except Exception:
            pass
        return self.ref_w, self.ref_h

    def olcekle(self, x: int, y: int) -> tuple:
        w, h = self.cihaz_boyutu()
        if w == self.ref_w and h == self.ref_h:
            return int(x), int(y)
        return int(round(x * (w / self.ref_w))), int(round(y * (h / self.ref_h)))

    @staticmethod
    def _raw_screencap_coz(ham: bytes):
        if not ham or len(ham) < 16:
            return None
        w, h, fmt = struct.unpack_from("<III", ham, 0)
        if not (1 <= w <= 4096 and 1 <= h <= 4096) or fmt not in (1, 2, 5):
            return None
        beklenen_piksel = w * h * 4
        if len(ham) == 12 + beklenen_piksel:
            baslik_boyutu = 12
        elif len(ham) == 16 + beklenen_piksel:
            baslik_boyutu = 16
        else:
            return None
        rgba = np.frombuffer(ham, dtype=np.uint8, count=beklenen_piksel, offset=baslik_boyutu).reshape((h, w, 4))
        return cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)

    def _kare_yakala_raw(self):
        res = subprocess.run(
            ["adb", "-s", self.hedef, "exec-out", "screencap"],
            capture_output=True,
            timeout=10,
        )
        if res.returncode != 0 or not res.stdout:
            return None
        return self._raw_screencap_coz(res.stdout)

    def _kare_yakala_png(self):
        res = subprocess.run(
            ["adb", "-s", self.hedef, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=10,
        )
        if res.returncode != 0 or not res.stdout:
            err = (res.stderr or b"").decode("utf-8", errors="ignore").strip()
            if err:
                self.son_hata = err
            return None, None
        arr = np.frombuffer(res.stdout, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return frame, res.stdout

    def ekran_goruntusu_al(self, max_yas: float = None, zorla: bool = False):
        if max_yas is None:
            max_yas = self.varsayilan_max_yas
        now = time.time()
        with self._adb_lock:
            cache_ts = self._kare_onbellek["ts"]
            cache_cv = self._kare_onbellek["cv"]
            if cache_cv is not None and cache_ts > 0.0:
                yas = now - cache_ts
                # Eger zorla=False ise verilen max_yas kadar onbellek kullan.
                # Eger zorla=True ise son dokunma/kaydirmadan sonra alinmis ve 160ms'den taze kareyi yeniden kullan (ardisik ADB yigilmasi onlenir).
                if (not zorla and yas <= max_yas) or (zorla and cache_ts > self._son_girdi_ts and yas <= 0.16):
                    return cache_cv.copy()

            t0 = time.perf_counter()
            frame = None
            png_bytes = None
            try:
                if self._raw_destek:
                    frame = self._kare_yakala_raw()
                    if frame is None:
                        self._raw_hata_sayisi += 1
                        if self._raw_hata_sayisi >= 2:
                            self._raw_destek = False
                    else:
                        self._raw_hata_sayisi = 0

                if frame is None:
                    frame, png_bytes = self._kare_yakala_png()
            except Exception as exc:
                self.son_hata = str(exc)
                return None

            if frame is None:
                if not self.son_hata:
                    self.son_hata = "Ekran görüntüsü çözümlenemedi."
                return None

            self._son_kare_sure_ms = (time.perf_counter() - t0) * 1000.0
            ts = time.time()
            self._kare_onbellek["ts"] = ts
            self._kare_onbellek["cv"] = frame
            self._kare_onbellek["png"] = png_bytes
            self._durum_onbellek = {"ts": ts, "ok": True}
            self.son_hata = ""
            return frame.copy()

    def ekran_png_al(self, max_yas: float = 0.8, zorla: bool = False):
        now = time.time()
        with self._adb_lock:
            if not zorla and self._kare_onbellek["png"] is not None and (now - self._kare_onbellek["ts"]) <= max_yas:
                return self._kare_onbellek["png"]
        frame = self.ekran_goruntusu_al(max_yas=max_yas, zorla=zorla)
        if frame is None:
            return None
        with self._adb_lock:
            if self._kare_onbellek["png"] is None:
                ok, buf = cv2.imencode(".png", frame)
                if ok:
                    self._kare_onbellek["png"] = buf.tobytes()
            return self._kare_onbellek["png"]

    def dokun(self, x: int, y: int):
        res = subprocess.run(
            ["adb", "-s", self.hedef, "shell", "input", "touchscreen", "tap", str(int(x)), str(int(y))],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.onbellek_temizle(girdi_tetiklendi=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "ADB dokunma komutu başarısız")

    def _input_hareket(self, komut: str, x1: int, y1: int, x2: int, y2: int, sure_ms: int):
        res = subprocess.run(
            [
                "adb", "-s", self.hedef, "shell", "input", "touchscreen", komut,
                str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(int(sure_ms)),
            ],
            capture_output=True,
            text=True,
            timeout=12,
        )
        self.onbellek_temizle(girdi_tetiklendi=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"ADB {komut} komutu başarısız")

    def kaydir(self, x1: int, y1: int, x2: int, y2: int, sure_ms: int = 700):
        # Kısa süreler konteyner/Unity oyunlarında dokunma olarak algılandığı için en az 650ms kullan
        etkin_sure = max(650, int(sure_ms))
        self._input_hareket("swipe", x1, y1, x2, y2, etkin_sure)

    @staticmethod
    def _kamera_kaydi_mi(kare1, kare2) -> bool:
        if kare1 is None or kare2 is None or kare1.shape != kare2.shape:
            return False
        h, w = kare1.shape[:2]
        roi1 = kare1[int(h * 0.24):int(h * 0.72), int(w * 0.18):int(w * 0.82)]
        roi2 = kare2[int(h * 0.24):int(h * 0.72), int(w * 0.18):int(w * 0.82)]
        if roi1.size == 0 or float(np.mean(cv2.absdiff(roi1, roi2))) < 7.0:
            return False

        pad_x, pad_y = max(10, int(w * 0.02)), max(12, int(h * 0.012))
        bolgeler = (
            (int(w * 0.20), int(h * 0.24), int(w * 0.44), int(h * 0.38)),
            (int(w * 0.52), int(h * 0.46), int(w * 0.76), int(h * 0.60)),
        )
        en_yuksek_sabit = 0.0
        for px1, py1, px2, py2 in bolgeler:
            yama = kare1[py1:py2, px1:px2]
            arama = kare2[max(0, py1 - pad_y):min(h, py2 + pad_y), max(0, px1 - pad_x):min(w, px2 + pad_x)]
            if yama.size == 0 or arama.shape[0] < yama.shape[0] or arama.shape[1] < yama.shape[1]:
                continue
            _, skor, _, _ = cv2.minMaxLoc(cv2.matchTemplate(arama, yama, cv2.TM_CCOEFF_NORMED))
            if skor > en_yuksek_sabit:
                en_yuksek_sabit = float(skor)
        # Kamera gerçekten kaydıysa referans yamalar eski koordinatında sabit kalamaz
        return en_yuksek_sabit < 0.75

    def _motionevent_surukle(self, x1: int, y1: int, x2: int, y2: int, sure_ms: int):
        adim = 10
        adim_bekle = max(0.045, min(0.10, (sure_ms / 1000.0) / adim))
        # İlk hareketi 40ms içinde başlat ki oyun uzun basılı tutma (bina taşıma/seçim) algılamasın
        dx_ilk = int(round(x1 + (x2 - x1) * 0.05))
        dy_ilk = int(round(y1 + (y2 - y1) * 0.05))
        komutlar = [
            f"input touchscreen motionevent DOWN {int(x1)} {int(y1)}",
            "sleep 0.040",
            f"input touchscreen motionevent MOVE {dx_ilk} {dy_ilk}",
            f"sleep {adim_bekle:.3f}",
        ]
        for i in range(2, adim + 1):
            t = i / float(adim)
            mx = int(round(x1 + (x2 - x1) * t))
            my = int(round(y1 + (y2 - y1) * t))
            komutlar.append(f"input touchscreen motionevent MOVE {mx} {my}")
            if i < adim:
                komutlar.append(f"sleep {adim_bekle:.3f}")
        komutlar.append("sleep 0.12")
        komutlar.append(f"input touchscreen motionevent UP {int(x2)} {int(y2)}")
        res = subprocess.run(
            ["adb", "-s", self.hedef, "shell", " && ".join(komutlar)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.onbellek_temizle(girdi_tetiklendi=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "ADB motionevent sürükleme başarısız")

    def _surukle_tek_deneme(self, mod: str, x1: int, y1: int, x2: int, y2: int, sure_ms: int):
        if mod == "motionevent":
            self._motionevent_surukle(x1, y1, x2, y2, sure_ms)
        else:
            self._input_hareket(mod, x1, y1, x2, y2, sure_ms)

    def surukle(self, x1: int, y1: int, x2: int, y2: int, sure_ms: int = 1150):
        """
        Harita/üs kamerasını kaydırmak için uzun temaslı sürükleme uygular.
        Önce uzun basılı tutmadan anında kaymaya geçen motionevent ve swipe'ı dener;
        kamerayı gerçekten kaydıran yöntemi referans yama korelasyonuyla ölçüp kilitler.
        """
        etkin_sure = max(1050, int(sure_ms))
        if self._surukle_modu in ("motionevent", "swipe", "draganddrop"):
            try:
                self._surukle_tek_deneme(self._surukle_modu, x1, y1, x2, y2, etkin_sure)
                return
            except Exception:
                self._surukle_modu = None

        onceki = self.ekran_goruntusu_al(zorla=True)
        for mod in ("motionevent", "swipe", "draganddrop"):
            try:
                self._surukle_tek_deneme(mod, x1, y1, x2, y2, etkin_sure)
                time.sleep(0.28)
                sonraki = self.ekran_goruntusu_al(zorla=True)
                if self._kamera_kaydi_mi(onceki, sonraki):
                    self._surukle_modu = mod
                    return
                onceki = sonraki if sonraki is not None else onceki
            except Exception:
                continue

    def geri_tusu(self):
        res = subprocess.run(
            ["adb", "-s", self.hedef, "shell", "input", "keyevent", "4"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.onbellek_temizle(girdi_tetiklendi=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or "ADB geri tuşu komutu başarısız")

    def salla(self) -> bool:
        """
        Emülatör (QEMU/AVD) konsolu destekliyorsa ivmeölçer sallaması gönderir.
        Redroid/fiziksel cihazlarda donanım sensörü yoksa False döner.
        """
        for vektor in ("38:38:38", "-38:-38:38", "35:-35:35", "0:9.8:0"):
            try:
                res = subprocess.run(
                    ["adb", "-s", self.hedef, "emu", "sensor", "set", "acceleration", vektor],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
            except Exception:
                return False
            cikti = f"{res.stdout or ''} {res.stderr or ''}".lower()
            if res.returncode != 0 or "error" in cikti or "only works on emulator" in cikti or "unknown" in cikti:
                return False
            time.sleep(0.12)
        self.onbellek_temizle(girdi_tetiklendi=True)
        return True
