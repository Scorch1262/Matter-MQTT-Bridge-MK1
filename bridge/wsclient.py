"""Schlanker WebSocket-Client (RFC 6455) nur mit der Python-Standardbibliothek.

Reicht für die JSON-API des Matter Servers: Text-Frames, Fragmentierung,
Ping/Pong, Close. Kein TLS nötig (ws://), wss:// wird aber unterstützt.
"""
import base64
import os
import socket
import ssl
import struct
import threading
from urllib.parse import urlparse

OP_CONT, OP_TEXT, OP_BIN, OP_CLOSE, OP_PING, OP_PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA


class WebSocketError(Exception):
    pass


class WebSocketClient:
    def __init__(self, url, timeout=10.0):
        self.url = url
        self.timeout = timeout
        self.sock = None
        self._send_lock = threading.Lock()
        self._buf = b""

    # ------------------------------------------------------------ Verbindung
    def connect(self):
        u = urlparse(self.url)
        if u.scheme not in ("ws", "wss"):
            raise WebSocketError("Adresse muss mit ws:// beginnen")
        host = u.hostname
        if not host:
            raise WebSocketError("Keine Host-Adresse angegeben")
        port = u.port or (443 if u.scheme == "wss" else 80)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        try:
            sock = socket.create_connection((host, port), timeout=self.timeout)
        except socket.gaierror:
            raise WebSocketError(f"Host {host} nicht gefunden")
        except (ConnectionRefusedError, OSError) as e:
            raise WebSocketError(f"Keine Verbindung zu {host}:{port} ({_os_text(e)})")
        if u.scheme == "wss":
            ctx = ssl.create_default_context()
            sock = ctx.wrap_socket(sock, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        hosthdr = f"[{host}]" if ":" in host else host
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {hosthdr}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(4096)
            if not chunk:
                sock.close()
                raise WebSocketError("Gegenstelle hat den Handshake abgebrochen")
            head += chunk
            if len(head) > 65536:
                sock.close()
                raise WebSocketError("Ungültige Antwort beim Handshake")
        header, rest = head.split(b"\r\n\r\n", 1)
        status = header.split(b"\r\n", 1)[0].decode(errors="replace")
        if " 101 " not in status + " ":
            sock.close()
            raise WebSocketError(f"Kein WebSocket-Endpunkt (Antwort: {status.strip()})")
        self.sock = sock
        self._buf = rest

    def close(self):
        s, self.sock = self.sock, None
        if s:
            try:
                self._send_frame(OP_CLOSE, struct.pack("!H", 1000), sock=s)
            except Exception:
                pass
            try:
                s.close()
            except Exception:
                pass

    # ------------------------------------------------------------ Senden
    def send_text(self, text):
        self._send_frame(OP_TEXT, text.encode("utf-8"))

    def _send_frame(self, opcode, payload, sock=None):
        sock = sock or self.sock
        if sock is None:
            raise WebSocketError("Nicht verbunden")
        n = len(payload)
        hdr = bytes([0x80 | opcode])
        if n < 126:
            hdr += bytes([0x80 | n])
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack("!H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack("!Q", n)
        mask = os.urandom(4)
        masked = _mask_fast(payload, mask)
        with self._send_lock:
            sock.sendall(hdr + mask + masked)

    # ------------------------------------------------------------ Empfangen
    def _read_exact(self, n):
        while len(self._buf) < n:
            try:
                chunk = self.sock.recv(max(65536, n - len(self._buf)))
            except socket.timeout:
                raise
            if not chunk:
                raise WebSocketError("Verbindung vom Matter Server getrennt")
            self._buf += chunk
        data, self._buf = self._buf[:n], self._buf[n:]
        return data

    def recv_text(self):
        """Liefert die nächste Textnachricht. socket.timeout wird durchgereicht."""
        parts = []
        msg_op = None
        while True:
            b1, b2 = self._read_exact(2)
            fin = b1 & 0x80
            op = b1 & 0x0F
            masked = b2 & 0x80
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._read_exact(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(n) if n else b""
            if mask:
                payload = _mask_fast(payload, mask)
            if op == OP_PING:
                self._send_frame(OP_PONG, payload)
                continue
            if op == OP_PONG:
                continue
            if op == OP_CLOSE:
                raise WebSocketError("Matter Server hat die Verbindung geschlossen")
            if op in (OP_TEXT, OP_BIN):
                msg_op = op
                parts = [payload]
            elif op == OP_CONT:
                parts.append(payload)
            if fin:
                data = b"".join(parts)
                if msg_op == OP_TEXT:
                    return data.decode("utf-8", errors="replace")
                parts = []

    def ping(self):
        self._send_frame(OP_PING, b"mmb")

    def settimeout(self, t):
        if self.sock:
            self.sock.settimeout(t)


def _mask_fast(payload, mask):
    if not payload:
        return b""
    full = (mask * (len(payload) // 4 + 1))[: len(payload)]
    return (int.from_bytes(payload, "big") ^ int.from_bytes(full, "big")).to_bytes(len(payload), "big")


def _os_text(e):
    if isinstance(e, ConnectionRefusedError):
        return "Verbindung abgelehnt – läuft der Matter Server?"
    if isinstance(e, socket.timeout):
        return "Zeitüberschreitung"
    return getattr(e, "strerror", None) or str(e)
