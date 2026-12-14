from gorevler.temel_gorev import TemelGorev


class IttifakYardim(TemelGorev):
    ad = "İttifak Yardımı"

    def calistir(self):
        self.log("=== İttifak Yardımı Başlıyor ===")
        if self.akilli_tikla(sablonlar=["hizliyardim.png", "el_sikisma.png", "help_quick.png"], esik=0.76, sure_sn=0.0, coklu_olcek=True):
            self.bekle(1.0, 1.5)
            return True
        return False
