from cekirdek.navigasyon.ekran_algilayici import EkranDurumu
from gorevler.temel_gorev import TemelGorev


class BaglantiKoruma(TemelGorev):
    ad = "Bağlantı Koruma"

    def calistir(self):
        kare = self.adb.ekran_goruntusu_al(max_yas=0.5)
        if kare is None:
            return False
        durum = self.algilayici.engel_durumu_kontrol(kare)
        if durum == EkranDurumu.YUKLENIYOR:
            self.log("[BAĞLANTI] Oyun yükleniyor, bekleniyor...")
            self.bekle(2.5, 3.5)
            return True
        konum, eslesen = self.ocr.metin_bul(kare, ["Yeniden Bağlan", "Tekrar Dene", "Reconnect"], bolge="orta")
        if konum:
            self.log(f'[BAĞLANTI] Kopma algılandı ("{eslesen}"), yeniden bağlanılıyor...')
            self.girdi.dokun(konum[0], konum[1], "Yeniden Bağlan")
            self.bekle(10.0, 10.5)
            return True
        return False
