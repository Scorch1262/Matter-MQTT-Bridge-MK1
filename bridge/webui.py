"""HTTP-Server mit JSON-API und eingebetteter Weboberfläche."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .config import BOOL_FORMATS
from .matter import CommandError
from .page import PAGE
from .wsclient import WebSocketClient, WebSocketError


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class WebUI:
    def __init__(self, bridge, cfg):
        self.bridge = bridge
        self.cfg = cfg
        self.httpd = None
        self.port = None

    def start(self, port=None):
        w = self.cfg.get("web")
        port = int(port or w["port"])
        handler = _make_handler(self)
        httpd = _Server((w.get("bind") or "0.0.0.0", port), handler)
        old, self.httpd, self.port = self.httpd, httpd, port
        threading.Thread(target=httpd.serve_forever, name=f"http-{port}", daemon=True).start()
        if old:
            def later():
                time.sleep(1.5)
                old.shutdown()
                old.server_close()
            threading.Thread(target=later, daemon=True).start()
        return port

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


def _test_matter(url):
    ws = WebSocketClient(url, timeout=5)
    try:
        ws.connect()
        ws.settimeout(5)
        info = json.loads(ws.recv_text())
        if not isinstance(info, dict) or not ("fabric_id" in info or "schema_version" in info):
            return False, "Verbunden, aber die Gegenstelle ist kein Matter Server"
        return True, f"Matter Server erreichbar (SDK {info.get('sdk_version', '?')}, Schema {info.get('schema_version', '?')})"
    except WebSocketError as e:
        return False, str(e)
    except (OSError, ValueError) as e:
        return False, f"Keine gültige Antwort ({e})"
    finally:
        ws.close()


def _validate_settings(body, cur):
    """Prüft die Eingaben und liefert (neue Konfiguration, Fehlerliste)."""
    errs = []
    new = json.loads(json.dumps(cur))
    mt = body.get("matter", {})
    mq = body.get("mqtt", {})
    wb = body.get("web", {})

    url = str(mt.get("url", cur["matter"]["url"])).strip()
    if url and not (url.startswith("ws://") or url.startswith("wss://")):
        errs.append("Matter-Server-Adresse muss mit ws:// beginnen (z. B. ws://192.168.200.20:5580/ws)")
    new["matter"]["url"] = url

    def port(v, name):
        try:
            p = int(v)
            if 1 <= p <= 65535:
                return p
        except (TypeError, ValueError):
            pass
        errs.append(f"{name}: Port muss zwischen 1 und 65535 liegen")
        return None

    m = new["mqtt"]
    m["host"] = str(mq.get("host", m["host"])).strip()
    p = port(mq.get("port", m["port"]), "MQTT")
    if p:
        m["port"] = p
    m["user"] = str(mq.get("user", m["user"]))
    if mq.get("password_changed"):
        m["password"] = str(mq.get("password", ""))
    m["tls"] = bool(mq.get("tls", m["tls"]))
    cid = str(mq.get("client_id", m["client_id"])).strip()
    if not cid or len(cid) > 64:
        errs.append("Client-ID darf nicht leer und höchstens 64 Zeichen lang sein")
    m["client_id"] = cid
    bt = str(mq.get("base_topic", m["base_topic"])).strip().strip("/")
    if not bt or "#" in bt or "+" in bt:
        errs.append("Basis-Topic darf nicht leer sein und kein # oder + enthalten")
    m["base_topic"] = bt
    m["retain"] = bool(mq.get("retain", m["retain"]))
    m["json_topic"] = bool(mq.get("json_topic", m["json_topic"]))
    bf = mq.get("bool_format", m["bool_format"])
    if bf not in BOOL_FORMATS:
        errs.append("Unbekanntes Format für Ja/Nein-Werte")
    m["bool_format"] = bf
    try:
        rp = int(mq.get("republish_s", m["republish_s"]))
        if rp != 0 and not 10 <= rp <= 86400:
            raise ValueError
        m["republish_s"] = rp
    except (TypeError, ValueError):
        errs.append("Wiederholt senden: 0 (aus) oder 10 bis 86400 Sekunden")

    wp = port(wb.get("port", new["web"]["port"]), "Webseite")
    if wp:
        new["web"]["port"] = wp
    return new, errs


def _make_handler(ui):
    bridge, cfg = ui.bridge, ui.cfg

    class H(BaseHTTPRequestHandler):
        server_version = "MatterMQTTBridge"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False))

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 100_000:
                raise ValueError("Anfrage zu groß")
            raw = self.rfile.read(n) if n else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError("Ungültige Anfrage")
            return data

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                html = PAGE.replace("__VERSION__", bridge.version)
                return self._send(200, html, "text/html; charset=utf-8")
            if path == "/api/data":
                return self._json(bridge.state())
            if path == "/api/settings":
                d = {"matter": cfg.get("matter"), "mqtt": cfg.get("mqtt"), "web": cfg.get("web")}
                d["mqtt"]["has_password"] = bool(d["mqtt"].pop("password", ""))
                d["bool_formats"] = list(BOOL_FORMATS)
                return self._json(d)
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            self._send(404, "Nicht gefunden", "text/plain; charset=utf-8")

        def do_POST(self):
            path = urlparse(self.path).path
            try:
                body = self._body()
            except ValueError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            try:
                if path == "/api/settings":
                    cur = {"matter": cfg.get("matter"), "mqtt": cfg.get("mqtt"), "web": cfg.get("web")}
                    new, errs = _validate_settings(body, cur)
                    if errs:
                        return self._json({"ok": False, "error": " · ".join(errs)}, 400)
                    port_changed = new["web"]["port"] != ui.port
                    if port_changed:
                        try:
                            # erst neuen Port öffnen, dann speichern – sonst sperrt man sich aus
                            with cfg.lock:
                                cfg.data["web"] = new["web"]
                            ui.start(new["web"]["port"])
                        except OSError as e:
                            with cfg.lock:
                                cfg.data["web"] = cur["web"]
                            return self._json({"ok": False, "error": f"Port {new['web']['port']} ist nicht frei ({e.strerror or e})"}, 400)
                    matter_changed = new["matter"] != cur["matter"]
                    mqtt_changed = new["mqtt"] != cur["mqtt"]
                    with cfg.lock:
                        cfg.data["matter"] = new["matter"]
                        cfg.data["mqtt"] = new["mqtt"]
                        cfg.data["web"] = new["web"]
                        cfg.save()
                    if matter_changed:
                        bridge.apply_matter()
                    if mqtt_changed:
                        if cur["mqtt"]["base_topic"] != new["mqtt"]["base_topic"]:
                            with bridge.lock:
                                for did in list(bridge.dev_topics):
                                    bridge._clear_device_topics(did)
                                bridge._assign_topics()
                        bridge.apply_mqtt()
                    bridge.log("Einstellungen gespeichert")
                    return self._json({"ok": True, "port": new["web"]["port"], "port_changed": port_changed})
                if path == "/api/test_matter":
                    url = str(body.get("url", "")).strip()
                    if not url.startswith(("ws://", "wss://")):
                        return self._json({"ok": False, "error": "Adresse muss mit ws:// beginnen"})
                    ok, msg = _test_matter(url)
                    return self._json({"ok": ok, "msg": msg} if ok else {"ok": False, "error": msg})
                if path == "/api/commission":
                    bridge.start_commission(str(body.get("code", "")), bool(body.get("network_only", True)))
                    return self._json({"ok": True})
                if path == "/api/device":
                    bridge.rename(str(body.get("id", "")), body.get("name"), body.get("topic", ""),
                                  body.get("enabled", True) is not False)
                    return self._json({"ok": True})
                if path == "/api/remove":
                    bridge.remove_node(int(body.get("node_id")))
                    return self._json({"ok": True})
                if path == "/api/interview":
                    bridge.matter.interview(int(body.get("node_id")))
                    return self._json({"ok": True})
                if path == "/api/republish":
                    with bridge.lock:
                        bridge._publish_all(force=True)
                    if not bridge.mqtt.connected:
                        return self._json({"ok": False, "error": "Nicht mit dem MQTT-Broker verbunden"})
                    return self._json({"ok": True})
            except CommandError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            except (ValueError, TypeError) as e:
                return self._json({"ok": False, "error": str(e) or "Ungültige Eingabe"}, 400)
            self._send(404, "Nicht gefunden", "text/plain; charset=utf-8")

    return H
