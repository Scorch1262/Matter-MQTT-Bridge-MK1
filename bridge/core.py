"""Verbindet Matter Server, Messwert-Auswertung und MQTT."""
import collections
import json
import threading
import time

from .config import BOOL_FORMATS
from .matter import CommandError, MatterClient
from .mqtt import MqttClient
from .sensors import analyse_node, node_info, slugify, topic_part

HIST_STEP = 60        # höchstens ein Verlaufspunkt pro Minute
HIST_MAX = 24 * 60    # 24 Stunden


class Bridge:
    def __init__(self, cfg, version):
        self.cfg = cfg
        self.version = version
        self.started = time.time()
        self.logbuf = collections.deque(maxlen=300)
        self.lock = threading.RLock()
        self.devices = {}            # dev_id -> device dict (mit Topics)
        self.published = {}          # topic -> payload (zuletzt gesendet)
        self.dev_topics = {}         # dev_id -> set(topic)
        self.history = {}            # "dev_id/key" -> deque[(ts, wert)]
        self.commission_state = {"busy": False, "msg": "", "ok": None, "ts": 0}
        self.mqtt = MqttClient(log=self.log)
        self.mqtt.on_connect(self._on_mqtt_connect)
        self.matter = MatterClient(log=self.log, on_change=self._on_nodes_changed)
        self._stop = threading.Event()
        self._tick = threading.Thread(target=self._ticker, name="tick", daemon=True)

    # ------------------------------------------------------------ Lebenszyklus
    def start(self):
        if self.cfg.load_error:
            self.log(self.cfg.load_error)
        self.apply_matter()
        self.apply_mqtt()
        self._tick.start()

    def stop(self):
        self._stop.set()
        self.matter.stop()
        self.mqtt.stop()

    def apply_matter(self):
        self.matter.configure(self.cfg.get("matter")["url"])

    def apply_mqtt(self):
        m = self.cfg.get("mqtt")
        with self.lock:
            self.published.clear()
        self.mqtt.configure(dict(
            host=m["host"].strip(), port=m["port"], user=m["user"], password=m["password"],
            tls=m["tls"], client_id=m["client_id"] or "matter-mqtt-bridge",
            will_topic=self.base() + "/status" if m["host"].strip() else "",
        ))

    def log(self, text):
        line = time.strftime("%d.%m. %H:%M:%S ") + str(text)
        self.logbuf.append(line)
        print(line, flush=True)

    def base(self):
        return topic_part(self.cfg.get("mqtt")["base_topic"]) or "matter"

    # ------------------------------------------------------------ Geräte
    def _on_nodes_changed(self, node_ids):
        nodes = {n["node_id"]: n for n in self.matter.snapshot() if "node_id" in n}
        with self.lock:
            for nid in node_ids:
                for did in [d for d, dev in self.devices.items() if dev["node_id"] == nid]:
                    if nid not in nodes:
                        self._clear_device_topics(did)
                        self.devices.pop(did, None)
                if nid in nodes:
                    info = node_info(nodes[nid])
                    for dev in analyse_node(nodes[nid]):
                        dev["info"] = info
                        self.devices[dev["id"]] = dev
                    # verschwundene Teilgeräte (Bridge) entfernen
                    keep = {d["id"] for d in analyse_node(nodes[nid])}
                    for did in [d for d, dev in self.devices.items() if dev["node_id"] == nid and d not in keep]:
                        self._clear_device_topics(did)
                        self.devices.pop(did, None)
            self._assign_topics()
            self._record_history()
            self._publish_all()

    def _assign_topics(self):
        used = set()
        for did in sorted(self.devices, key=lambda d: (self.devices[d]["node_id"], self.devices[d]["endpoint"] or 0)):
            dev = self.devices[did]
            c = self.cfg.device(did)
            dev["name"] = c.get("name") or dev["name_auto"]
            dev["enabled"] = c.get("enabled", True)
            t = topic_part(c.get("topic", "")) or slugify(dev["name"])
            if t in used:
                t = f"{t}-{dev['node_id']}" + (f"-{dev['endpoint']}" if dev["endpoint"] else "")
            used.add(t)
            dev["topic"] = t
            for v in dev["values"]:
                v["topic"] = f"{self.base()}/{t}/{v['key']}"

    def _record_history(self):
        now = time.time()
        for did, dev in self.devices.items():
            for v in dev["values"]:
                if v["kind"] != "num" or v["value"] is None:
                    continue
                h = self.history.setdefault(f"{did}/{v['key']}", collections.deque(maxlen=HIST_MAX))
                if h and now - h[-1][0] < HIST_STEP:
                    h[-1] = (h[-1][0], v["value"])
                else:
                    h.append((now, v["value"]))

    # ------------------------------------------------------------ MQTT
    def _payload(self, v):
        val = v["value"]
        if val is None:
            return ""
        if isinstance(val, bool):
            on, off = BOOL_FORMATS.get(self.cfg.get("mqtt")["bool_format"], ("true", "false"))
            return on if val else off
        return str(val)

    def _pub(self, did, topic, payload, force=False):
        m = self.cfg.get("mqtt")
        if not force and self.published.get(topic) == payload:
            return
        if self.mqtt.publish(topic, payload, retain=m["retain"]):
            self.published[topic] = payload
            if did:
                self.dev_topics.setdefault(did, set()).add(topic)

    def _publish_all(self, force=False):
        if not self.mqtt.connected:
            return
        m = self.cfg.get("mqtt")
        base = self.base()
        self._pub(None, f"{base}/status", "online", force)
        self._pub(None, f"{base}/bridge/matter_server", "verbunden" if self.matter.listening else "getrennt", force)
        self._pub(None, f"{base}/bridge/version", self.version, force)
        for did, dev in self.devices.items():
            if not dev.get("enabled", True):
                continue
            # alte Topics nach Umbenennung räumen
            current = {v["topic"] for v in dev["values"]} | {f"{base}/{dev['topic']}/{x}" for x in ("verfuegbar", "name", "json")}
            for old in list(self.dev_topics.get(did, ())):
                if old not in current:
                    self.mqtt.publish(old, b"", retain=True)
                    self.dev_topics[did].discard(old)
                    self.published.pop(old, None)
            self._pub(did, f"{base}/{dev['topic']}/verfuegbar", "online" if dev["available"] else "offline", force)
            self._pub(did, f"{base}/{dev['topic']}/name", dev["name"], force)
            js = {"name": dev["name"], "verfuegbar": dev["available"]}
            for v in dev["values"]:
                if v["value"] is None:
                    continue
                self._pub(did, v["topic"], self._payload(v), force)
                js[v["key"]] = v["value"]
            if m["json_topic"]:
                self._pub(did, f"{base}/{dev['topic']}/json", json.dumps(js, ensure_ascii=False), force)

    def _clear_device_topics(self, did):
        for t in list(self.dev_topics.get(did, ())):
            self.mqtt.publish(t, b"", retain=True)
            self.published.pop(t, None)
        self.dev_topics.pop(did, None)

    def _on_mqtt_connect(self):
        with self.lock:
            self.published.clear()
            self._publish_all(force=True)

    def _ticker(self):
        last_full = time.time()
        last_ms = None
        while not self._stop.wait(1):
            with self.lock:
                ms = self.matter.listening
                if ms != last_ms:
                    last_ms = ms
                    self._publish_all()
                rep = int(self.cfg.get("mqtt").get("republish_s") or 0)
                if rep > 0 and time.time() - last_full >= rep:
                    last_full = time.time()
                    self._publish_all(force=True)

    # ------------------------------------------------------------ Aktionen aus der Weboberfläche
    def rename(self, did, name, topic, enabled):
        with self.lock:
            dev = self.devices.get(did)
            if not dev:
                raise ValueError("Gerät nicht gefunden")
            name = (name or "").strip()
            topic = topic_part(topic)
            if topic and len(topic) > 120:
                raise ValueError("Topic zu lang")
            if enabled is False and dev.get("enabled", True):
                self._clear_device_topics(did)
            self.cfg.set_device(
                did,
                name=name if name and name != dev["name_auto"] else None,
                topic=topic if topic and topic != slugify(name or dev["name_auto"]) else None,
                enabled=None if enabled is not False else False,
            )
            self._assign_topics()
            self._publish_all()

    def start_commission(self, code, network_only=True):
        MatterClient.normalize_code(code)  # Fehler sofort melden
        if not self.matter.listening:
            raise CommandError("Nicht mit dem Matter Server verbunden")
        with self.lock:
            if self.commission_state["busy"]:
                raise CommandError("Es läuft bereits eine Kopplung")
            self.commission_state = {"busy": True, "msg": "Kopplung läuft – das kann bis zu 2 Minuten dauern …", "ok": None, "ts": time.time()}

        def run():
            try:
                self.log("Kopplung gestartet")
                res = self.matter.commission(code, network_only)
                nid = res.get("node_id") if isinstance(res, dict) else None
                msg = f"Gerät erfolgreich gekoppelt (Knoten {nid})" if nid is not None else "Gerät erfolgreich gekoppelt"
                self.commission_state = {"busy": False, "msg": msg, "ok": True, "ts": time.time()}
                self.log(msg)
            except CommandError as e:
                txt = str(e)
                if not txt.startswith("Kopplung fehlgeschlagen"):
                    txt = "Kopplung fehlgeschlagen: " + txt
                low = txt.lower()
                if "timeout" in low or "timed out" in low or "zeitüberschreitung" in low or "not respond" in low:
                    txt += " – Ist der Code noch gültig (ca. 15 min)? Hat der Matter-Server-Rechner IPv6 im selben Netz wie der HomePod/Apple TV?"
                self.commission_state = {"busy": False, "msg": txt, "ok": False, "ts": time.time()}
                self.log(txt)
        threading.Thread(target=run, name="commission", daemon=True).start()

    def remove_node(self, node_id):
        self.matter.remove_node(node_id)
        self.log(f"Knoten {node_id} aus der Bridge-Fabric entfernt")

    # ------------------------------------------------------------ Status für die Weboberfläche
    def state(self):
        si = self.matter.server_info or {}
        with self.lock:
            devs = []
            for did, dev in sorted(self.devices.items(), key=lambda x: x[1].get("name", "").lower()):
                d = {k: dev[k] for k in ("id", "node_id", "endpoint", "name", "name_auto", "vendor", "product",
                                         "available", "bridged", "topic", "enabled")}
                d["info"] = dev.get("info", {})
                d["values"] = []
                for v in dev["values"]:
                    vv = dict(v)
                    vv["payload"] = self._payload(v)
                    h = self.history.get(f"{did}/{v['key']}")
                    vv["hist"] = [p[1] for p in h] if h else []
                    d["values"].append(vv)
                devs.append(d)
            m = self.cfg.get("mqtt")
        return {
            "version": self.version,
            "uptime": int(time.time() - self.started),
            "base_topic": self.base(),
            "matter": {
                "url": self.matter.url,
                "connected": self.matter.connected,
                "listening": self.matter.listening,
                "error": self.matter.last_error,
                "events": self.matter.events,
                "nodes": len(self.matter.nodes),
                "fabric_id": si.get("fabric_id"),
                "compressed_fabric_id": si.get("compressed_fabric_id"),
                "sdk_version": si.get("sdk_version"),
                "schema_version": si.get("schema_version"),
                "thread_set": si.get("thread_credentials_set"),
                "wifi_set": si.get("wifi_credentials_set"),
                "bluetooth": si.get("bluetooth_enabled"),
            },
            "mqtt": {
                "host": m["host"], "port": m["port"],
                "connected": self.mqtt.connected,
                "error": self.mqtt.last_error,
                "sent": self.mqtt.sent,
            },
            "commission": dict(self.commission_state),
            "devices": devs,
            "log": list(self.logbuf)[-120:],
        }
