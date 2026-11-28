"""Ende-zu-Ende-Test: Simulator → Bridge → (Test-)Broker und Web-API."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matter_server_simulator as simmod  # noqa: E402
from fakebroker import FakeBroker  # noqa: E402
from bridge.config import Config  # noqa: E402
from bridge.core import Bridge  # noqa: E402
from bridge.matter import CommandError  # noqa: E402
from bridge.webui import WebUI  # noqa: E402


def wait(cond, t=8.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.sim, self.sport = simmod.start(0, host="127.0.0.1", ticker=False)
        self.broker = FakeBroker()
        cfg_path = os.path.join(self.tmp, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"web": {"port": 0, "bind": "127.0.0.1"},
                       "matter": {"url": f"ws://127.0.0.1:{self.sport}/ws"},
                       "mqtt": {"host": "127.0.0.1", "port": self.broker.port, "base_topic": "haus/matter"}}, f)
        self.cfg = Config(cfg_path)
        self.b = Bridge(self.cfg, "test")
        self.b.log = lambda *_: None
        self.b.mqtt.log = self.b.matter.log = self.b.log
        self.ui = WebUI(self.b, self.cfg)
        self.ui.start(port=0)
        self.port = self.ui.httpd.server_address[1]
        self.ui.port = self.port
        self.cfg.data["web"]["port"] = self.port
        self.b.start()
        self.assertTrue(wait(lambda: self.b.matter.listening and self.b.mqtt.connected), "Verbindung nicht aufgebaut")
        self.assertTrue(wait(lambda: "haus/matter/eve-weather/temperatur" in self.broker.retained))

    def tearDown(self):
        self.b.stop()
        self.ui.stop()
        self.broker.close()
        self.sim.server.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def api(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def test_topics_und_werte(self):
        r = self.broker.retained
        self.assertEqual(r["haus/matter/status"], "online")
        self.assertEqual(r["haus/matter/bridge/matter_server"], "verbunden")
        self.assertEqual(r["haus/matter/eve-weather/temperatur"], "21.4")
        self.assertEqual(r["haus/matter/eve-weather/luftfeuchte"], "54.8")
        self.assertEqual(r["haus/matter/eve-weather/verfuegbar"], "online")
        self.assertEqual(r["haus/matter/door-and-window-sensor-p2/kontakt"], "true")
        self.assertEqual(r["haus/matter/water-leak-sensor/wasser"], "false")
        js = json.loads(r["haus/matter/eve-weather/json"])
        self.assertEqual(js["temperatur"], 21.4)
        con = self.broker.connects[-1]
        self.assertEqual(con["will_topic"], "haus/matter/status")
        self.assertEqual(con["will_msg"], "offline")
        self.assertTrue(con["will_retain"])

    def test_wertaenderung_wird_gesendet_nur_bei_aenderung(self):
        n = len(self.broker.msgs)
        with self.sim.lock:
            self.sim.attrs[1]["1/1026/0"] = 2399
            self.sim.broadcast("attribute_updated", [1, "1/1026/0", 2399])
        self.assertTrue(wait(lambda: self.broker.retained.get("haus/matter/eve-weather/temperatur") == "24.0"))
        neu = [m for m in self.broker.msgs[n:] if "/json" not in m[0]]
        self.assertEqual([m[0] for m in neu], ["haus/matter/eve-weather/temperatur"])

    def test_umbenennen_raeumt_alte_topics(self):
        r = self.api("/api/device", {"id": "n1", "name": "Wetter Balkon", "topic": "", "enabled": True})
        self.assertTrue(r["ok"])
        self.assertTrue(wait(lambda: "haus/matter/wetter-balkon/temperatur" in self.broker.retained))
        self.assertNotIn("haus/matter/eve-weather/temperatur", self.broker.retained)
        self.assertEqual(self.broker.retained["haus/matter/wetter-balkon/name"], "Wetter Balkon")
        # eigenes Topic
        self.api("/api/device", {"id": "n1", "name": "Wetter Balkon", "topic": "aussen/balkon", "enabled": True})
        self.assertTrue(wait(lambda: "haus/matter/aussen/balkon/temperatur" in self.broker.retained))
        self.assertNotIn("haus/matter/wetter-balkon/temperatur", self.broker.retained)
        saved = json.load(open(self.cfg.path, encoding="utf-8"))["devices"]["n1"]
        self.assertEqual(saved, {"name": "Wetter Balkon", "topic": "aussen/balkon"})
        # abschalten
        self.api("/api/device", {"id": "n1", "name": "Wetter Balkon", "topic": "aussen/balkon", "enabled": False})
        self.assertTrue(wait(lambda: not any(t.startswith("haus/matter/aussen/") for t in self.broker.retained)))

    def test_gleiche_namen_bekommen_eindeutige_topics(self):
        self.api("/api/device", {"id": "n3", "name": "Eve Weather", "topic": "", "enabled": True})
        topics = [d["topic"] for d in self.api("/api/data")["devices"]]
        self.assertEqual(len(topics), len(set(topics)))

    def test_kopplung_und_entfernen(self):
        r = self.api("/api/commission", {"code": "12"})
        self.assertFalse(r["ok"])
        self.assertIn("ungültig", r["error"])
        r = self.api("/api/commission", {"code": "3497-011-2332"})
        self.assertTrue(r["ok"])
        r2 = self.api("/api/commission", {"code": "3497-011-2332"})
        self.assertFalse(r2["ok"])
        self.assertTrue(wait(lambda: self.b.commission_state["ok"] is True, 10))
        self.assertTrue(wait(lambda: "haus/matter/eve-door-window/kontakt" in self.broker.retained))
        r = self.api("/api/remove", {"node_id": 6})
        self.assertTrue(r["ok"])
        self.assertTrue(wait(lambda: not any(t.startswith("haus/matter/eve-door-window/") for t in self.broker.retained)))

    def test_kopplung_fehlschlag_mit_hinweis(self):
        self.api("/api/commission", {"code": "00000000000"})
        self.assertTrue(wait(lambda: self.b.commission_state["ok"] is False, 10))
        msg = self.b.commission_state["msg"]
        self.assertTrue(msg.startswith("Kopplung fehlgeschlagen"))
        self.assertEqual(msg.count("Kopplung fehlgeschlagen"), 1)
        self.assertIn("IPv6", msg)

    def test_einstellungen_validierung_und_bool_format(self):
        r = self.api("/api/settings", {"matter": {"url": "http://x"}})
        self.assertFalse(r["ok"])
        s = self.api("/api/settings")
        self.assertNotIn("password", s["mqtt"])
        r = self.api("/api/settings", {"mqtt": {"bool_format": "ON/OFF"}})
        self.assertTrue(r["ok"], r)
        self.assertTrue(wait(lambda: self.broker.retained.get("haus/matter/door-and-window-sensor-p2/kontakt") == "ON"))

    def test_basis_topic_wechsel_raeumt_auf(self):
        r = self.api("/api/settings", {"mqtt": {"base_topic": "neu"}})
        self.assertTrue(r["ok"], r)
        self.assertTrue(wait(lambda: "neu/eve-weather/temperatur" in self.broker.retained))
        self.assertFalse(any(t.startswith("haus/matter/eve") for t in self.broker.retained))

    def test_passwort_und_anmeldefehler(self):
        self.broker.close()
        self.broker = FakeBroker(require_user="u", require_pw="geheim")
        r = self.api("/api/settings", {"mqtt": {"port": self.broker.port, "user": "u", "password": "falsch", "password_changed": True}})
        self.assertTrue(r["ok"])
        self.assertTrue(wait(lambda: "Passwort" in self.b.mqtt.last_error))
        self.api("/api/settings", {"mqtt": {"password": "geheim", "password_changed": True}})
        self.assertTrue(wait(lambda: self.b.mqtt.connected))
        self.assertTrue(wait(lambda: "haus/matter/eve-weather/temperatur" in self.broker.retained))
        # leeres Passwortfeld behält das gespeicherte
        self.api("/api/settings", {"mqtt": {"password": "", "password_changed": False, "republish_s": 60}})
        self.assertEqual(self.cfg.get("mqtt")["password"], "geheim")

    def test_matter_server_weg_und_wieder_da(self):
        # Verbindung kappen: Geräte werden offline gemeldet
        for c in list(self.sim.clients):
            c.sock.shutdown(2)
            c.sock.close()
        self.assertTrue(wait(lambda: self.broker.retained.get("haus/matter/bridge/matter_server") == "getrennt"))
        self.assertTrue(wait(lambda: self.broker.retained.get("haus/matter/eve-weather/verfuegbar") == "offline"))
        self.assertTrue(wait(lambda: self.b.matter.listening, 10))
        self.assertTrue(wait(lambda: self.broker.retained.get("haus/matter/eve-weather/verfuegbar") == "online"))

    def test_broker_neustart_sendet_alles_neu(self):
        self.broker.retained.clear()
        self.broker.kick()
        self.assertTrue(wait(lambda: "haus/matter/eve-weather/temperatur" in self.broker.retained, 10))

    def test_kommandos_ohne_verbindung(self):
        self.b.matter.stop()
        with self.assertRaises(CommandError):
            self.b.matter.command("get_nodes")

    def test_webseite(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
            html = r.read().decode()
        self.assertIn("Matter-MQTT-Bridge", html)
        self.assertIn("vtest", html)


if __name__ == "__main__":
    unittest.main()
