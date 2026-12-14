import json
import os
import threading
import time
import urllib.request
import yaml

from cekirdek.cihaz.adb_istemci import AdbIstemci
from cekirdek.cihaz.insansi_girdi import InsansiGirdi
from cekirdek.goru.ocr_okuyucu import OcrOkuyucu
from cekirdek.goru.renk_algilayici import RenkAlgilayici
from cekirdek.goru.sablon_eslestirici import SablonEslestirici
from cekirdek.envanter_yardimcisi import EnvanterYardimcisi
from cekirdek.kilit.gorev_kilidi import GorevKilidi
from cekirdek.kilit.oncelik_kuyrugu import OncelikKuyrugu, OncelikSeviyesi
from cekirdek.navigasyon.arayuz_sifirlama import ArayuzSifirlama
from cekirdek.navigasyon.ekran_algilayici import EkranAlgilayici
from gorevler.gorev_yoneticisi import GOREV_ADLARI, GorevYoneticisi


class BotMotoru:
    """
    Tüm çekirdek bileşenleri, ayarlar.yaml yapılandırmasını, öncelik kuyruğunu,
    zamanlayıcıyı, boşta anlık izlemeyi, duraklatma/atlama kontrolünü ve görev yöneticisini birleştirir.
    """

    def __init__(self, kok_dizin: str, log_dinleyici=None, durum_dinleyici=None, istatistik_dinleyici=None):
        self.kok_dizin = kok_dizin
        self.ayarlar_yolu = os.path.join(kok_dizin, "ayarlar.yaml")
        self.makro_yolu = os.path.join(kok_dizin, "makro.json")
        self.koordinat_yolu = os.path.join(kok_dizin, "veri", "kayitli_koordinatlar.json")
        self.gunluk_dir = os.path.join(kok_dizin, "veri", "gunlukler")
        os.makedirs(self.gunluk_dir, exist_ok=True)
        self.gunluk_dosyasi = os.path.join(self.gunluk_dir, "bot.log")

        self.log_dinleyici = log_dinleyici
        self.durum_dinleyici = durum_dinleyici
        self.istatistik_dinleyici = istatistik_dinleyici

        self.ayarlar = self.ayarlari_yukle()
        cihaz_cfg = self.ayarlar.get("cihaz", {})
        goru_cfg = self.ayarlar.get("goru", {})
        girdi_cfg = self.ayarlar.get("insansi_girdi", {})

        self.kilit = GorevKilidi()
        self.kuyruk = OncelikKuyrugu()
        self.adb = AdbIstemci(
            hedef=os.getenv("ADB_TARGET", cihaz_cfg.get("adb_hedefi", "android-oyun:5555")),
            ref_w=int(cihaz_cfg.get("referans_genislik", 720)),
            ref_h=int(cihaz_cfg.get("referans_yukseklik", 1280)),
            varsayilan_max_yas=float(cihaz_cfg.get("kare_onbellek_sn", 0.35)),
            hizli_screencap=bool(cihaz_cfg.get("hizli_ekran_yakalama", True)),
        )

        self._alt_lock = threading.Lock()
        self._aktif_alt_gorev = ""
        self._alt_gorev_iptal = False
        self._atlanan_gorevler = {}
        self._son_is = "—"

        self.girdi = InsansiGirdi(
            adb_istemci=self.adb,
            log_fonk=self.log,
            aktif_kontrol=self._gorev_devam_kontrol,
            sapma_px=int(girdi_cfg.get("piksel_sapmasi", 4)),
        )
        self.sablon = SablonEslestirici(
            kok_dizin=kok_dizin,
            varsayilan_esik=float(goru_cfg.get("varsayilan_esik", 0.78)),
            olcekler=goru_cfg.get("coklu_olcekler"),
        )
        self.renk = RenkAlgilayici()
        self.ocr = OcrOkuyucu(tercih=goru_cfg.get("ocr_tercihi", "rapidocr"))
        self.algilayici = EkranAlgilayici(self.sablon, self.ocr)
        self.girdi.algilayici = self.algilayici
        self.sifirla = ArayuzSifirlama(self.adb, self.girdi, self.sablon, self.algilayici, kok_dizin, self.log)

        self._istatistik_lock = threading.Lock()
        self._gunluk_lock = threading.Lock()
        self._son_gunlukler = []
        self._baslangic_ts = time.time()
        self.istatistikler = {
            "oturum_suresi": "00:00:00",
            "toplam_saldiri": 0,
            "saatlik": 0,
            "enerji_paketi": 0,
            "son_saldiri": "—",
            "enerji": 100,
            "elmas": None,
        }

        self.baglam = {
            "kok_dizin": kok_dizin,
            "ayarlar": self.ayarlar,
            "kilit": self.kilit,
            "adb": self.adb,
            "girdi": self.girdi,
            "sablon": self.sablon,
            "renk": self.renk,
            "ocr": self.ocr,
            "algilayici": self.algilayici,
            "sifirla": self.sifirla,
            "log": self.log,
            "saldiri_bildir": self.saldiri_kaydet,
            "enerji_paketi_bildir": self.enerji_paketi_bildir,
            "enerji_paketi_kullanilabilir_mi": self.enerji_paketi_kullanilabilir_mi,
            "hud_istatistik_guncelle": self.hud_istatistik_guncelle,
            "bildirim_gonder": self.bildirim_gonder,
            "alt_gorev_aktif_kontrol": self._gorev_devam_kontrol,
            "alt_gorev_baslat": self._alt_gorev_baslat,
            "alt_gorev_bitir": self._alt_gorev_bitir,
            "atlandi_mi": self.gorev_atlandi_mi,
            "alt_iptal_temizle": self._alt_iptal_temizle,
        }
        self.envanter = EnvanterYardimcisi(self.baglam)
        self.baglam["envanter"] = self.envanter
        self.gorevler = GorevYoneticisi(self.baglam)
        self._son_patron_dakika = None

    def _gorev_devam_kontrol(self) -> bool:
        if not self.kilit.aktif_mi():
            return False
        with self._alt_lock:
            return not self._alt_gorev_iptal

    def _alt_gorev_baslat(self, kod: str):
        with self._alt_lock:
            self._aktif_alt_gorev = kod
            self._alt_gorev_iptal = False

    def _alt_gorev_bitir(self, kod: str):
        ad = GOREV_ADLARI.get(kod, kod)
        with self._alt_lock:
            if self._aktif_alt_gorev == kod:
                self._aktif_alt_gorev = ""
            self._son_is = f"{ad} ({time.strftime('%H:%M')})"

    def _alt_iptal_temizle(self) -> bool:
        with self._alt_lock:
            iptal = self._alt_gorev_iptal
            self._alt_gorev_iptal = False
            return iptal

    def gorev_atlandi_mi(self, kod: str) -> bool:
        with self._alt_lock:
            bitis = self._atlanan_gorevler.get(kod)
            if bitis is None:
                return False
            if time.time() >= bitis:
                self._atlanan_gorevler.pop(kod, None)
                return False
            return True

    def atlanan_gorevler_listesi(self) -> list:
        simdi = time.time()
        sonuc = []
        with self._alt_lock:
            for kod in list(self._atlanan_gorevler.keys()):
                kalan = int(self._atlanan_gorevler[kod] - simdi)
                if kalan <= 0:
                    self._atlanan_gorevler.pop(kod, None)
                else:
                    sonuc.append({"kod": kod, "ad": GOREV_ADLARI.get(kod, kod), "kalan_sn": kalan})
        return sonuc

    def su_anki_isi_atla(self, dakika: int = 30) -> tuple[bool, str]:
        with self._alt_lock:
            kod = self._aktif_alt_gorev
            if not kod:
                aktif = self.kilit.durum_bilgisi().get("aktif_gorev") or ""
                if aktif.startswith("gorev:"):
                    kod = aktif.split(":", 1)[1]
            if not kod:
                return False, "Şu anda çalışan belirli bir alt görev yok"
            self._atlanan_gorevler[kod] = time.time() + max(1, int(dakika)) * 60
            self._alt_gorev_iptal = True
        ad = GOREV_ADLARI.get(kod, kod)
        self.log(f"[ATLA] '{ad}' {dakika} dakika boyunca atlandı.")
        return True, f"'{ad}' {dakika} dakika atlandı"

    def atlanan_gorev_kaldir(self, kod: str = None):
        with self._alt_lock:
            if kod:
                self._atlanan_gorevler.pop(kod, None)
            else:
                self._atlanan_gorevler.clear()
        self.log(f"[ATLA] Görev yasağı kaldırıldı ({kod or 'tümü'}).")

    def ayarlari_yukle(self) -> dict:
        if not os.path.exists(self.ayarlar_yolu):
            ornek = os.path.join(self.kok_dizin, "ayarlar.ornek.yaml")
            if os.path.exists(ornek):
                try:
                    with open(ornek, "r", encoding="utf-8") as src:
                        icerik = src.read()
                    with open(self.ayarlar_yolu, "w", encoding="utf-8") as dst:
                        dst.write(icerik)
                except Exception:
                    pass
        if os.path.exists(self.ayarlar_yolu):
            try:
                with open(self.ayarlar_yolu, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
        return {}

    def ayarlari_kaydet(self, yeni_ayarlar: dict = None):
        if yeni_ayarlar is not None:
            self.ayarlar = yeni_ayarlar
            self.baglam["ayarlar"] = yeni_ayarlar
        goru_cfg = self.ayarlar.get("goru", {})
        if "varsayilan_esik" in goru_cfg:
            self.sablon.varsayilan_esik = float(goru_cfg["varsayilan_esik"])
        with open(self.ayarlar_yolu, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.ayarlar, f, allow_unicode=True, sort_keys=False)

    def log(self, mesaj: str):
        ts = time.strftime("%H:%M:%S")
        satir = f"[{ts}] {mesaj}"
        with self._gunluk_lock:
            self._son_gunlukler.insert(0, satir)
            if len(self._son_gunlukler) > 200:
                self._son_gunlukler = self._son_gunlukler[:200]
        try:
            with open(self.gunluk_dosyasi, "a", encoding="utf-8") as f:
                f.write(satir + "\n")
        except Exception:
            pass
        if self.log_dinleyici:
            self.log_dinleyici(satir)

    def gunlukleri_al(self) -> list:
        with self._gunluk_lock:
            return list(self._son_gunlukler)

    def gunlukleri_temizle(self):
        with self._gunluk_lock:
            self._son_gunlukler.clear()
        try:
            with open(self.gunluk_dosyasi, "w", encoding="utf-8") as f:
                f.write("")
        except Exception:
            pass

    def bildirim_gonder(self, olay: str, mesaj: str, zorla: bool = False) -> tuple[bool, str]:
        cfg = self.ayarlar.get("bildirim", {})
        if not zorla:
            if not cfg.get("aktif", False):
                return False, "Bildirimler kapalı"
            if olay and not cfg.get(olay, True):
                return False, "Bu olay bildirimi kapalı"

        token = str(cfg.get("telegram_token", "")).strip()
        chat_id = str(cfg.get("telegram_chat_id", "")).strip()
        webhook = str(cfg.get("webhook_url", "")).strip()
        if not (token and chat_id) and not webhook:
            return False, "Telegram veya Webhook hedefi tanımlı değil"

        def _gonder():
            if token and chat_id:
                try:
                    url = f"https://api.telegram.org/bot{token}/sendMessage"
                    veri = json.dumps({"chat_id": chat_id, "text": f"[Last War Bot] {mesaj}"}).encode("utf-8")
                    req = urllib.request.Request(url, data=veri, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=8):
                        pass
                except Exception as exc:
                    self.log(f"[BİLDİRİM] Telegram hatası: {exc}")
            if webhook:
                try:
                    veri = json.dumps({"text": mesaj, "content": f"[Last War Bot] {mesaj}", "olay": olay}).encode("utf-8")
                    req = urllib.request.Request(webhook, data=veri, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=8):
                        pass
                except Exception as exc:
                    self.log(f"[BİLDİRİM] Webhook hatası: {exc}")

        if zorla:
            try:
                if token and chat_id:
                    url = f"https://api.telegram.org/bot{token}/sendMessage"
                    veri = json.dumps({"chat_id": chat_id, "text": f"[Last War Bot] {mesaj}"}).encode("utf-8")
                    req = urllib.request.Request(url, data=veri, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=8):
                        pass
                if webhook:
                    veri = json.dumps({"text": mesaj, "content": f"[Last War Bot] {mesaj}", "olay": olay}).encode("utf-8")
                    req = urllib.request.Request(webhook, data=veri, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=8):
                        pass
                return True, "Test bildirimi gönderildi"
            except Exception as exc:
                return False, f"Bildirim gönderilemedi: {exc}"

        threading.Thread(target=_gonder, daemon=True).start()
        return True, "Kuyruğa alındı"

    def saldiri_kaydet(self):
        with self._istatistik_lock:
            self.istatistikler["toplam_saldiri"] += 1
            self.istatistikler["son_saldiri"] = time.strftime("%H:%M:%S")
            gecen = max(1, int(time.time() - self._baslangic_ts))
            h, rem = divmod(gecen, 3600)
            m, s = divmod(rem, 60)
            self.istatistikler["oturum_suresi"] = f"{h:02d}:{m:02d}:{s:02d}"
            self.istatistikler["saatlik"] = round(self.istatistikler["toplam_saldiri"] / (gecen / 3600), 1)
            kopya = dict(self.istatistikler)
        if self.istatistik_dinleyici:
            self.istatistik_dinleyici(kopya)

    def enerji_paketi_kullanilabilir_mi(self) -> bool:
        sinir = int(self.ayarlar.get("dongu", {}).get("oturum_paket_siniri", 0) or 0)
        with self._istatistik_lock:
            if sinir > 0 and self.istatistikler["enerji_paketi"] >= sinir:
                return False
            return True

    def hud_istatistik_guncelle(self, enerji=None, elmas=None):
        degisti = False
        with self._istatistik_lock:
            if enerji is not None and self.istatistikler.get("enerji") != int(enerji):
                self.istatistikler["enerji"] = int(enerji)
                degisti = True
            if elmas is not None and self.istatistikler.get("elmas") != int(elmas):
                self.istatistikler["elmas"] = int(elmas)
                degisti = True
            kopya = dict(self.istatistikler)
        if degisti and self.istatistik_dinleyici:
            self.istatistik_dinleyici(kopya)

    def enerji_paketi_bildir(self) -> bool:
        sinir = int(self.ayarlar.get("dongu", {}).get("oturum_paket_siniri", 0) or 0)
        with self._istatistik_lock:
            if sinir > 0 and self.istatistikler["enerji_paketi"] >= sinir:
                self.log(f"[ENERJİ] Oturum paket sınırına ({sinir}) ulaşıldı.")
                return False
            self.istatistikler["enerji_paketi"] += 1
            kopya = dict(self.istatistikler)
        if self.istatistik_dinleyici:
            self.istatistik_dinleyici(kopya)
        return True

    def oturum_suresi_guncelle(self) -> dict:
        with self._istatistik_lock:
            if self.kilit.aktif_mi():
                gecen = max(0, int(time.time() - self._baslangic_ts))
                h, rem = divmod(gecen, 3600)
                m, s = divmod(rem, 60)
                self.istatistikler["oturum_suresi"] = f"{h:02d}:{m:02d}:{s:02d}"
            return dict(self.istatistikler)

    def istatistik_sifirla(self):
        with self._istatistik_lock:
            self._baslangic_ts = time.time()
            self.istatistikler = {
                "oturum_suresi": "00:00:00",
                "toplam_saldiri": 0,
                "saatlik": 0,
                "enerji_paketi": 0,
                "son_saldiri": "—",
                "enerji": 100,
                "elmas": None,
            }
            kopya = dict(self.istatistikler)
        if self.istatistik_dinleyici:
            self.istatistik_dinleyici(kopya)

    def durum_ozeti(self) -> dict:
        kilit_bilgi = self.kilit.durum_bilgisi()
        dongu_cfg = self.ayarlar.get("dongu", {})
        kurallar = self.ayarlar.get("kurallar", {})
        with self._alt_lock:
            alt_kod = self._aktif_alt_gorev
            son_is = self._son_is
        if kilit_bilgi["duraklatildi"]:
            yuruyus = "Duraklatıldı"
        elif alt_kod:
            yuruyus = GOREV_ADLARI.get(alt_kod, alt_kod)
        elif kilit_bilgi["calisiyor"]:
            yuruyus = kilit_bilgi["aktif_gorev"] or "Çalışıyor"
        else:
            yuruyus = "Beklemede"

        kamyon = ", ".join(kurallar.get("kamyon_hedef_kalite", ["UR", "SSR"])) or "UR, SSR"
        birlik = int(dongu_cfg.get("birlik_sayisi", 1) or 1)
        return {
            "ekran": self.algilayici.son_durum.value,
            "takim": f"1-{birlik}" if birlik > 1 else "1",
            "yuruyus": yuruyus,
            "kamyon": kamyon,
            "son_is": son_is,
            "aktif_alt_gorev": alt_kod,
        }

    def makro_adim_sayisi(self) -> int:
        if not os.path.exists(self.makro_yolu):
            return 0
        try:
            with open(self.makro_yolu, "r", encoding="utf-8") as f:
                data = json.load(f)
            return len(data) if isinstance(data, list) else 0
        except Exception:
            return 0

    def makro_adim_ekle(self, sablon_adi: str, bekleme: float = 1.0) -> int:
        adimlar = []
        if os.path.exists(self.makro_yolu):
            try:
                with open(self.makro_yolu, "r", encoding="utf-8") as f:
                    adimlar = json.load(f)
            except Exception:
                adimlar = []
        adimlar.append({"type": "image", "template": sablon_adi, "timeout": 10, "wait": bekleme})
        with open(self.makro_yolu, "w", encoding="utf-8") as f:
            json.dump(adimlar, f, ensure_ascii=False, indent=2)
        return len(adimlar)

    def makroyu_sifirla(self):
        with open(self.makro_yolu, "w", encoding="utf-8") as f:
            json.dump([], f)
        self.log("makro.json sıfırlandı (0 adım).")

    def koordinatlari_oku(self) -> list:
        if not os.path.exists(self.koordinat_yolu):
            return []
        try:
            with open(self.koordinat_yolu, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def koordinatlari_yaz(self, liste: list):
        os.makedirs(os.path.dirname(self.koordinat_yolu), exist_ok=True)
        with open(self.koordinat_yolu, "w", encoding="utf-8") as f:
            json.dump(liste, f, ensure_ascii=False, indent=2)

    def koordinat_ekle(self, veri: dict) -> dict:
        liste = self.koordinatlari_oku()
        tur = "swipe" if str(veri.get("tur", "tap")).lower() == "swipe" else "tap"
        ad = str(veri.get("ad", "")).strip() or f"Nokta #{len(liste) + 1}"
        bekle = max(0.2, min(60.0, float(veri.get("bekle", 1.5))))
        ekran_w = max(1, int(veri.get("ekran_w", self.adb.ref_w)))
        ekran_h = max(1, int(veri.get("ekran_h", self.adb.ref_h)))

        if tur == "swipe":
            x1 = int(veri.get("x1", 0))
            y1 = int(veri.get("y1", 0))
            x2 = int(veri.get("x2", 0))
            y2 = int(veri.get("y2", 0))
            kayit = {
                "id": f"k_{int(time.time() * 1000)}_{len(liste) + 1}",
                "ad": ad,
                "tur": "swipe",
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "rx1": round(x1 / ekran_w, 4),
                "ry1": round(y1 / ekran_h, 4),
                "rx2": round(x2 / ekran_w, 4),
                "ry2": round(y2 / ekran_h, 4),
                "sure_ms": max(300, min(5000, int(veri.get("sure_ms", 700)))),
                "bekle": bekle,
                "ekran_w": ekran_w,
                "ekran_h": ekran_h,
                "tarih": time.strftime("%H:%M:%S"),
            }
        else:
            x = int(veri.get("x", 0))
            y = int(veri.get("y", 0))
            kayit = {
                "id": f"k_{int(time.time() * 1000)}_{len(liste) + 1}",
                "ad": ad,
                "tur": "tap",
                "x": x,
                "y": y,
                "rx": round(x / ekran_w, 4),
                "ry": round(y / ekran_h, 4),
                "bekle": bekle,
                "ekran_w": ekran_w,
                "ekran_h": ekran_h,
                "tarih": time.strftime("%H:%M:%S"),
            }

        liste.append(kayit)
        self.koordinatlari_yaz(liste)
        self.log(f'[KOORDİNAT] Kaydedildi: "{ad}"')
        return kayit

    def koordinat_sil(self, kayit_id: str) -> bool:
        liste = self.koordinatlari_oku()
        yeni = [item for item in liste if str(item.get("id")) != str(kayit_id)]
        if len(yeni) == len(liste):
            return False
        self.koordinatlari_yaz(yeni)
        return True

    def koordinatlari_temizle(self):
        self.koordinatlari_yaz([])
        self.log("[KOORDİNAT] Kayıtlı koordinat listesi temizlendi.")

    def koordinatlari_makroya_aktar(self, ustune_yaz: bool = False) -> int:
        koordinatlar = self.koordinatlari_oku()
        adimlar = []
        if not ustune_yaz and os.path.exists(self.makro_yolu):
            try:
                with open(self.makro_yolu, "r", encoding="utf-8") as f:
                    mevcut = json.load(f)
                if isinstance(mevcut, list):
                    adimlar = mevcut
            except Exception:
                adimlar = []

        eklenen = 0
        for item in koordinatlar:
            bekle = float(item.get("bekle", 1.5))
            if item.get("tur") == "swipe":
                adimlar.append({
                    "type": "swipe",
                    "label": item.get("ad", "Sürükle"),
                    "x1": int(item.get("x1", 0)),
                    "y1": int(item.get("y1", 0)),
                    "x2": int(item.get("x2", 0)),
                    "y2": int(item.get("y2", 0)),
                    "duration": int(item.get("sure_ms", 700)),
                    "wait": bekle,
                })
            else:
                adimlar.append({
                    "type": "tap",
                    "label": item.get("ad", "Dokun"),
                    "x": int(item.get("x", 0)),
                    "y": int(item.get("y", 0)),
                    "wait": bekle,
                })
            eklenen += 1

        with open(self.makro_yolu, "w", encoding="utf-8") as f:
            json.dump(adimlar, f, ensure_ascii=False, indent=2)
        self.log(f"[KOORDİNAT] {eklenen} koordinat makro.json dosyasına aktarıldı (Toplam: {len(adimlar)} adım).")
        return len(adimlar)

    def gorev_durumu_sifirla(self):
        yol = os.path.join(self.kok_dizin, "veri", "gorev_durumu.json")
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        varsayilan = {
            "son_sifirlama_tarihi": time.strftime("%Y-%m-%d"),
            "vip_alindi": False,
            "ittifak_hediye_alindi": False,
            "kalan_kamyon_hakki": 4,
            "kalan_yagma_hakki": 4,
            "stamina_haklari_alindi": [],
        }
        with open(yol, "w", encoding="utf-8") as f:
            json.dump(varsayilan, f, ensure_ascii=False, indent=2)
        self.atlanan_gorev_kaldir(None)
        self.log("Günlük görev hafızası (gorev_durumu.json) ve atlama listesi sıfırlandı.")

    def ekran_durumu_test(self) -> str:
        kare = self.adb.ekran_goruntusu_al(zorla=True)
        durum = self.algilayici.tespit_et(kare)
        self.log(f"[EKRAN ALGILAMA] Aktif durum: {durum.value}")
        return durum.value

    def pencere_temizle_ve_ana_ekran(self) -> bool:
        if not self.kilit.al("bakim:ana_ekran"):
            return False
        self.durum_bildir()

        def _calis():
            try:
                self.gorevler.pencere_kapatma.guvenli_calistir()
                ok = self.sifirla.ana_ekrana_don(4)
                self.log("[BAKIM] Ana ekrana dönüldü." if ok else "[BAKIM] Pop-up temizlendi, ekran kontrol edin.")
            finally:
                self.kilit.birak("bakim:ana_ekran")
                self.durum_bildir()

        threading.Thread(target=_calis, daemon=True).start()
        return True

    def durum_bildir(self):
        if self.durum_dinleyici:
            bilgi = self.kilit.durum_bilgisi()
            self.durum_dinleyici(bilgi["calisiyor"], bilgi["aktif_gorev"] or "")

    def duraklat_veya_devam(self) -> bool:
        if self.kilit.duraklatildi_mi():
            ok = self.kilit.devam_et()
            if ok:
                self.log("Bot devam ettirildi.")
            self.durum_bildir()
            return False
        ok = self.kilit.duraklat()
        if ok:
            self.log("Bot duraklatıldı (Duraklat / F12).")
        self.durum_bildir()
        return ok

    def durdur(self):
        with self._alt_lock:
            self._alt_gorev_iptal = True
            self._aktif_alt_gorev = ""
        self.kilit.durdur()
        self.kuyruk.temizle()
        self.durum_bildir()
        self.log("Durdurma sinyali gönderildi.")

    def tek_gorev_baslat(self, kod: str, oncelik: OncelikSeviyesi = OncelikSeviyesi.YUKSEK) -> bool:
        gorev_id = f"gorev:{kod}"
        if not self.kilit.al(gorev_id):
            return False
        with self._alt_lock:
            self._alt_gorev_iptal = False
        self.durum_bildir()
        dongu_cfg = self.ayarlar.get("dongu", {})
        ralli_turu = int(dongu_cfg.get("ralli_turu", 2))
        birlik_sayisi = int(dongu_cfg.get("birlik_sayisi", 1))
        savas_turu = int(dongu_cfg.get("ittifak_savasi_turu", 4))

        def _calis():
            try:
                self.log(f"[ÖNCELİK:{oncelik.name}] '{kod}' başlatıldı.")
                self.log("[BAŞLANGIÇ] Dünya ekranına dönülüyor...")
                self.sifirla.dunya_ekranina_don(8)
                self.gorevler.gorev_calistir(
                    kod,
                    ralli_turu=ralli_turu,
                    birlik_sayisi=birlik_sayisi,
                    ittifak_savasi_turu=savas_turu,
                )
                self.log(f"'{kod}' tamamlandı.")
            except Exception as exc:
                self.log(f"[{kod}] Beklenmeyen hata: {exc}")
                self.bildirim_gonder("hata_durumu", f"Görev hatası ({kod}): {exc}")
            finally:
                with self._alt_lock:
                    self._aktif_alt_gorev = ""
                    self._alt_gorev_iptal = False
                self.kilit.birak(gorev_id)
                self.durum_bildir()

        threading.Thread(target=_calis, daemon=True).start()
        return True

    def _bosta_bekle_ve_izle(self, sure_sn: int):
        """
        Döngü aralarında beklerken hem kuyruktaki acil görevleri hemen işler
        hem de aktifse 4 saniyede bir hafif yerel tetikleyicileri (Yardım/Kazı) yakalar.
        """
        izleme_aktif = bool(self.ayarlar.get("dongu", {}).get("bosta_anlik_izleme", True))
        bitis = time.time() + max(1, int(sure_sn))
        son_izleme = 0.0
        while time.time() < bitis and self.kilit.aktif_mi("ana_dongu"):
            if not self.kuyruk.bos_mu():
                return
            if izleme_aktif and (time.time() - son_izleme) >= 4.0:
                son_izleme = time.time()
                try:
                    self.gorevler.anlik_izleme_adimi()
                except Exception:
                    pass
            time.sleep(0.5)

    def ana_dongu_baslat(self) -> bool:
        if not self.kilit.al("ana_dongu"):
            return False
        with self._alt_lock:
            self._alt_gorev_iptal = False
        self.istatistik_sifirla()
        self.durum_bildir()

        def _calis():
            self.log(f"Ana otomasyon döngüsü başlatıldı (OCR: {self.ocr.motor_adi()})")
            try:
                self.log("[BAŞLANGIÇ] Dünya ekranına dönülüyor...")
                self.sifirla.dunya_ekranina_don(8)
                while self.kilit.aktif_mi("ana_dongu"):
                    bekleyen = self.kuyruk.siradakini_al()
                    if bekleyen is not None:
                        self.log(f"[KUYRUK] Öncelikli görev yürütülüyor: {bekleyen.gorev_id}")
                        bekleyen.calistirici()
                        continue

                    dongu_cfg = self.ayarlar.get("dongu", {})
                    mod = dongu_cfg.get("varsayilan_mod", "Seçili Görevler")
                    birlik = int(dongu_cfg.get("birlik_sayisi", 1))
                    ralli_turu = int(dongu_cfg.get("ralli_turu", 2))
                    savas_turu = int(dongu_cfg.get("ittifak_savasi_turu", 4))
                    bekleme = int(dongu_cfg.get("dongu_arasi_bekleme_sn", 60))

                    if mod == "Zombi İstilası":
                        self.gorevler.gorev_calistir("zombi_istilasi", birlik_sayisi=birlik)
                        self._bosta_bekle_ve_izle(30)
                    elif mod in ("İttifak Yardımı (Akıllı)", "İttifak Yardım & Kazı"):
                        self.gorevler.gorev_calistir("ittifak_yardim")
                        self.gorevler.gorev_calistir("ittifak_kazi")
                        self._bosta_bekle_ve_izle(90)
                    elif mod in ("Kıyamet Eliti (Akıllı)", "Kıyamet Eliti"):
                        self.gorevler.gorev_calistir("kiyamet", ralli_turu=ralli_turu, birlik_sayisi=birlik)
                        self._bosta_bekle_ve_izle(30)
                    elif mod in ("Zombiler", "Özel Makro (makro.json)"):
                        if not self.gorevler.gorev_calistir("ozel_makro", birlik_sayisi=birlik):
                            break
                        self._bosta_bekle_ve_izle(30)
                    else:
                        self.gorevler.gorev_calistir(
                            "hepsi",
                            ralli_turu=ralli_turu,
                            birlik_sayisi=birlik,
                            ittifak_savasi_turu=savas_turu,
                        )
                        self._bosta_bekle_ve_izle(bekleme)
            except Exception as exc:
                self.log(f"[MOTOR] Ana döngü hatası: {exc}")
                self.bildirim_gonder("hata_durumu", f"Ana döngü hatası: {exc}")
            finally:
                with self._alt_lock:
                    self._aktif_alt_gorev = ""
                    self._alt_gorev_iptal = False
                self.kilit.birak("ana_dongu")
                self.durum_bildir()
                self.log("Ana otomasyon döngüsü durduruldu.")

        threading.Thread(target=_calis, daemon=True).start()
        return True

    def zamanlayici_adimi(self):
        zam = self.ayarlar.get("zamanlayici", {})
        if not zam.get("aranan_patron_aktif", False):
            return
        saat = time.strftime("%H:%M")
        hedefler = zam.get("aranan_patron_saatleri", ["06:00", "14:00", "22:00"])
        if saat in hedefler and self._son_patron_dakika != saat:
            self._son_patron_dakika = saat
            if self.adb.bagli_mi():
                self.bildirim_gonder("patron_ve_kazi", f"Aranan Patron zamanı ({saat}) başlatılıyor.")
                if self.kilit.aktif_mi("ana_dongu"):
                    self.kuyruk.ekle(
                        "zamanlayici:patron",
                        lambda: self.gorevler.gorev_calistir("patron"),
                        OncelikSeviyesi.YUKSEK,
                    )
                    self.log(f"[ZAMANLAYICI] Aranan Patron kuyruğa eklendi ({saat})")
                else:
                    self.tek_gorev_baslat("patron", OncelikSeviyesi.YUKSEK)
