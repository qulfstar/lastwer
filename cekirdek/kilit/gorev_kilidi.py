import threading
import time


class GorevKilidi:
    """
    Thread-safe Mutex kilidi, duraklatma desteği ve deadlock koruması.
    Aynı anda yalnızca tek bir görev veya döngünün ADB ekranına müdahale etmesini sağlar.
    """

    def __init__(self, zaman_asimi_sn: float = 2.0):
        self._lock = threading.RLock()
        self._zaman_asimi = zaman_asimi_sn
        self._calisiyor = False
        self._duraklatildi = False
        self._aktif_gorev = None
        self._baslangic_ts = 0.0

    def al(self, gorev_adi: str) -> bool:
        kazanildi = self._lock.acquire(timeout=self._zaman_asimi)
        if not kazanildi:
            return False
        try:
            if self._calisiyor or self._aktif_gorev is not None:
                return False
            self._calisiyor = True
            self._duraklatildi = False
            self._aktif_gorev = gorev_adi
            self._baslangic_ts = time.time()
            return True
        finally:
            self._lock.release()

    def birak(self, gorev_adi: str = None):
        if not self._lock.acquire(timeout=self._zaman_asimi):
            return
        try:
            if gorev_adi is None or self._aktif_gorev == gorev_adi:
                self._calisiyor = False
                self._duraklatildi = False
                self._aktif_gorev = None
                self._baslangic_ts = 0.0
        finally:
            self._lock.release()

    def duraklat(self) -> bool:
        with self._lock:
            if not self._calisiyor:
                return False
            self._duraklatildi = True
            return True

    def devam_et(self) -> bool:
        with self._lock:
            if not self._calisiyor:
                return False
            self._duraklatildi = False
            return True

    def duraklatildi_mi(self) -> bool:
        with self._lock:
            return self._calisiyor and self._duraklatildi

    def durdur(self):
        with self._lock:
            self._calisiyor = False
            self._duraklatildi = False
            self._aktif_gorev = None

    def aktif_mi(self, beklenen_gorev: str = None) -> bool:
        while True:
            with self._lock:
                if not self._calisiyor:
                    return False
                if beklenen_gorev is not None and self._aktif_gorev != beklenen_gorev:
                    return False
                duraklat = self._duraklatildi
            if not duraklat:
                return True
            time.sleep(0.25)

    def durum_bilgisi(self) -> dict:
        with self._lock:
            return {
                "calisiyor": self._calisiyor,
                "duraklatildi": self._duraklatildi,
                "aktif_gorev": self._aktif_gorev,
                "sure_sn": round(time.time() - self._baslangic_ts, 1) if self._calisiyor else 0.0,
            }
