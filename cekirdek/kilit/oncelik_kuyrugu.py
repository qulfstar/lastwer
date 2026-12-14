from dataclasses import dataclass, field
from enum import IntEnum
import heapq
import threading
import time
from typing import Any, Callable, Optional


class OncelikSeviyesi(IntEnum):
    ACIL = 0      # Kalkan, bağlantı kopması, reklam kapatma
    YUKSEK = 1    # Anlık İttifak Kazısı, Ralli, Patron
    NORMAL = 2    # Günlük rutinler, kamyon, üs yönetimi


@dataclass(order=True)
class KuyrukGorevi:
    oncelik: int
    sira_no: int
    gorev_id: str = field(compare=False)
    calistirici: Callable[[], Any] = field(compare=False)
    olusturma_ts: float = field(default_factory=time.time, compare=False)


class OncelikKuyrugu:
    """Görevleri ACIL / YUKSEK / NORMAL önceliğine göre sıraya alır."""

    def __init__(self):
        self._lock = threading.Lock()
        self._heap = []
        self._sayac = 0

    def ekle(self, gorev_id: str, calistirici: Callable[[], Any], seviye: OncelikSeviyesi = OncelikSeviyesi.NORMAL):
        with self._lock:
            self._sayac += 1
            eleman = KuyrukGorevi(int(seviye), self._sayac, gorev_id, calistirici)
            heapq.heappush(self._heap, eleman)

    def siradakini_al(self) -> Optional[KuyrukGorevi]:
        with self._lock:
            if not self._heap:
                return None
            return heapq.heappop(self._heap)

    def temizle(self):
        with self._lock:
            self._heap.clear()

    def boyut(self) -> int:
        with self._lock:
            return len(self._heap)

    def bos_mu(self) -> bool:
        with self._lock:
            return len(self._heap) == 0
