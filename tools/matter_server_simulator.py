"""Simulator für die WebSocket-API des Matter Servers – zum Testen ohne echte Geräte.

Start:   python tools/matter_server_simulator.py [port]      (Standard 5580)
In der Bridge dann ws://localhost:5580/ws eintragen.

Bietet einige Beispielgeräte (Wetter-, Bewegungs-, Luftgüte-Sensor, Zwischenstecker,
Bridge mit zwei Teilgeräten), ändert regelmäßig Messwerte und simuliert die Kopplung:
jeder 11-stellige Code ausser 00000000000 koppelt einen Tür-/Fenstersensor.
"""
import base64
import hashlib
import json
import math
import random
import socket
import struct
import sys
import threading
import time

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def basic(vendor, product, label="", sw="1.0.0", serial="SIM0001", thread=True):
    a = {"0/40/1": vendor, "0/40/2": 4874, "0/40/3": product, "0/40/4": 77, "0/40/5": label,
         "0/40/10": sw, "0/40/15": serial, "0/29/0": [{"0": 22, "1": 1}]}
    a["0/53/0" if thread else "0/54/0"] = 11 if thread else None
    return a


def make_nodes():
    nodes = {}
    a = basic("Eve Systems", "Eve Weather", sw="3.2.1", serial="EVW-4711")
    a.update({"1/29/0": [{"0": 770, "1": 1}], "1/1026/0": 2143, "1/1029/0": 5480, "1/1027/0": 1013,
              "1/47/12": 172, "1/47/11": 2950})
    nodes[1] = a
    a = basic("Aqara", "Hub M2", sw="4.1.5", serial="AQH-2201", thread=False)
    a.update({"0/29/3": [1, 2, 3, 4],
              "1/29/0": [{"0": 14, "1": 1}], "1/29/3": [2, 3, 4],
              "2/29/0": [{"0": 19, "1": 1}, {"0": 21, "1": 1}], "2/57/3": "Door and Window Sensor P2",
              "2/57/5": "", "2/57/1": "Aqara", "2/57/17": True, "2/69/0": True, "2/47/12": 186,
              "3/29/0": [{"0": 19, "1": 1}, {"0": 770, "1": 1}, {"0": 775, "1": 1}], "3/57/3": "Temperature and Humidity Sensor",
              "3/57/5": "", "3/57/1": "Aqara", "3/57/17": True, "3/1026/0": 2268, "3/1029/0": 6120, "3/47/12": 140,
              "4/29/0": [{"0": 19, "1": 1}], "4/57/3": "Water Leak Sensor", "4/57/1": "Aqara", "4/57/17": True})
    a["5/29/0"] = [{"0": 67, "1": 1}]
    a["4/29/3"] = [5]
    a["5/69/0"] = False
    a["4/47/12"] = 200
    nodes[2] = a
    a = basic("Eve Systems", "Eve Motion", sw="3.1.0", serial="EVM-0815")
    a.update({"1/29/0": [{"0": 263, "1": 1}], "1/1030/0": 0, "2/29/0": [{"0": 262, "1": 1}], "2/1024/0": 23011,
              "1/47/12": 120})
    nodes[3] = a
    a = basic("Eve Systems", "Eve Energy", sw="3.5.0", serial="EVE-1234")
    a.update({"1/29/0": [{"0": 266, "1": 1}], "1/6/0": True, "2/144/8": 61250, "2/144/4": 230400,
              "2/144/5": 412, "2/145/1": {"0": 18234567000}})
    nodes[4] = a
    a = basic("Sim Labs", "Air Quality Monitor", sw="2.0.4", serial="AQM-99", thread=False)
    a.update({"1/29/0": [{"0": 44, "1": 1}], "1/91/0": 1, "1/1037/0": 612.0, "1/1066/0": 6.4,
              "1/1070/0": 145.0, "1/1026/0": 2081, "1/1029/0": 4410})
    nodes[5] = a
    return nodes


class Sim:
    def __init__(self):
        self.attrs = make_nodes()
        self.available = {n: True for n in self.attrs}
        self.clients = []
        self.lock = threading.Lock()
        self.next_id = 6

    def node(self, nid):
        return {"node_id": nid, "date_commissioned": "2026-11-28T08:00:00", "last_interview": "2026-11-28T08:00:00",
                "interview_version": 6, "available": self.available[nid], "is_bridge": nid == 2,
                "attributes": self.attrs[nid], "attribute_subscriptions": []}

    def broadcast(self, ev, data):
        msg = json.dumps({"event": ev, "data": data})
        for c in list(self.clients):
            if c.listening:
                c.send(msg)

    def ticker(self):
        t0 = time.time()
        while True:
            time.sleep(2)
            t = time.time() - t0
            with self.lock:
                upd = [
                    (1, "1/1026/0", int(2143 + 60 * math.sin(t / 40) + random.randint(-3, 3))),
                    (1, "1/1029/0", int(5480 + 200 * math.sin(t / 55))),
                    (2, "3/1026/0", int(2268 + 40 * math.sin(t / 30))),
                    (5, "1/1037/0", round(612 + 80 * math.sin(t / 25), 1)),
                    (4, "2/144/8", int(61250 + random.randint(-1500, 1500))),
                ]
                if random.random() < 0.15:
                    upd.append((3, "1/1030/0", random.choice([0, 1])))
                if random.random() < 0.08:
                    upd.append((2, "2/69/0", not self.attrs[2]["2/69/0"]))
                for nid, path, val in upd:
                    if nid in self.attrs:
                        self.attrs[nid][path] = val
                        self.broadcast("attribute_updated", [nid, path, val])


class Conn:
    def __init__(self, sim, sock):
        self.sim, self.sock = sim, sock
        self.listening = False
        self.wlock = threading.Lock()

    def send(self, text):
        data = text.encode()
        n = len(data)
        hdr = b"\x81" + (bytes([n]) if n < 126 else (b"\x7e" + struct.pack("!H", n) if n < 65536 else b"\x7f" + struct.pack("!Q", n)))
        try:
            with self.wlock:
                self.sock.sendall(hdr + data)
        except OSError:
            pass

    def recv_exact(self, n):
        b = b""
        while len(b) < n:
            c = self.sock.recv(n - len(b))
            if not c:
                raise ConnectionError
            b += c
        return b

    def run(self):
        req = b""
        while b"\r\n\r\n" not in req:
            c = self.sock.recv(4096)
            if not c:
                return
            req += c
        key = ""
        for line in req.decode(errors="replace").split("\r\n"):
            if line.lower().startswith("sec-websocket-key:"):
                key = line.split(":", 1)[1].strip()
        if not key:
            self.sock.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
            return
        acc = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
        self.sock.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Accept: {acc}\r\n\r\n").encode())
        self.sim.clients.append(self)
        self.send(json.dumps({"fabric_id": 2, "compressed_fabric_id": 11223344556677889900, "schema_version": 11,
                              "min_supported_schema_version": 9, "sdk_version": "2025.7.0 (simuliert)",
                              "wifi_credentials_set": False, "thread_credentials_set": False, "bluetooth_enabled": False}))
        try:
            while True:
                b1, b2 = self.recv_exact(2)
                op, n = b1 & 0x0F, b2 & 0x7F
                if n == 126:
                    n = struct.unpack("!H", self.recv_exact(2))[0]
                elif n == 127:
                    n = struct.unpack("!Q", self.recv_exact(8))[0]
                mask = self.recv_exact(4) if b2 & 0x80 else b"\0\0\0\0"
                p = bytes(x ^ mask[i % 4] for i, x in enumerate(self.recv_exact(n)))
                if op == 8:
                    return
                if op == 9:
                    with self.wlock:
                        self.sock.sendall(b"\x8a" + bytes([len(p)]) + p)
                    continue
                if op == 1:
                    self.handle(json.loads(p.decode()))
        except (ConnectionError, OSError, ValueError):
            pass
        finally:
            if self in self.sim.clients:
                self.sim.clients.remove(self)
            self.sock.close()

    def reply(self, mid, result=None, error=None, details=""):
        m = {"message_id": mid}
        if error is None:
            m["result"] = result
        else:
            m["error_code"], m["details"] = error, details
        self.send(json.dumps(m))

    def handle(self, msg):
        mid, cmd, args = msg.get("message_id"), msg.get("command"), msg.get("args") or {}
        s = self.sim
        with s.lock:
            if cmd == "start_listening":
                self.listening = True
                return self.reply(mid, [s.node(n) for n in s.attrs])
            if cmd == "get_nodes":
                return self.reply(mid, [s.node(n) for n in s.attrs])
            if cmd == "get_node":
                nid = args.get("node_id")
                return self.reply(mid, s.node(nid)) if nid in s.attrs else self.reply(mid, error=3, details="Node not found")
            if cmd == "remove_node":
                nid = args.get("node_id")
                if nid not in s.attrs:
                    return self.reply(mid, error=3, details="Node not found")
                del s.attrs[nid]
                self.reply(mid, None)
                return s.broadcast("node_removed", nid)
            if cmd == "interview_node":
                nid = args.get("node_id")
                self.reply(mid, None)
                return s.broadcast("node_updated", s.node(nid)) if nid in s.attrs else None
        if cmd == "commission_with_code":
            code = str(args.get("code", ""))

            def later():
                time.sleep(4)
                if code.strip("0") == "":
                    return self.reply(mid, error=6, details="Commissioning failed: device did not respond (PASE timeout)")
                with s.lock:
                    nid = s.next_id
                    s.next_id += 1
                    a = basic("Eve Systems", "Eve Door & Window", serial=f"EVD-{nid:04d}")
                    a.update({"1/29/0": [{"0": 21, "1": 1}], "1/69/0": True, "1/47/12": 196})
                    s.attrs[nid] = a
                    s.available[nid] = True
                    node = s.node(nid)
                self.reply(mid, node)
                s.broadcast("node_added", node)
            return threading.Thread(target=later, daemon=True).start()
        self.reply(mid, error=2, details=f"Unknown command {cmd}")


def start(port=5580, host="0.0.0.0", ticker=True):
    """Startet den Simulator im Hintergrund. Rückgabe: (Sim, tatsächlicher Port)."""
    sim = Sim()
    if ticker:
        threading.Thread(target=sim.ticker, daemon=True).start()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(8)

    def accept():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            threading.Thread(target=Conn(sim, c).run, daemon=True).start()
    threading.Thread(target=accept, daemon=True).start()
    sim.server = srv
    return sim, srv.getsockname()[1]


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5580
    start(port)
    print(f"Matter-Server-Simulator läuft: ws://localhost:{port}/ws  (Strg+C beendet)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
