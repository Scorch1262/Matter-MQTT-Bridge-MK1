"""Client für die WebSocket-API des Matter Servers (Open Home Foundation,
früher python-matter-server, Standard: ws://<host>:5580/ws).

Der Matter Server ist ein eigener Matter-Controller (eigene Fabric). Über
Multi-Admin wird ein Gerät, das schon in Apple Home ist, zusätzlich hier
gekoppelt. Dieser Client liest die Knoten und abonniert Attributänderungen.
"""
import itertools
import json
import socket
import threading
import time

from .wsclient import WebSocketClient, WebSocketError

FEHLERCODES = {
    0: "Unbekannter Fehler",
    1: "Ungültiger Befehl",
    2: "Befehl unbekannt",
    3: "Gerät nicht gefunden",
    4: "Gerät nicht erreichbar",
    5: "Gerät antwortet nicht (Zeitüberschreitung)",
    6: "Kopplung fehlgeschlagen",
}


class CommandError(Exception):
    pass


class _Pending:
    def __init__(self):
        self.event = threading.Event()
        self.result = None
        self.error = None


class MatterClient:
    def __init__(self, log=print, on_change=None):
        self.log = log
        self.on_change = on_change or (lambda node_ids: None)
        self.url = ""
        self.ws = None
        self.connected = False
        self.listening = False
        self.last_error = ""
        self.server_info = {}
        self.nodes = {}          # node_id -> node dict
        self.nodes_lock = threading.Lock()
        self.events = 0
        self.connected_since = None
        self._ids = itertools.count(1)
        self._pending = {}
        self._stop = threading.Event()
        self._thread = None

    # ------------------------------------------------------------ Steuerung
    def configure(self, url):
        self.stop()
        self.url = (url or "").strip()
        self._stop.clear()
        with self.nodes_lock:
            self.nodes = {}
        if not self.url:
            self.last_error = "Keine Matter-Server-Adresse eingetragen"
            return
        self._thread = threading.Thread(target=self._run, name="matter", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        ws, self.ws = self.ws, None
        if ws:
            ws.close()
        t = self._thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=3)
        self._thread = None
        self.connected = self.listening = False
        self._fail_pending("Verbindung beendet")

    # ------------------------------------------------------------ Befehle
    def command(self, cmd, args=None, timeout=30):
        ws = self.ws
        if not ws or not self.connected:
            raise CommandError("Nicht mit dem Matter Server verbunden")
        mid = str(next(self._ids))
        p = _Pending()
        self._pending[mid] = p
        msg = {"message_id": mid, "command": cmd}
        if args is not None:
            msg["args"] = args
        try:
            ws.send_text(json.dumps(msg))
        except (OSError, WebSocketError) as e:
            self._pending.pop(mid, None)
            raise CommandError(f"Senden fehlgeschlagen: {e}")
        if not p.event.wait(timeout):
            self._pending.pop(mid, None)
            raise CommandError("Keine Antwort vom Matter Server (Zeitüberschreitung)")
        if p.error:
            raise CommandError(p.error)
        return p.result

    def _command_async(self, cmd, args=None):
        def run():
            try:
                res = self.command(cmd, args)
                if cmd == "get_node" and isinstance(res, dict):
                    self._store_node(res)
            except CommandError as e:
                self.log(f"Matter: {cmd} fehlgeschlagen – {e}")
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def normalize_code(code):
        code = (code or "").strip()
        if not code.upper().startswith("MT:"):
            code = code.replace("-", "").replace(" ", "")
        if not code:
            raise CommandError("Bitte einen Kopplungscode eingeben")
        if not (code.upper().startswith("MT:") or (code.isdigit() and len(code) in (11, 21))):
            raise CommandError("Code ungültig – erwartet wird der 11-stellige Zahlencode aus der Home-App oder ein QR-Code-Text (MT:…)")
        return code

    def commission(self, code, network_only=True):
        code = self.normalize_code(code)
        res = self.command("commission_with_code", {"code": code, "network_only": bool(network_only)}, timeout=300)
        if isinstance(res, dict) and "node_id" in res:
            self._store_node(res)
        return res

    def remove_node(self, node_id):
        self.command("remove_node", {"node_id": int(node_id)}, timeout=60)
        with self.nodes_lock:
            self.nodes.pop(int(node_id), None)
        self.on_change([int(node_id)])

    def interview(self, node_id):
        self.command("interview_node", {"node_id": int(node_id)}, timeout=120)

    def snapshot(self):
        with self.nodes_lock:
            return [dict(n) for n in self.nodes.values()]

    # ------------------------------------------------------------ Intern
    def _fail_pending(self, why):
        for mid, p in list(self._pending.items()):
            p.error = why
            p.event.set()
        self._pending.clear()

    def _store_node(self, node):
        nid = node.get("node_id")
        if nid is None:
            return
        with self.nodes_lock:
            self.nodes[int(nid)] = node
        self.on_change([int(nid)])

    def _run(self):
        delay = 2
        while not self._stop.is_set():
            ws = WebSocketClient(self.url, timeout=8)
            try:
                ws.connect()
                self.ws = ws
                self.connected = True
                self.connected_since = time.time()
                self.last_error = ""
                self.log(f"Matter Server verbunden: {self.url}")
                delay = 2
                self._listen(ws)
            except WebSocketError as e:
                if not self._stop.is_set():
                    if str(e) != self.last_error:
                        self.log(f"Matter Server: {e}")
                    self.last_error = str(e)
            except (OSError, ValueError) as e:
                if not self._stop.is_set():
                    self.last_error = f"Verbindungsfehler: {e}"
                    self.log("Matter Server: " + self.last_error)
            finally:
                self.connected = self.listening = False
                self.connected_since = None
                self._fail_pending("Verbindung zum Matter Server verloren")
                if self.ws is ws:
                    self.ws = None
                ws.close()
                with self.nodes_lock:
                    ids = list(self.nodes)
                    for n in self.nodes.values():
                        n["available"] = False
                if ids:
                    self.on_change(ids)
            if self._stop.wait(delay):
                break
            delay = min(delay * 2, 30)

    def _listen(self, ws):
        ws.settimeout(1.0)
        last_ping = time.time()
        started = False
        info_deadline = time.time() + 5
        while not self._stop.is_set():
            # Ohne Server-Info innerhalb von 5 s trotzdem anfangen zu lauschen
            if not started and time.time() > info_deadline:
                started = True
                self._start_listening()
            try:
                text = ws.recv_text()
            except socket.timeout:
                if time.time() - last_ping > 25:
                    ws.ping()
                    last_ping = time.time()
                continue
            try:
                msg = json.loads(text)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            if "message_id" in msg and ("result" in msg or "error_code" in msg):
                self._handle_result(msg)
            elif "event" in msg:
                self._handle_event(msg["event"], msg.get("data"))
            elif "fabric_id" in msg or "schema_version" in msg:
                self.server_info = msg
                if not started:
                    started = True
                    self._start_listening()

    def _start_listening(self):
        mid = "listen-" + str(next(self._ids))
        p = _Pending()
        self._pending[mid] = p

        def wait():
            if p.event.wait(60) and not p.error and isinstance(p.result, list):
                with self.nodes_lock:
                    self.nodes = {int(n["node_id"]): n for n in p.result if isinstance(n, dict) and "node_id" in n}
                    ids = list(self.nodes)
                self.listening = True
                self.log(f"Matter Server: {len(ids)} Gerät(e) geladen")
                self.on_change(ids)
            elif p.error:
                self.last_error = p.error
                self.log("Matter Server: start_listening fehlgeschlagen – " + p.error)
        threading.Thread(target=wait, daemon=True).start()
        try:
            self.ws.send_text(json.dumps({"message_id": mid, "command": "start_listening"}))
        except (OSError, WebSocketError, AttributeError):
            pass

    def _handle_result(self, msg):
        p = self._pending.pop(str(msg.get("message_id")), None)
        if not p:
            return
        if "error_code" in msg:
            code = msg.get("error_code")
            det = msg.get("details") or ""
            base = FEHLERCODES.get(code, f"Fehler {code}")
            p.error = f"{base}: {det}" if det else base
        else:
            p.result = msg.get("result")
        p.event.set()

    def _handle_event(self, ev, data):
        self.events += 1
        if ev in ("node_added", "node_updated") and isinstance(data, dict):
            self._store_node(data)
        elif ev == "node_removed":
            try:
                nid = int(data)
            except (TypeError, ValueError):
                return
            with self.nodes_lock:
                self.nodes.pop(nid, None)
            self.on_change([nid])
        elif ev == "attribute_updated" and isinstance(data, list) and len(data) == 3:
            nid, path, value = data
            try:
                nid = int(nid)
            except (TypeError, ValueError):
                return
            with self.nodes_lock:
                n = self.nodes.get(nid)
                if n is None:
                    return
                n.setdefault("attributes", {})[path] = value
            self.on_change([nid])
        elif ev in ("endpoint_added", "endpoint_removed") and isinstance(data, dict):
            nid = data.get("node_id")
            if nid is not None:
                self._command_async("get_node", {"node_id": nid})
        elif ev == "server_shutdown":
            self.log("Matter Server fährt herunter")
            raise WebSocketError("Matter Server wurde beendet")
