import os
import re
import threading
import time
import cv2
from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QImage, QKeySequence, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QShortcut,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from cekirdek.kilit.oncelik_kuyrugu import OncelikSeviyesi


class ArayuzSinyalleri(QObject):
    log_geldi = pyqtSignal(str)
    durum_degisti = pyqtSignal(bool, str)
    istatistik_geldi = pyqtSignal(dict)
    adb_degisti = pyqtSignal(bool, str)
    ekran_hazir = pyqtSignal(QImage)
    ekran_hatasi = pyqtSignal(str)
    bildirim = pyqtSignal(str, bool)
    ocr_hazir = pyqtSignal(str, list)
    sablonlar_degisti = pyqtSignal()
    makro_sayisi_degisti = pyqtSignal(int)


class TelefonTuvali(QLabel):
    cihaza_tiklandi = pyqtSignal(int, int)

    def __init__(self):
        super().__init__("Ekran görüntüsü bekleniyor...")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(340, 580)
        self.setCursor(Qt.CrossHairCursor)
        self.setStyleSheet(
            "background-color: #080c13; border: 3px solid #202d40; border-radius: 8px; color: #94a3b8;"
        )
        self._kaynak_pixmap = None
        self._cihaz_w = 720
        self._cihaz_h = 1280

    def kare_guncelle(self, qimg: QImage):
        self._cihaz_w = qimg.width() or 720
        self._cihaz_h = qimg.height() or 1280
        self._kaynak_pixmap = QPixmap.fromImage(qimg)
        self._olcekli_ciz()

    def _olcekli_ciz(self):
        if self._kaynak_pixmap is None:
            return
        scaled = self._kaynak_pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._olcekli_ciz()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self._kaynak_pixmap is None:
            return
        pm = self.pixmap()
        if pm is None or pm.isNull():
            return
        ox = (self.width() - pm.width()) / 2.0
        oy = (self.height() - pm.height()) / 2.0
        rx = event.x() - ox
        ry = event.y() - oy
        if rx < 0 or ry < 0 or rx > pm.width() or ry > pm.height():
            return
        dx = int(round(rx * (self._cihaz_w / pm.width())))
        dy = int(round(ry * (self._cihaz_h / pm.height())))
        self.cihaza_tiklandi.emit(dx, dy)


class MasaustuPenceresi(QMainWindow):
    def __init__(self, motor):
        super().__init__()
        self.motor = motor
        self.sinyaller = ArayuzSinyalleri()
        self._ekran_mesgul = False

        self.motor.log_dinleyici = lambda m: self.sinyaller.log_geldi.emit(m)
        self.motor.durum_dinleyici = lambda r, t: self.sinyaller.durum_degisti.emit(r, t)
        self.motor.istatistik_dinleyici = lambda s: self.sinyaller.istatistik_geldi.emit(s)

        self.setWindowTitle("Last War Bot — Modüler Masaüstü Sürüm (PyQt5)")
        self.resize(1380, 880)

        self._tema_uygula()
        self._arayuz_kur()
        self._sinyalleri_bagla()
        self._baslangic_yukle()

        self.ekran_timer = QTimer(self)
        self.ekran_timer.timeout.connect(self._ekran_iste_async)
        self.ekran_timer.start(1800)

        self.adb_timer = QTimer(self)
        self.adb_timer.timeout.connect(self._adb_kontrol_async)
        self.adb_timer.start(4000)

        self.zamanlayici_timer = QTimer(self)
        self.zamanlayici_timer.timeout.connect(self.motor.zamanlayici_adimi)
        self.zamanlayici_timer.start(25000)

        QShortcut(QKeySequence("F12"), self, activated=self.motor.durdur)

        self._adb_kontrol_async()
        self._ekran_iste_async()
        self.motor.log("Modüler PyQt5 masaüstü paneli hazır.")
        if not self.motor.sablon.tum_sablonlari_listele():
            self.motor.log("[BİLGİ] varliklar/ klasörü boş. İsim yazıp ekrana 1 kez tıklayarak temel şablonları (carpi, geri_oku, buyutec) ekleyin.")

    def _tema_uygula(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #090d16;
                color: #e5edf7;
                font-family: 'Segoe UI', sans-serif;
                font-size: 12px;
            }
            QGroupBox {
                background-color: #131d2e;
                border: 1px solid #2a3a50;
                border-radius: 6px;
                margin-top: 10px;
                padding: 10px;
                font-weight: bold;
                color: #cbd5e1;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
                background-color: #0d1421;
                border: 1px solid #2a3a50;
                border-radius: 5px;
                padding: 5px 8px;
                color: #e5edf7;
                min-height: 24px;
            }
            QPushButton {
                background-color: #2f62a8;
                border: 1px solid rgba(255,255,255,0.08);
                border-radius: 5px;
                padding: 7px 9px;
                color: #ffffff;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #3a74c4; }
            QPushButton[role="success"] { background-color: #168849; }
            QPushButton[role="success"]:hover { background-color: #1ba157; }
            QPushButton[role="danger"] { background-color: #b52e36; }
            QPushButton[role="danger"]:hover { background-color: #cf3841; }
            QPushButton[role="warning"] { background-color: #b36f16; }
            QPushButton[role="warning"]:hover { background-color: #cc801b; }
            QPushButton[role="primary"] { background-color: #3478d4; }
            QPushButton[role="primary"]:hover { background-color: #4589e6; }
            QPlainTextEdit {
                background-color: #080c13;
                border: 1px solid #2a3a50;
                border-radius: 6px;
                color: #67d391;
                font-family: Consolas, monospace;
                font-size: 11px;
                padding: 6px;
            }
            QScrollArea { border: none; }
            """
        )

    def _btn(self, metin, role=None, tikla=None):
        b = QPushButton(metin)
        if role:
            b.setProperty("role", role)
        if tikla:
            b.clicked.connect(tikla)
        return b

    def _arayuz_kur(self):
        kok = QWidget()
        self.setCentralWidget(kok)
        ana = QVBoxLayout(kok)
        ana.setContentsMargins(12, 12, 12, 12)
        ana.setSpacing(10)

        # Üst Bar
        ust = QFrame()
        ust.setStyleSheet("background-color: #131d2e; border: 1px solid #2a3a50; border-radius: 8px;")
        ust_lay = QHBoxLayout(ust)
        ust_lay.setContentsMargins(14, 10, 14, 10)
        baslik = QLabel("LAST WAR BOT · Modüler Masaüstü Sürüm")
        baslik.setFont(QFont("Segoe UI", 13, QFont.Bold))
        ust_lay.addWidget(baslik)
        ust_lay.addStretch()

        ust_lay.addWidget(QLabel("ADB:"))
        self.inp_adb = QLineEdit(self.motor.adb.hedef)
        self.inp_adb.setFixedWidth(155)
        ust_lay.addWidget(self.inp_adb)
        ust_lay.addWidget(self._btn("Bağlan", "primary", self._adb_baglan))

        self.lbl_adb = QLabel("ADB kontrolü")
        self.lbl_adb.setStyleSheet("padding: 4px 10px; border: 1px solid #2a3a50; border-radius: 12px;")
        ust_lay.addWidget(self.lbl_adb)

        self.lbl_durum = QLabel("DURUYOR")
        self.lbl_durum.setStyleSheet("padding: 4px 10px; border: 1px solid #944149; color: #fca5a5; border-radius: 12px;")
        ust_lay.addWidget(self.lbl_durum)
        ana.addWidget(ust)

        # İstatistik Şeridi
        ist_lay = QHBoxLayout()
        self.ist_etiketleri = {}
        for anahtar, etiket in [
            ("oturum_suresi", "Oturum"),
            ("toplam_saldiri", "Toplam Saldırı"),
            ("saatlik", "Saatlik"),
            ("enerji_paketi", "Enerji Paket"),
            ("son_saldiri", "Son Saldırı"),
            ("enerji", "Enerji"),
        ]:
            kart = QFrame()
            kart.setStyleSheet(
                "background-color: #131d2e; border: 1px solid #2a3a50; border-top: 2px solid #3d668f; border-radius: 6px;"
            )
            kl = QVBoxLayout(kart)
            kl.setContentsMargins(8, 8, 8, 8)
            t = QLabel(etiket)
            t.setAlignment(Qt.AlignCenter)
            t.setStyleSheet("color: #94a3b8; font-size: 11px; border: none;")
            v = QLabel(str(self.motor.istatistikler[anahtar]))
            v.setAlignment(Qt.AlignCenter)
            v.setStyleSheet("color: #67a8ef; font-family: Consolas, monospace; font-size: 16px; font-weight: bold; border: none;")
            kl.addWidget(t)
            kl.addWidget(v)
            ist_lay.addWidget(kart)
            self.ist_etiketleri[anahtar] = v
        ana.addLayout(ist_lay)

        # 3 Kolonlu Gövde
        govde = QHBoxLayout()
        govde.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(360)
        sol_kap = QWidget()
        sol = QVBoxLayout(sol_kap)
        sol.setContentsMargins(0, 0, 6, 0)

        # Ana Kontrol
        grp_k = QGroupBox("Ana Kontrol")
        hk = QHBoxLayout(grp_k)
        hk.addWidget(self._btn("Döngüyü Başlat", "success", self._dongu_baslat))
        hk.addWidget(self._btn("Durdur (F12)", "danger", self.motor.durdur))
        sol.addWidget(grp_k)

        # Ayarlar (ayarlar.yaml ile senkron)
        grp_a = QGroupBox("Ayarlar ve Kurallar (ayarlar.yaml)")
        va = QVBoxLayout(grp_a)
        va.addWidget(QLabel("Sürekli Döngü Modu"))
        self.cmb_mod = QComboBox()
        self.cmb_mod.addItems([
            "Tam Akıllı Döngü",
            "Kıyamet Eliti",
            "İttifak Yardım & Kazı",
            "Zombi İstilası",
            "Özel Makro (makro.json)",
        ])
        va.addWidget(self.cmb_mod)

        ga = QGridLayout()
        ga.addWidget(QLabel("Birlik (1-3)"), 0, 0)
        ga.addWidget(QLabel("Ralli Turu"), 0, 1)
        self.spn_birlik = QSpinBox()
        self.spn_birlik.setRange(1, 3)
        self.spn_tur = QSpinBox()
        self.spn_tur.setRange(1, 20)
        ga.addWidget(self.spn_birlik, 1, 0)
        ga.addWidget(self.spn_tur, 1, 1)

        ga.addWidget(QLabel("Döngü Bekleme (sn)"), 2, 0)
        ga.addWidget(QLabel("Kamyon Hedefi"), 2, 1)
        self.spn_dongu_bekle = QSpinBox()
        self.spn_dongu_bekle.setRange(10, 600)
        self.cmb_kamyon = QComboBox()
        self.cmb_kamyon.addItems(["UR + SSR", "Sadece UR"])
        ga.addWidget(self.spn_dongu_bekle, 3, 0)
        ga.addWidget(self.cmb_kamyon, 3, 1)
        va.addLayout(ga)

        self.chk_radar_vs = QCheckBox("Radar kırmızı noktayı VS gününe sakla")
        self.chk_anlik_izle = QCheckBox("Boşta anlık kazı / yardım izle (4 sn)")
        self.chk_ekran_yavaslat = QCheckBox("Çalışırken canlı ekranı yavaşlat (CPU)")
        self.chk_kalkan_oto = QCheckBox("Saldırıda otomatik kalkan aç")
        self.chk_hata_kaydet = QCheckBox("Hata ekran görüntüsü kaydet")
        for chk in (
            self.chk_radar_vs,
            self.chk_anlik_izle,
            self.chk_ekran_yavaslat,
            self.chk_kalkan_oto,
            self.chk_hata_kaydet,
        ):
            va.addWidget(chk)

        va.addWidget(self._btn("Ayarları Kaydet", "primary", self._ayarlari_kaydet_ui))
        sol.addWidget(grp_a)

        # Modüler Akıllı Görevler
        grp_g = QGroupBox("Modüler Görevler (Şablon + OCR)")
        vg = QVBoxLayout(grp_g)
        gg = QGridLayout()
        gorev_butonlari = [
            ("Tam İttifak", "ittifak", "success"),
            ("İttifak Hediye", "ittifak_hediye", None),
            ("İttifak Yardım", "ittifak_yardim", None),
            ("İttifak Tekno.", "ittifak_teknoloji", None),
            ("İttifak Kazısı", "ittifak_kazi", None),
            ("Gizli Görev", "gizli", None),
            ("Kıyamet Ralli", "kiyamet", "warning"),
            ("Ralli Katılım", "ralli", None),
            ("Aranan Patron", "patron", None),
            ("Ticaret Kamyon", "kamyon", None),
            ("Radar (VS)", "radar", None),
            ("VIP Sandık", "vip", None),
            ("Üs Kaynak", "kaynak", None),
            ("Asker Eğit", "asker", None),
            ("Hastane İyileştir", "hastane", None),
            ("Araştırma Merk.", "arastirma", None),
            ("İttifak Savaşı", "ittifak_savasi", None),
            ("Zombi İstilası", "zombi_istilasi", None),
        ]
        for idx, (etiket, kod, role) in enumerate(gorev_butonlari):
            gg.addWidget(
                self._btn(etiket, role, lambda _, k=kod: self._tek_gorev(k)),
                idx // 2,
                idx % 2,
            )
        vg.addLayout(gg)
        vg.addWidget(self._btn("Silah Yarışı / VS Kontrolü", None, lambda: self._tek_gorev("silah_yarisi")))
        vg.addWidget(self._btn("Tüm Günlük Akıllı Rutini Çalıştır", "primary", lambda: self._tek_gorev("hepsi")))
        self.chk_patron = QCheckBox("Aranan Patron Oto (06:00, 14:00, 22:00)")
        self.chk_patron.toggled.connect(self._patron_oto_degisti)
        vg.addWidget(self.chk_patron)
        sol.addWidget(grp_g)

        # Bakım ve Teşhis
        grp_b = QGroupBox("Bakım ve Teşhis")
        gb = QGridLayout(grp_b)
        gb.addWidget(self._btn("Ana Üsse Dön", "warning", self._ana_ekrana_don), 0, 0)
        gb.addWidget(self._btn("Ekran Algıla", None, self._ekran_algila_async), 0, 1)
        gb.addWidget(self._btn("OCR Tara", None, self._ocr_test_async), 1, 0)
        gb.addWidget(self._btn("Hafıza Sıfırla", "danger", self.motor.gorev_durumu_sifirla), 1, 1)
        sol.addWidget(grp_b)

        # Görsel Şablon Yönetimi + Özel makro.json
        grp_s = QGroupBox("Görsel Şablon & Özel Sıra (varliklar/)")
        vs = QVBoxLayout(grp_s)
        ipucu = QLabel("İsim yazıp ekrana 1 kez tıklayın, ilgili klasöre otomatik kırpar.")
        ipucu.setWordWrap(True)
        ipucu.setStyleSheet("color: #94a3b8; font-size: 11px;")
        vs.addWidget(ipucu)

        self.cmb_klasor = QComboBox()
        self.cmb_klasor.addItems(["ui_ortak", "us_ikonlari", "dunya_ikonlari", "etkinlikler"])
        vs.addWidget(self.cmb_klasor)

        self.inp_sablon_adi = QLineEdit()
        self.inp_sablon_adi.setPlaceholderText("Şablon adı (ör. carpi, saldir)")
        vs.addWidget(self.inp_sablon_adi)

        gs = QGridLayout()
        gs.addWidget(QLabel("X"), 0, 0)
        gs.addWidget(QLabel("Y"), 0, 1)
        self.spn_x = QSpinBox()
        self.spn_x.setRange(0, 3000)
        self.spn_x.setValue(360)
        self.spn_y = QSpinBox()
        self.spn_y.setRange(0, 3000)
        self.spn_y.setValue(640)
        gs.addWidget(self.spn_x, 1, 0)
        gs.addWidget(self.spn_y, 1, 1)
        gs.addWidget(QLabel("Genişlik"), 2, 0)
        gs.addWidget(QLabel("Yükseklik"), 2, 1)
        self.spn_w = QSpinBox()
        self.spn_w.setRange(20, 400)
        self.spn_w.setValue(90)
        self.spn_h = QSpinBox()
        self.spn_h.setRange(20, 400)
        self.spn_h.setValue(46)
        gs.addWidget(self.spn_w, 3, 0)
        gs.addWidget(self.spn_h, 3, 1)
        vs.addLayout(gs)

        vs.addWidget(QLabel("Adım Bekleme (sn)"))
        self.spn_bekle = QDoubleSpinBox()
        self.spn_bekle.setRange(0.0, 60.0)
        self.spn_bekle.setSingleStep(0.5)
        self.spn_bekle.setValue(1.0)
        vs.addWidget(self.spn_bekle)

        self.chk_makro_ekle = QCheckBox("Otomatik makro.json'a adım olarak ekle")
        self.chk_makro_ekle.setChecked(False)
        vs.addWidget(self.chk_makro_ekle)
        vs.addWidget(self._btn("Ekrandan Kırp ve Kaydet", "success", self._sablon_kaydet))

        vs.addWidget(QLabel("Kayıtlı Şablonlar"))
        self.cmb_sablon = QComboBox()
        self.cmb_sablon.currentTextChanged.connect(self._sablon_onizleme_guncelle)
        vs.addWidget(self.cmb_sablon)

        r_prev = QHBoxLayout()
        self.lbl_onizleme = QLabel("Önizleme yok")
        self.lbl_onizleme.setFixedHeight(44)
        self.lbl_onizleme.setAlignment(Qt.AlignCenter)
        self.lbl_onizleme.setStyleSheet("background-color: #080c13; border: 1px solid #2a3a50;")
        r_prev.addWidget(self.lbl_onizleme, 1)
        r_prev.addWidget(self._btn("Sil", "danger", self._sablon_sil))
        vs.addLayout(r_prev)

        r_test = QHBoxLayout()
        r_test.addWidget(self._btn("Ekranda Bul", None, lambda: self._sablon_test(False)))
        r_test.addWidget(self._btn("Bul ve Tıkla", "warning", lambda: self._sablon_test(True)))
        vs.addLayout(r_test)

        self.lbl_makro_sayisi = QLabel("makro.json: 0 adım")
        self.lbl_makro_sayisi.setStyleSheet("color: #94a3b8; margin-top: 4px;")
        vs.addWidget(self.lbl_makro_sayisi)
        rj1 = QHBoxLayout()
        rj1.addWidget(self._btn("makro.json Çalıştır", None, lambda: self._tek_gorev("ozel_makro")))
        rj1.addWidget(self._btn("Sıfırla", "danger", self._makro_sifirla))
        vs.addLayout(rj1)
        sol.addWidget(grp_s)

        sol.addStretch()
        scroll.setWidget(sol_kap)
        govde.addWidget(scroll)

        # Orta Canlı Ekran
        orta = QGroupBox("Canlı Oyun Ekranı")
        vo = QVBoxLayout(orta)
        ho = QHBoxLayout()
        ho.addWidget(QLabel("Tıkla: Dokun · Şablon adı doluysa 1-tık kırp"))
        ho.addStretch()
        ho.addWidget(self._btn("Ekranı Yenile", "primary", self._ekran_iste_async))
        vo.addLayout(ho)
        self.tuval = TelefonTuvali()
        self.tuval.cihaza_tiklandi.connect(self._tuval_tiklandi)
        vo.addWidget(self.tuval, 1)
        govde.addWidget(orta, 1)

        # Sağ Günlük
        sag = QGroupBox("Canlı Bot Günlüğü (veri/gunlukler/bot.log)")
        vsag = QVBoxLayout(sag)
        self.txt_gunluk = QPlainTextEdit()
        self.txt_gunluk.setReadOnly(True)
        vsag.addWidget(self.txt_gunluk)
        govde.addWidget(sag, 1)

        ana.addLayout(govde, 1)

    def _sinyalleri_bagla(self):
        self.sinyaller.log_geldi.connect(self._gunluk_ekle)
        self.sinyaller.durum_degisti.connect(self._durum_guncelle)
        self.sinyaller.istatistik_geldi.connect(self._istatistik_guncelle)
        self.sinyaller.adb_degisti.connect(self._adb_guncelle)
        self.sinyaller.ekran_hazir.connect(self.tuval.kare_guncelle)
        self.sinyaller.ekran_hatasi.connect(lambda m: self.tuval.setText(m))
        self.sinyaller.bildirim.connect(lambda m, h: self.statusBar().showMessage(("HATA: " if h else "") + m, 4000))
        self.sinyaller.ocr_hazir.connect(self._ocr_penceresi_goster)
        self.sinyaller.sablonlar_degisti.connect(self._sablon_listesi_yenile)
        self.sinyaller.makro_sayisi_degisti.connect(lambda n: self.lbl_makro_sayisi.setText(f"makro.json: {n} adım"))

    def _baslangic_yukle(self):
        cihaz = self.motor.ayarlar.get("cihaz", {})
        dongu = self.motor.ayarlar.get("dongu", {})
        kurallar = self.motor.ayarlar.get("kurallar", {})
        zam = self.motor.ayarlar.get("zamanlayici", {})

        idx = self.cmb_mod.findText(dongu.get("varsayilan_mod", "Tam Akıllı Döngü"))
        if idx >= 0:
            self.cmb_mod.setCurrentIndex(idx)
        self.spn_birlik.setValue(int(dongu.get("birlik_sayisi", 1)))
        self.spn_tur.setValue(int(dongu.get("ralli_turu", 2)))
        self.spn_dongu_bekle.setValue(int(dongu.get("dongu_arasi_bekleme_sn", 60)))

        kaliteler = kurallar.get("kamyon_hedef_kalite", ["UR", "SSR"])
        self.cmb_kamyon.setCurrentIndex(1 if kaliteler == ["UR"] else 0)

        self.chk_radar_vs.setChecked(bool(kurallar.get("radar_vs_gunu_sakla", True)))
        self.chk_anlik_izle.setChecked(bool(dongu.get("bosta_anlik_izleme", True)))
        self.chk_ekran_yavaslat.setChecked(bool(cihaz.get("calisirken_ekran_yavaslat", True)))
        self.chk_kalkan_oto.setChecked(bool(kurallar.get("acil_kalkan_otomatik_ac", False)))
        self.chk_hata_kaydet.setChecked(bool(kurallar.get("hata_ekrani_kaydet", True)))
        self.chk_patron.setChecked(bool(zam.get("aranan_patron_aktif", False)))

        self._sablon_listesi_yenile()
        self.sinyaller.makro_sayisi_degisti.emit(self.motor.makro_adim_sayisi())

    def _gunluk_ekle(self, satir: str):
        mevcut = self.txt_gunluk.toPlainText()
        satirlar = [satir] + (mevcut.splitlines()[:140] if mevcut else [])
        self.txt_gunluk.setPlainText("\n".join(satirlar))

    def _durum_guncelle(self, calisiyor: bool, gorev: str):
        self.lbl_durum.setText(f"ÇALIŞIYOR ({gorev})" if calisiyor and gorev else ("ÇALIŞIYOR" if calisiyor else "DURUYOR"))
        stil = (
            "padding: 4px 10px; border: 1px solid #267c48; color: #86efac; border-radius: 12px;"
            if calisiyor
            else "padding: 4px 10px; border: 1px solid #944149; color: #fca5a5; border-radius: 12px;"
        )
        self.lbl_durum.setStyleSheet(stil)
        yavaslat = self.chk_ekran_yavaslat.isChecked()
        yeni_aralik = 5000 if (calisiyor and yavaslat) else 1800
        if self.ekran_timer.interval() != yeni_aralik:
            self.ekran_timer.setInterval(yeni_aralik)

    def _istatistik_guncelle(self, veri: dict):
        for k, lbl in self.ist_etiketleri.items():
            if k in veri:
                lbl.setText(str(veri[k]))

    def _adb_guncelle(self, ok: bool, ocr_adi: str):
        tag = f" · OCR: {ocr_adi}" if ocr_adi != "yok" else ""
        self.lbl_adb.setText(("ADB bağlandı" if ok else "ADB bağlantısı yok") + tag)
        stil = (
            "padding: 4px 10px; border: 1px solid #267c48; color: #86efac; border-radius: 12px;"
            if ok
            else "padding: 4px 10px; border: 1px solid #944149; color: #fca5a5; border-radius: 12px;"
        )
        self.lbl_adb.setStyleSheet(stil)

    def _adb_baglan(self):
        hedef = self.inp_adb.text().strip()
        if not hedef:
            return
        self.motor.adb.hedef_degistir(hedef)
        self._ayarlari_kaydet_ui()

        def _do():
            ok = self.motor.adb.baglan()
            self.sinyaller.adb_degisti.emit(ok, self.motor.ocr.motor_adi())
            self.motor.log(f"ADB bağlantı ({hedef}): {'Başarılı' if ok else 'Başarısız'}")
            if ok:
                self._ekran_iste_async()

        threading.Thread(target=_do, daemon=True).start()

    def _adb_kontrol_async(self):
        def _do():
            ok = self.motor.adb.bagli_mi()
            self.sinyaller.adb_degisti.emit(ok, self.motor.ocr.motor_adi())

        threading.Thread(target=_do, daemon=True).start()

    def _ekran_iste_async(self):
        if self._ekran_mesgul:
            return
        self._ekran_mesgul = True

        def _do():
            try:
                calisiyor = self.motor.kilit.durum_bilgisi().get("calisiyor", False)
                yavaslat = bool(self.motor.ayarlar.get("cihaz", {}).get("calisirken_ekran_yavaslat", True))
                max_yas = 1.8 if (calisiyor and yavaslat) else 0.45
                kare = self.motor.adb.ekran_goruntusu_al(max_yas=max_yas)
                if kare is None:
                    self.sinyaller.ekran_hatasi.emit("Ekran görüntüsü alınamıyor")
                    return
                rgb = cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb.shape
                qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
                self.sinyaller.ekran_hazir.emit(qimg)
            except Exception as exc:
                self.sinyaller.ekran_hatasi.emit(f"Hata: {exc}")
            finally:
                self._ekran_mesgul = False

        threading.Thread(target=_do, daemon=True).start()

    def _ayarlari_kaydet_ui(self):
        ayar = dict(self.motor.ayarlar)
        cihaz = ayar.setdefault("cihaz", {})
        cihaz["adb_hedefi"] = self.inp_adb.text().strip() or self.motor.adb.hedef
        cihaz["calisirken_ekran_yavaslat"] = bool(self.chk_ekran_yavaslat.isChecked())

        dongu = ayar.setdefault("dongu", {})
        dongu["varsayilan_mod"] = self.cmb_mod.currentText()
        dongu["birlik_sayisi"] = int(self.spn_birlik.value())
        dongu["ralli_turu"] = int(self.spn_tur.value())
        dongu["dongu_arasi_bekleme_sn"] = int(self.spn_dongu_bekle.value())
        dongu["bosta_anlik_izleme"] = bool(self.chk_anlik_izle.isChecked())

        kurallar = ayar.setdefault("kurallar", {})
        kurallar["kamyon_hedef_kalite"] = ["UR"] if self.cmb_kamyon.currentIndex() == 1 else ["UR", "SSR"]
        kurallar["radar_vs_gunu_sakla"] = bool(self.chk_radar_vs.isChecked())
        kurallar["acil_kalkan_otomatik_ac"] = bool(self.chk_kalkan_oto.isChecked())
        kurallar["hata_ekrani_kaydet"] = bool(self.chk_hata_kaydet.isChecked())

        self.motor.ayarlari_kaydet(ayar)
        self.motor.log("ayarlar.yaml güncellendi.")
        self.sinyaller.bildirim.emit("Ayarlar kaydedildi", False)

    def _patron_oto_degisti(self, aktif: bool):
        ayar = dict(self.motor.ayarlar)
        ayar.setdefault("zamanlayici", {})["aranan_patron_aktif"] = bool(aktif)
        self.motor.ayarlari_kaydet(ayar)
        self.motor.log(f"Aranan Patron Zamanlayıcı: {'Aktif' if aktif else 'Kapalı'}")

    def _dongu_baslat(self):
        if not self.motor.adb.bagli_mi():
            self.sinyaller.bildirim.emit("ADB cihazı bağlı değil", True)
            return
        self._ayarlari_kaydet_ui()
        if not self.motor.ana_dongu_baslat():
            self.sinyaller.bildirim.emit("Şu anda başka bir görev çalışıyor", True)

    def _tek_gorev(self, kod: str):
        if not self.motor.adb.bagli_mi():
            self.sinyaller.bildirim.emit("ADB cihazı bağlı değil", True)
            return
        self._ayarlari_kaydet_ui()
        if not self.motor.tek_gorev_baslat(kod, OncelikSeviyesi.YUKSEK):
            self.sinyaller.bildirim.emit("Şu anda başka bir görev çalışıyor", True)

    def _ana_ekrana_don(self):
        if not self.motor.adb.bagli_mi():
            self.sinyaller.bildirim.emit("ADB cihazı bağlı değil", True)
            return
        if not self.motor.pencere_temizle_ve_ana_ekran():
            self.sinyaller.bildirim.emit("Şu anda başka bir görev çalışıyor", True)

    def _ekran_algila_async(self):
        if not self.motor.adb.bagli_mi():
            self.sinyaller.bildirim.emit("ADB cihazı bağlı değil", True)
            return

        def _do():
            durum = self.motor.ekran_durumu_test()
            self.sinyaller.bildirim.emit(f"Ekran Durumu: {durum}", False)

        threading.Thread(target=_do, daemon=True).start()

    def _makro_sifirla(self):
        self.motor.makroyu_sifirla()
        self.sinyaller.makro_sayisi_degisti.emit(0)

    def _ocr_test_async(self):
        if not self.motor.adb.bagli_mi():
            self.sinyaller.bildirim.emit("ADB cihazı bağlı değil", True)
            return
        tur = self.motor.ocr.motor_adi()
        if tur == "yok":
            self.sinyaller.bildirim.emit("OCR motoru kurulu değil", True)
            return

        def _do():
            kare = self.motor.adb.ekran_goruntusu_al(zorla=True)
            kutular = self.motor.ocr.kutulari_oku(kare, min_skor=0.50)
            ogeler = [{"x": x, "y": y, "metin": m, "skor": s} for x, y, m, s in kutular]
            self.sinyaller.ocr_hazir.emit(tur, ogeler)

        threading.Thread(target=_do, daemon=True).start()

    def _ocr_penceresi_goster(self, motor_adi: str, ogeler: list):
        if not ogeler:
            QMessageBox.information(self, "OCR Tarama", f"({motor_adi}) Ekranda metin bulunamadı.")
            return
        metin = "\n".join([f"[{i['x']}, {i['y']}] (%{int(i['skor'] * 100)}) {i['metin']}" for i in ogeler[:25]])
        QMessageBox.information(self, f"OCR Tarama ({motor_adi} - {len(ogeler)} metin)", metin)

    def _tuval_tiklandi(self, x: int, y: int):
        self.spn_x.setValue(x)
        self.spn_y.setValue(y)
        if self.inp_sablon_adi.text().strip():
            self._sablon_kaydet()
            return

        def _do():
            try:
                self.motor.girdi.dokun(x, y, "Manuel Dokunma", sapma=False)
                time.sleep(0.55)
                self._ekran_iste_async()
            except Exception as exc:
                self.sinyaller.bildirim.emit(str(exc), True)

        threading.Thread(target=_do, daemon=True).start()

    def _sablon_kaydet(self):
        ad = re.sub(r"[^a-zA-Z0-9_-]", "", self.inp_sablon_adi.text().strip())
        if not ad:
            self.sinyaller.bildirim.emit("Geçerli bir şablon adı girin", True)
            return
        klasor = self.cmb_klasor.currentText()
        x, y = int(self.spn_x.value()), int(self.spn_y.value())
        w, h = int(self.spn_w.value()), int(self.spn_h.value())
        bekle = float(self.spn_bekle.value())
        makro_ekle = self.chk_makro_ekle.isChecked()
        self.inp_sablon_adi.clear()

        def _do():
            try:
                yol = self.motor.sablon.kirp_ve_kaydet(self.motor.adb, ad, x, y, w, h, alt_klasor=klasor)
                mesaj = f"{yol} kaydedildi"
                if makro_ekle:
                    sayi = self.motor.makro_adim_ekle(yol, bekle)
                    mesaj += f" (makro.json Adım #{sayi})"
                    self.sinyaller.makro_sayisi_degisti.emit(sayi)
                self.motor.log(mesaj)
                self.sinyaller.bildirim.emit(mesaj, False)
                self.sinyaller.sablonlar_degisti.emit()
            except Exception as exc:
                self.sinyaller.bildirim.emit(str(exc), True)

        threading.Thread(target=_do, daemon=True).start()

    def _sablon_listesi_yenile(self):
        secili = self.cmb_sablon.currentText()
        sablonlar = self.motor.sablon.tum_sablonlari_listele()
        self.cmb_sablon.blockSignals(True)
        self.cmb_sablon.clear()
        self.cmb_sablon.addItem("-- Şablon seçin --")
        self.cmb_sablon.addItems(sablonlar)
        if secili in sablonlar:
            self.cmb_sablon.setCurrentText(secili)
        self.cmb_sablon.blockSignals(False)
        self._sablon_onizleme_guncelle(self.cmb_sablon.currentText())

    def _sablon_onizleme_guncelle(self, ad: str):
        if not ad or ad.startswith("--"):
            self.lbl_onizleme.setPixmap(QPixmap())
            self.lbl_onizleme.setText("Önizleme yok")
            return
        yol = self.motor.sablon.sablon_yolu_getir(ad)
        if yol and os.path.exists(yol):
            pm = QPixmap(yol).scaled(120, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.lbl_onizleme.setPixmap(pm)

    def _sablon_sil(self):
        ad = self.cmb_sablon.currentText()
        if not ad or ad.startswith("--"):
            return
        yol = self.motor.sablon.sablon_yolu_getir(ad)
        if yol and os.path.exists(yol):
            os.remove(yol)
            self.motor.log(f"Şablon silindi: {ad}")
            self._sablon_listesi_yenile()

    def _sablon_test(self, tikla: bool):
        ad = self.cmb_sablon.currentText()
        if not ad or ad.startswith("--"):
            self.sinyaller.bildirim.emit("Önce bir şablon seçin", True)
            return

        def _do():
            kare = self.motor.adb.ekran_goruntusu_al(zorla=True)
            konum, skor = self.motor.sablon.karede_bul(kare, ad, esik=0.65, coklu_olcek=True)
            if konum:
                if tikla:
                    self.motor.girdi.dokun(konum[0], konum[1], f"Şablon Test [{ad}]", sapma=False)
                    time.sleep(0.55)
                    self._ekran_iste_async()
                self.sinyaller.bildirim.emit(f"Bulundu ({konum[0]}, {konum[1]}) - %{int(skor * 100)}", False)
            else:
                self.sinyaller.bildirim.emit(f"Bulunamadı (En yüksek: %{int(skor * 100)})", True)

        threading.Thread(target=_do, daemon=True).start()
