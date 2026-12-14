import os; os.environ["ORT_LOGGING_LEVEL"] = "3"
import argparse
import os
import sys
import threading
import time
import warnings
import webbrowser

warnings.filterwarnings("ignore")

KOK_DIZIN = os.path.dirname(os.path.abspath(__file__))
if KOK_DIZIN not in sys.path:
    sys.path.insert(0, KOK_DIZIN)

from cekirdek.motor import BotMotoru


def konsol_modu_calistir(motor: BotMotoru):
    motor.log_dinleyici = lambda m: print(m, flush=True)
    motor.log("Başlıksız (Headless) zamanlayıcı modu başlatıldı. Çıkmak için Ctrl+C.")
    motor.adb.baglan()
    motor.ana_dongu_baslat()
    try:
        while True:
            motor.zamanlayici_adimi()
            time.sleep(20)
    except KeyboardInterrupt:
        motor.durdur()


def web_modu_calistir(motor: BotMotoru, host: str, port: int, tarayici_ac: bool = True):
    from arayuz.web_sunucu import web_sunucu_baslat

    motor.log_dinleyici = lambda m: print(m, flush=True)

    def _ilk_adb():
        ok = motor.adb.baglan()
        if ok:
            motor.log(f"ADB bağlandı: {motor.adb.hedef}")
        else:
            motor.log(f"ADB bağlanamadı ({motor.adb.hedef}): {motor.adb.son_hata}")

    threading.Thread(target=_ilk_adb, daemon=True).start()
    ekran_var = sys.platform in ("win32", "darwin") or bool(os.environ.get("DISPLAY"))
    if tarayici_ac and ekran_var:
        hedef_url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
        threading.Timer(1.0, lambda: webbrowser.open(hedef_url)).start()
    web_sunucu_baslat(motor, host=host, port=port, zamanlayici_baslat=True)


def masaustu_modu_calistir(motor: BotMotoru):
    from PyQt5.QtWidgets import QApplication
    from arayuz.masaustu_pencere import MasaustuPenceresi

    app = QApplication(sys.argv)
    pencere = MasaustuPenceresi(motor)
    pencere.show()
    sys.exit(app.exec_())


def ikisi_modu_calistir(motor: BotMotoru, host: str, port: int):
    from arayuz.web_sunucu import web_sunucu_baslat

    threading.Thread(
        target=web_sunucu_baslat,
        kwargs={"motor": motor, "host": host, "port": port, "zamanlayici_baslat": False},
        daemon=True,
    ).start()
    masaustu_modu_calistir(motor)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Last War Modüler Otomasyon Botu")
    parser.add_argument("--web", action="store_true", help="Yerel Web Panelini başlat (varsayılan http://127.0.0.1:5000)")
    parser.add_argument("--ikisi", action="store_true", help="PyQt5 Masaüstü + Yerel Web Panelini aynı anda çalıştır")
    parser.add_argument("--headless", action="store_true", help="Arayüzsüz arka plan zamanlayıcı modunda çalıştır")
    parser.add_argument("--host", default="0.0.0.0", help="Web sunucu adresi (varsayılan 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5000, help="Web sunucu portu (varsayılan 5000)")
    parser.add_argument("--tarayici-yok", action="store_true", help="--web modunda tarayıcıyı otomatik açma")
    args = parser.parse_args()

    motor = BotMotoru(KOK_DIZIN)
    if args.headless:
        konsol_modu_calistir(motor)
    elif args.ikisi:
        ikisi_modu_calistir(motor, args.host, args.port)
    elif args.web:
        web_modu_calistir(motor, args.host, args.port, tarayici_ac=not args.tarayici_yok)
    else:
        masaustu_modu_calistir(motor)
