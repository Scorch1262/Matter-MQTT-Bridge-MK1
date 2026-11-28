"""Matter-MQTT-Bridge-MK1

Liest Sensorwerte (Temperatur, Feuchte, Helligkeit, Kontakt, Batterie …) von
Matter-Geräten über einen Matter Server, zeigt sie auf einer Webseite im
Netzwerk an und sendet jeden Wert als eigenes MQTT-Topic an einen Broker.

Die Geräte bleiben in Apple Home – die Bridge wird per Matter-Multi-Admin
als zweite Steuerung gekoppelt.

Nur Python-Standardbibliothek – läuft als exe, unter Linux und auf dem Raspberry Pi.
"""
import os
import signal
import socket
import sys
import time

from bridge.config import Config, base_dir
from bridge.core import Bridge
from bridge.webui import WebUI

APP_NAME = "Matter-MQTT-Bridge-MK1"
APP_VERSION = "1.0.0"


def local_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))  # kein Paket wird gesendet
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(ips) or ["127.0.0.1"]


def main():
    if os.name == "nt":
        os.system("")  # ANSI in der Windows-Konsole aktivieren
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else None
    cfg = Config(cfg_path)
    print(f"{APP_NAME} v{APP_VERSION}")
    print(f"Konfiguration: {cfg.path}")
    bridge = Bridge(cfg, APP_VERSION)
    ui = WebUI(bridge, cfg)
    try:
        port = ui.start()
    except OSError as e:
        port = cfg.get("web")["port"]
        print(f"\nFEHLER: Port {port} ist belegt ({e.strerror or e}).")
        print("In config.json unter \"web\" -> \"port\" einen freien Port eintragen.")
        if getattr(sys, "frozen", False):
            input("Enter zum Beenden …")
        return 1
    for ip in local_ips():
        print(f"Webseite: http://{ip}:{port}/")
    bridge.start()

    stop = {"now": False}

    def handler(*_):
        stop["now"] = True
    signal.signal(signal.SIGINT, handler)
    try:
        signal.signal(signal.SIGTERM, handler)
    except (AttributeError, ValueError):
        pass
    try:
        while not stop["now"]:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    print("Beende …")
    bridge.stop()
    ui.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
