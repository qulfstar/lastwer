import logging
import os
import re
import threading
import time
from flask import Flask, Response, jsonify, request, send_file

from cekirdek.kilit.oncelik_kuyrugu import OncelikSeviyesi
from gorevler.gorev_yoneticisi import GOREV_ADLARI, GOREV_KATALOGU, ONERILEN_GOREVLER


def _guvenli_sablon_yolu(motor, sablon_adi: str):
    yol = motor.sablon.sablon_yolu_getir(sablon_adi)
    if not yol or not os.path.exists(yol):
        return None
    gercek_yol = os.path.realpath(yol)
    izinli_kokler = (
        os.path.realpath(motor.sablon.varliklar_dir),
        os.path.realpath(motor.sablon.eski_sablon_dir),
    )
    if any(gercek_yol.startswith(k + os.sep) for k in izinli_kokler):
        return gercek_yol
    return None


def web_uygulamasi_olustur(motor) -> Flask:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    html_yolu = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_panel.html")
    koordinat_html_yolu = os.path.join(os.path.dirname(os.path.abspath(__file__)), "koordinat_sayfasi.html")

    durum_cache = {"adb_bagli": False, "adb_hata": "", "ts": 0.0}

    def _arka_plan_hazirlik():
        threading.Thread(target=motor.ocr.motor_adi, daemon=True).start()

        def _adb_izle():
            while True:
                try:
                    ok = motor.adb.bagli_mi(otomatik_baglan=True)
                    durum_cache["adb_bagli"] = ok
                    durum_cache["adb_hata"] = motor.adb.son_hata
                    durum_cache["ts"] = time.time()
                except Exception as exc:
                    durum_cache["adb_bagli"] = False
                    durum_cache["adb_hata"] = str(exc)
                time.sleep(3.5)

        threading.Thread(target=_adb_izle, daemon=True).start()

    _arka_plan_hazirlik()

    @app.after_request
    def onbellek_kapat(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return response

    @app.get("/")
    def ana_sayfa():
        return send_file(html_yolu)

    @app.get("/koordinat")
    @app.get("/koordinatlar")
    def koordinat_sayfasi():
        return send_file(koordinat_html_yolu)

    @app.get("/api/durum")
    def durum():
        kilit_bilgi = motor.kilit.durum_bilgisi()
        istatistik = motor.oturum_suresi_guncelle()
        return jsonify({
            "calisiyor": kilit_bilgi["calisiyor"],
            "duraklatildi": kilit_bilgi["duraklatildi"],
            "aktif_gorev": kilit_bilgi["aktif_gorev"] or "",
            "sure_sn": kilit_bilgi["sure_sn"],
            "adb_bagli": durum_cache["adb_bagli"],
            "adb_hata": durum_cache["adb_hata"],
            "adb_hedefi": motor.adb.hedef,
            "ocr_motoru": motor.ocr.hazir_motor_adi(),
            "istatistikler": istatistik,
            "ozet": motor.durum_ozeti(),
            "gorev_katalogu": GOREV_KATALOGU,
            "onerilen_gorevler": ONERILEN_GOREVLER,
            "atlanan_gorevler": motor.atlanan_gorevler_listesi(),
            "ayarlar": motor.ayarlar,
            "cihaz_boyutu": {"w": motor.adb.cihaz_boyutu()[0], "h": motor.adb.cihaz_boyutu()[1]},
            "makro_adim_sayisi": motor.makro_adim_sayisi(),
            "gunlukler": motor.gunlukleri_al(),
        })

    @app.get("/api/ekran.png")
    def ekran_png():
        zorla = request.args.get("zorla") == "1"
        if not durum_cache["adb_bagli"] and not zorla:
            return Response(status=204)
        calisiyor = motor.kilit.durum_bilgisi().get("calisiyor", False)
        yavaslat = bool(motor.ayarlar.get("cihaz", {}).get("calisirken_ekran_yavaslat", True))
        max_yas = 1.8 if (calisiyor and yavaslat) else 0.45
        png = motor.adb.ekran_png_al(max_yas=max_yas, zorla=zorla)
        if not png:
            if zorla:
                return jsonify({"ok": False, "mesaj": motor.adb.son_hata or "Ekran görüntüsü alınamadı"}), 503
            return Response(status=204)
        durum_cache["adb_bagli"] = True
        durum_cache["adb_hata"] = ""
        return Response(png, mimetype="image/png")

    @app.post("/api/adb_baglan")
    def adb_baglan():
        veri = request.get_json(silent=True) or {}
        hedef = str(veri.get("hedef", "")).strip()
        if hedef:
            motor.adb.hedef_degistir(hedef)
            ayar = dict(motor.ayarlar)
            ayar.setdefault("cihaz", {})["adb_hedefi"] = hedef
            motor.ayarlari_kaydet(ayar)
        ok = motor.adb.baglan()
        durum_cache["adb_bagli"] = ok
        durum_cache["adb_hata"] = motor.adb.son_hata
        if ok:
            motor.log(f"[WEB] ADB bağlantısı başarılı: {motor.adb.hedef}")
        else:
            motor.log(f"[WEB] ADB bağlanamadı ({motor.adb.hedef}): {motor.adb.son_hata}")
        return jsonify({
            "ok": ok,
            "hedef": motor.adb.hedef,
            "hata": motor.adb.son_hata,
            "ocr_motoru": motor.ocr.hazir_motor_adi(),
        })

    @app.post("/api/ayarlar")
    def ayarlari_guncelle():
        veri = request.get_json(silent=True) or {}
        ayar = dict(motor.ayarlar)

        cihaz = ayar.setdefault("cihaz", {})
        if "adb_hedefi" in veri and str(veri["adb_hedefi"]).strip():
            hedef = str(veri["adb_hedefi"]).strip()
            cihaz["adb_hedefi"] = hedef
            motor.adb.hedef_degistir(hedef)
        if "calisirken_ekran_yavaslat" in veri:
            cihaz["calisirken_ekran_yavaslat"] = bool(veri["calisirken_ekran_yavaslat"])

        goru = ayar.setdefault("goru", {})
        if "varsayilan_esik" in veri:
            goru["varsayilan_esik"] = max(0.55, min(0.95, float(veri["varsayilan_esik"])))
        if "ocr_tercihi" in veri and str(veri["ocr_tercihi"]) in ("otomatik", "rapidocr", "easyocr"):
            goru["ocr_tercihi"] = str(veri["ocr_tercihi"])

        dongu = ayar.setdefault("dongu", {})
        if "varsayilan_mod" in veri:
            dongu["varsayilan_mod"] = str(veri["varsayilan_mod"])
        if "birlik_sayisi" in veri:
            dongu["birlik_sayisi"] = max(1, min(3, int(veri["birlik_sayisi"])))
        if "ralli_turu" in veri:
            dongu["ralli_turu"] = max(1, min(20, int(veri["ralli_turu"])))
        if "ittifak_savasi_turu" in veri:
            dongu["ittifak_savasi_turu"] = max(1, min(10, int(veri["ittifak_savasi_turu"])))
        if "dongu_arasi_bekleme_sn" in veri:
            dongu["dongu_arasi_bekleme_sn"] = max(10, min(600, int(veri["dongu_arasi_bekleme_sn"])))
        if "bosta_anlik_izleme" in veri:
            dongu["bosta_anlik_izleme"] = bool(veri["bosta_anlik_izleme"])
        if "enerji_esigi" in veri:
            dongu["enerji_esigi"] = max(0, min(120, int(veri["enerji_esigi"])))
        if "elmas_esigi" in veri:
            dongu["elmas_esigi"] = max(0, min(5000, int(veri["elmas_esigi"])))
        if "oturum_paket_siniri" in veri:
            dongu["oturum_paket_siniri"] = max(0, min(500, int(veri["oturum_paket_siniri"])))

        if "aktif_gorevler" in veri and isinstance(veri["aktif_gorevler"], list):
            temiz_gorevler = [str(k) for k in veri["aktif_gorevler"] if str(k) in GOREV_ADLARI]
            ayar["aktif_gorevler"] = temiz_gorevler

        zam = ayar.setdefault("zamanlayici", {})
        if "aranan_patron_aktif" in veri:
            zam["aranan_patron_aktif"] = bool(veri["aranan_patron_aktif"])
        if "aranan_patron_saatleri" in veri:
            ham = veri["aranan_patron_saatleri"]
            if isinstance(ham, str):
                parcalar = [s.strip() for s in ham.split(",") if re.match(r"^\d{2}:\d{2}$", s.strip())]
            elif isinstance(ham, list):
                parcalar = [str(s).strip() for s in ham if re.match(r"^\d{2}:\d{2}$", str(s).strip())]
            else:
                parcalar = []
            if parcalar:
                zam["aranan_patron_saatleri"] = parcalar

        kurallar = ayar.setdefault("kurallar", {})
        if "kamyon_hedef_kalite" in veri and isinstance(veri["kamyon_hedef_kalite"], list):
            kurallar["kamyon_hedef_kalite"] = veri["kamyon_hedef_kalite"]
        if "radar_vs_gunu_sakla" in veri:
            kurallar["radar_vs_gunu_sakla"] = bool(veri["radar_vs_gunu_sakla"])
        if "acil_kalkan_korumasi" in veri:
            kurallar["acil_kalkan_korumasi"] = bool(veri["acil_kalkan_korumasi"])
        if "acil_kalkan_otomatik_ac" in veri:
            kurallar["acil_kalkan_otomatik_ac"] = bool(veri["acil_kalkan_otomatik_ac"])
        if "hata_ekrani_kaydet" in veri:
            kurallar["hata_ekrani_kaydet"] = bool(veri["hata_ekrani_kaydet"])

        if "bildirim" in veri and isinstance(veri["bildirim"], dict):
            b_in = veri["bildirim"]
            bild = ayar.setdefault("bildirim", {})
            if "aktif" in b_in:
                bild["aktif"] = bool(b_in["aktif"])
            if "telegram_token" in b_in:
                bild["telegram_token"] = str(b_in["telegram_token"]).strip()
            if "telegram_chat_id" in b_in:
                bild["telegram_chat_id"] = str(b_in["telegram_chat_id"]).strip()
            if "webhook_url" in b_in:
                bild["webhook_url"] = str(b_in["webhook_url"]).strip()
            if "saldiri_uyarisi" in b_in:
                bild["saldiri_uyarisi"] = bool(b_in["saldiri_uyarisi"])
            if "hata_durumu" in b_in:
                bild["hata_durumu"] = bool(b_in["hata_durumu"])
            if "patron_ve_kazi" in b_in:
                bild["patron_ve_kazi"] = bool(b_in["patron_ve_kazi"])

        motor.ayarlari_kaydet(ayar)
        motor.log("[WEB] ayarlar.yaml güncellendi.")
        return jsonify({"ok": True, "ayarlar": motor.ayarlar})

    @app.post("/api/baslat")
    def baslat():
        if not motor.adb.bagli_mi():
            return jsonify({"ok": False, "mesaj": f"ADB cihazı bağlı değil: {motor.adb.son_hata}"}), 400
        if motor.kilit.duraklatildi_mi():
            motor.duraklat_veya_devam()
            return jsonify({"ok": True, "mesaj": "Bot devam ettirildi"})
        ok = motor.ana_dongu_baslat()
        return jsonify({"ok": ok, "mesaj": "Döngü başlatıldı" if ok else "Başka bir görev çalışıyor"})

    @app.post("/api/duraklat")
    def duraklat():
        if not motor.kilit.durum_bilgisi()["calisiyor"]:
            return jsonify({"ok": False, "mesaj": "Bot şu anda çalışmıyor"}), 400
        duraklatildi = motor.duraklat_veya_devam()
        return jsonify({
            "ok": True,
            "duraklatildi": duraklatildi,
            "mesaj": "Bot duraklatıldı" if duraklatildi else "Bot devam ettiriliyor",
        })

    @app.post("/api/durdur")
    def durdur():
        motor.durdur()
        return jsonify({"ok": True, "mesaj": "Bot durduruldu"})

    @app.post("/api/atla")
    def atla():
        ok, mesaj = motor.su_anki_isi_atla(30)
        return jsonify({"ok": ok, "mesaj": mesaj}), (200 if ok else 400)

    @app.post("/api/atla_kaldir")
    def atla_kaldir():
        veri = request.get_json(silent=True) or {}
        kod = str(veri.get("kod", "")).strip() or None
        motor.atlanan_gorev_kaldir(kod)
        return jsonify({"ok": True, "atlanan_gorevler": motor.atlanan_gorevler_listesi()})

    @app.post("/api/gunluk_temizle")
    def gunluk_temizle():
        motor.gunlukleri_temizle()
        return jsonify({"ok": True})

    @app.post("/api/bildirim_test")
    def bildirim_test():
        ok, mesaj = motor.bildirim_gonder("test", "Test bildirimi bağlantısı doğrulandı.", zorla=True)
        return jsonify({"ok": ok, "mesaj": mesaj}), (200 if ok else 400)

    @app.post("/api/gorev")
    def gorev():
        veri = request.get_json(silent=True) or {}
        kod = str(veri.get("kod", "")).strip()
        if not kod:
            return jsonify({"ok": False, "mesaj": "Görev kodu eksik"}), 400
        if not motor.adb.bagli_mi():
            return jsonify({"ok": False, "mesaj": f"ADB cihazı bağlı değil: {motor.adb.son_hata}"}), 400
        ok = motor.tek_gorev_baslat(kod, OncelikSeviyesi.YUKSEK)
        return jsonify({"ok": ok, "mesaj": f"'{GOREV_ADLARI.get(kod, kod)}' başlatıldı" if ok else "Başka bir görev çalışıyor"})

    @app.post("/api/bakim")
    def bakim():
        veri = request.get_json(silent=True) or {}
        islem = str(veri.get("islem", "")).strip()
        if islem == "hafiza_sifirla":
            motor.gorev_durumu_sifirla()
            return jsonify({"ok": True, "mesaj": "Günlük görev hafızası sıfırlandı."})

        if not motor.adb.bagli_mi():
            return jsonify({"ok": False, "mesaj": f"ADB cihazı bağlı değil: {motor.adb.son_hata}"}), 400

        if islem == "ana_ekran":
            ok = motor.pencere_temizle_ve_ana_ekran()
            return jsonify({"ok": ok, "mesaj": "Ana ekrana dönüş başlatıldı" if ok else "Başka bir görev çalışıyor"})
        if islem == "ekran_algila":
            durum_adi = motor.ekran_durumu_test()
            return jsonify({"ok": True, "durum": durum_adi, "mesaj": f"Ekran Durumu: {durum_adi}"})
        if islem == "ocr_test":
            tur = motor.ocr.motor_adi()
            if tur == "yok":
                return jsonify({"ok": False, "mesaj": "OCR motoru kurulu değil"}), 400
            kare = motor.adb.ekran_goruntusu_al(zorla=True)
            kutular = motor.ocr.kutulari_oku(kare, min_skor=0.30)
            ogeler = [{"x": x, "y": y, "metin": m, "skor": round(s, 2)} for x, y, m, s in kutular[:25]]
            return jsonify({"ok": True, "motor": tur, "ogeler": ogeler})

        return jsonify({"ok": False, "mesaj": "Geçersiz bakım işlemi"}), 400

    @app.post("/api/dokun")
    def dokun():
        veri = request.get_json(silent=True) or {}
        try:
            x, y = int(veri["x"]), int(veri["y"])
        except Exception:
            return jsonify({"ok": False, "mesaj": "Geçersiz koordinat"}), 400
        try:
            motor.girdi.dokun(x, y, "[WEB] Manuel Dokunma", sapma=False, koruma=False)
            return jsonify({"ok": True})
        except Exception as exc:
            return jsonify({"ok": False, "mesaj": str(exc)}), 500

    @app.post("/api/kaydir")
    def kaydir():
        veri = request.get_json(silent=True) or {}
        try:
            x1, y1 = int(veri["x1"]), int(veri["y1"])
            x2, y2 = int(veri["x2"]), int(veri["y2"])
            sure_ms = max(300, min(5000, int(veri.get("sure_ms", 700))))
        except Exception:
            return jsonify({"ok": False, "mesaj": "Geçersiz kaydırma koordinatı"}), 400
        try:
            motor.girdi.kaydir(x1, y1, x2, y2, sure_ms, "[WEB] Manuel Kaydırma")
            return jsonify({"ok": True})
        except Exception as exc:
            return jsonify({"ok": False, "mesaj": str(exc)}), 500

    @app.post("/api/geri_tusu")
    def geri_tusu():
        try:
            motor.girdi.geri_tusu("[WEB] Sistem Geri Tuşu")
            return jsonify({"ok": True})
        except Exception as exc:
            return jsonify({"ok": False, "mesaj": str(exc)}), 500

    @app.route("/api/koordinatlar", methods=["GET", "POST", "DELETE"])
    def koordinatlar():
        if request.method == "GET":
            return jsonify({"ok": True, "koordinatlar": motor.koordinatlari_oku()})
        if request.method == "POST":
            veri = request.get_json(silent=True) or {}
            try:
                kayit = motor.koordinat_ekle(veri)
                return jsonify({"ok": True, "kayit": kayit, "koordinatlar": motor.koordinatlari_oku()})
            except Exception as exc:
                return jsonify({"ok": False, "mesaj": str(exc)}), 400
        veri = request.get_json(silent=True) or {}
        kayit_id = str(veri.get("id", "")).strip()
        if kayit_id:
            silindi = motor.koordinat_sil(kayit_id)
            return jsonify({"ok": silindi, "koordinatlar": motor.koordinatlari_oku()})
        motor.koordinatlari_temizle()
        return jsonify({"ok": True, "koordinatlar": []})

    @app.post("/api/koordinatlar/makroya_aktar")
    def koordinatlar_makroya_aktar():
        veri = request.get_json(silent=True) or {}
        ustune_yaz = bool(veri.get("ustune_yaz", False))
        toplam = motor.koordinatlari_makroya_aktar(ustune_yaz=ustune_yaz)
        return jsonify({"ok": True, "makro_adim_sayisi": toplam, "mesaj": f"makro.json güncellendi ({toplam} adım)"})

    @app.get("/api/sablonlar")
    def sablonlar():
        return jsonify({"sablonlar": motor.sablon.tum_sablonlari_listele()})

    @app.get("/api/sablon_onizleme")
    def sablon_onizleme():
        ad = request.args.get("ad", "").strip()
        yol = _guvenli_sablon_yolu(motor, ad)
        if not yol:
            return Response(status=404)
        return send_file(yol, mimetype="image/png")

    @app.post("/api/sablon_kaydet")
    def sablon_kaydet():
        veri = request.get_json(silent=True) or {}
        ad = re.sub(r"[^a-zA-Z0-9_-]", "", str(veri.get("ad", "")).strip())
        if not ad:
            return jsonify({"ok": False, "mesaj": "Geçerli bir şablon adı girin"}), 400
        klasor = str(veri.get("klasor", "ui_ortak")).strip()
        if klasor not in ("ui_ortak", "us_ikonlari", "dunya_ikonlari", "etkinlikler"):
            klasor = "ui_ortak"
        try:
            x = int(veri.get("x", 360))
            y = int(veri.get("y", 640))
            w = max(20, min(400, int(veri.get("w", 90))))
            h = max(20, min(400, int(veri.get("h", 46))))
            bekle = float(veri.get("bekle", 1.0))
            makro_ekle = bool(veri.get("makro_ekle", False))
            dokun_sonra = bool(veri.get("dokun", False))
            yol = motor.sablon.kirp_ve_kaydet(motor.adb, ad, x, y, w, h, alt_klasor=klasor)
            mesaj = f"{yol} kaydedildi"
            adim_sayisi = motor.makro_adim_sayisi()
            if makro_ekle:
                adim_sayisi = motor.makro_adim_ekle(yol, bekle)
                mesaj += f" (makro.json Adım #{adim_sayisi})"
            if dokun_sonra:
                motor.girdi.dokun(x, y, f"[WEB] Şablon + Dokunma [{ad}]", sapma=False)
                mesaj += " · Tıklandı"
            motor.log(f"[WEB] {mesaj}")
            return jsonify({"ok": True, "yol": yol, "mesaj": mesaj, "makro_adim_sayisi": adim_sayisi})
        except Exception as exc:
            return jsonify({"ok": False, "mesaj": str(exc)}), 500

    @app.post("/api/sablon_sil")
    def sablon_sil():
        veri = request.get_json(silent=True) or {}
        ad = str(veri.get("ad", "")).strip()
        yol = _guvenli_sablon_yolu(motor, ad)
        if not yol:
            return jsonify({"ok": False, "mesaj": "Şablon bulunamadı"}), 404
        os.remove(yol)
        motor.log(f"[WEB] Şablon silindi: {ad}")
        return jsonify({"ok": True})

    @app.post("/api/sablon_test")
    def sablon_test():
        veri = request.get_json(silent=True) or {}
        ad = str(veri.get("ad", "")).strip()
        tikla = bool(veri.get("tikla", False))
        if not ad:
            return jsonify({"ok": False, "mesaj": "Şablon seçin"}), 400
        kare = motor.adb.ekran_goruntusu_al(zorla=True)
        konum, skor = motor.sablon.karede_bul(kare, ad, esik=0.65, coklu_olcek=True)
        if konum:
            if tikla:
                motor.girdi.dokun(konum[0], konum[1], f"[WEB] Şablon Test [{ad}]", sapma=False)
            return jsonify({
                "ok": True,
                "bulundu": True,
                "x": konum[0],
                "y": konum[1],
                "skor": int(skor * 100),
                "mesaj": f"Bulundu ({konum[0]}, {konum[1]}) - %{int(skor * 100)}",
            })
        return jsonify({
            "ok": True,
            "bulundu": False,
            "skor": int(skor * 100),
            "mesaj": f"Bulunamadı (En yüksek: %{int(skor * 100)})",
        })

    @app.post("/api/makro_sifirla")
    def makro_sifirla():
        motor.makroyu_sifirla()
        return jsonify({"ok": True, "makro_adim_sayisi": 0})

    return app


def web_sunucu_baslat(motor, host: str = "0.0.0.0", port: int = 5000, zamanlayici_baslat: bool = True):
    if zamanlayici_baslat:
        def _zamanlayici_dongu():
            while True:
                try:
                    motor.zamanlayici_adimi()
                except Exception:
                    pass
                time.sleep(25)

        threading.Thread(target=_zamanlayici_dongu, daemon=True).start()

    motor.log(f"Web paneli hazır: http://{host}:{port} (Hedef ADB: {motor.adb.hedef})")
    app = web_uygulamasi_olustur(motor)
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)
