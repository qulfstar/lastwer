from gorevler.temel_gorev import TemelGorev


class PencereKapatma(TemelGorev):
    ad = "Pop-up Kapatma"

    def calistir(self, max_deneme: int = 2):
        kapandi = 0
        for _ in range(max_deneme):
            if not self.aktif_mi():
                break
            kare = self.adb.ekran_goruntusu_al(zorla=True)
            konum, etiket = self.karede_akilli_bul(
                kare, sablonlar=["carpi.png", "x.png", "geri_oku.png"], esik=0.78
            )
            if not konum:
                break
            self.girdi.dokun(konum[0], konum[1], f"{etiket} Pencere Kapat")
            kapandi += 1
            self.bekle(10.0, 10.5)
        return kapandi > 0
