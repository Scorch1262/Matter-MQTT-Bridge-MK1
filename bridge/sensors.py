"""Übersetzt die rohen Matter-Attribute eines Knotens in lesbare Messwerte.

Die Attribute kommen vom Matter Server als Dictionary
{"<endpoint>/<cluster>/<attribut>": wert}. Strukturen können je nach
Server-Version Feldnamen ("energy") oder Feldnummern ("0") als Schlüssel haben;
beides wird unterstützt.
"""
import math
import re

# ---------------------------------------------------------------- Helfer

def _field(d, name, idx):
    if not isinstance(d, dict):
        return None
    for k in (name, str(idx), idx):
        if k in d:
            return d[k]
    return None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _div(n):
    def f(v):
        v = _num(v)
        return None if v is None else v / n
    return f


def _lux(v):
    v = _num(v)
    if v is None:
        return None
    if v <= 0:
        return 0.0
    return 10 ** ((v - 1) / 10000.0)


def _occ(v):
    v = _num(v)
    return None if v is None else bool(int(v) & 1)


def _bool(v):
    return v if isinstance(v, bool) else (None if v is None else bool(v))


def _ident(v):
    return _num(v)


def _level(v):
    v = _num(v)
    return None if v is None else round(v / 254 * 100)


def _energy(v):
    e = _num(_field(v, "energy", 0)) if isinstance(v, dict) else None
    return None if e is None else e / 1_000_000  # mWh -> kWh


def _enum(table):
    def f(v):
        v = _num(v)
        if v is None:
            return None
        return table.get(int(v), f"Wert {int(v)}")
    return f


LUFTQUALITAET = {0: "unbekannt", 1: "gut", 2: "ordentlich", 3: "mäßig", 4: "schlecht", 5: "sehr schlecht", 6: "extrem schlecht"}
ALARM = {0: "normal", 1: "Warnung", 2: "kritisch"}
LADEZUSTAND = {0: "unbekannt", 1: "lädt", 2: "voll", 3: "lädt nicht"}

# Gerätetypen (Descriptor-Cluster 0x001D, Attribut 0)
DT_CONTACT = 0x0015
DT_LEAK = 0x0043
DT_RAIN = 0x0044

# (Cluster, Attribut) -> (Schlüssel, Bezeichnung, Einheit, Umrechnung, Nachkommastellen, Art)
DEFS = {
    (0x0402, 0): ("temperatur", "Temperatur", "°C", _div(100), 1, "num"),
    (0x0405, 0): ("luftfeuchte", "Luftfeuchte", "%", _div(100), 1, "num"),
    (0x0403, 0): ("luftdruck", "Luftdruck", "hPa", _ident, 0, "num"),
    (0x0400, 0): ("helligkeit", "Helligkeit", "lx", _lux, 0, "num"),
    (0x0404, 0): ("durchfluss", "Durchfluss", "m³/h", _div(10), 1, "num"),
    (0x0406, 0): ("anwesenheit", "Anwesenheit", "", _occ, 0, "bool"),
    (0x0045, 0): ("zustand", "Zustand", "", _bool, 0, "bool"),  # wird je Gerätetyp umbenannt
    (0x002F, 12): ("batterie", "Batterie", "%", _div(2), 0, "num"),
    (0x002F, 11): ("batteriespannung", "Batteriespannung", "V", _div(1000), 2, "num"),
    (0x002F, 26): ("ladezustand", "Ladezustand", "", _enum(LADEZUSTAND), 0, "text"),
    (0x040D, 0): ("co2", "CO₂", "ppm", _ident, 0, "num"),
    (0x040C, 0): ("co", "CO", "ppm", _ident, 1, "num"),
    (0x0413, 0): ("no2", "NO₂", "ppm", _ident, 2, "num"),
    (0x0415, 0): ("ozon", "Ozon", "ppm", _ident, 2, "num"),
    (0x042A, 0): ("pm25", "Feinstaub PM2.5", "µg/m³", _ident, 1, "num"),
    (0x042B, 0): ("formaldehyd", "Formaldehyd", "ppm", _ident, 2, "num"),
    (0x042C, 0): ("pm1", "Feinstaub PM1", "µg/m³", _ident, 1, "num"),
    (0x042D, 0): ("pm10", "Feinstaub PM10", "µg/m³", _ident, 1, "num"),
    (0x042E, 0): ("tvoc", "TVOC", "ppb", _ident, 0, "num"),
    (0x042F, 0): ("radon", "Radon", "Bq/m³", _ident, 0, "num"),
    (0x005B, 0): ("luftqualitaet", "Luftqualität", "", _enum(LUFTQUALITAET), 0, "text"),
    (0x005C, 1): ("rauch", "Rauchalarm", "", _enum(ALARM), 0, "text"),
    (0x005C, 2): ("co_alarm", "CO-Alarm", "", _enum(ALARM), 0, "text"),
    (0x0006, 0): ("schalter", "Schalter", "", _bool, 0, "bool"),
    (0x0008, 0): ("stufe", "Helligkeitsstufe", "%", _level, 0, "num"),
    (0x0201, 0): ("raumtemperatur", "Raumtemperatur", "°C", _div(100), 1, "num"),
    (0x0201, 18): ("solltemperatur", "Solltemperatur", "°C", _div(100), 1, "num"),
    (0x0090, 8): ("leistung", "Leistung", "W", _div(1000), 1, "num"),
    (0x0090, 4): ("spannung", "Spannung", "V", _div(1000), 1, "num"),
    (0x0090, 5): ("strom", "Strom", "A", _div(1000), 3, "num"),
    (0x0091, 1): ("energie", "Energie", "kWh", _energy, 3, "num"),
}

# Anzeige-Reihenfolge innerhalb eines Geräts (Rest danach, Batterie zuletzt)
ORDER = ["temperatur", "raumtemperatur", "solltemperatur", "luftfeuchte", "luftdruck", "co2", "luftqualitaet",
         "pm25", "pm10", "pm1", "tvoc", "kontakt", "wasser", "regen", "zustand", "anwesenheit", "helligkeit",
         "schalter", "stufe", "leistung", "energie", "spannung", "strom", "rauch", "co_alarm"]
LAST = ["batterie", "batteriespannung", "ladezustand"]


def _rank(key):
    if key in ORDER:
        return ORDER.index(key)
    if key in LAST:
        return 100 + LAST.index(key)
    return 50

CLUSTER_NAMES = {
    0x0402: "Temperatur", 0x0405: "Luftfeuchte", 0x0403: "Luftdruck", 0x0400: "Helligkeit",
    0x0406: "Anwesenheit", 0x0045: "Binärzustand", 0x002F: "Stromversorgung", 0x040D: "CO₂",
    0x005B: "Luftqualität", 0x0006: "Ein/Aus", 0x0008: "Dimmer", 0x0201: "Thermostat",
    0x0090: "Leistungsmessung", 0x0091: "Energiemessung", 0x005C: "Rauch/CO-Melder",
}

_UML = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue"})


def slugify(text):
    s = (text or "").translate(_UML).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "geraet"


def topic_part(text):
    """Bereinigt einen vom Nutzer vergebenen Topic-Teil (keine Wildcards, kein führendes /)."""
    s = (text or "").strip().replace("#", "").replace("+", "")
    s = re.sub(r"/+", "/", s).strip("/")
    return s


def fmt(value, decimals):
    if value is None:
        return None
    if isinstance(value, bool) or isinstance(value, str):
        return value
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if decimals <= 0:
        return int(round(value))
    return round(float(value), decimals)


# ---------------------------------------------------------------- Auswertung

def _parse_key(k):
    try:
        ep, cl, at = k.split("/")
        return int(ep), int(cl), int(at)
    except (ValueError, AttributeError):
        return None


def _device_types(attrs, ep):
    out = set()
    lst = attrs.get(f"{ep}/29/0")
    if isinstance(lst, list):
        for e in lst:
            t = _num(_field(e, "deviceType", 0))
            if t is not None:
                out.add(int(t))
    return out


def analyse_node(node):
    """Zerlegt einen Matter-Knoten in ein oder mehrere Geräte mit Messwerten.

    Rückgabe: Liste von dicts mit id, node_id, endpoint, name_auto, vendor,
    product, available, bridged, values[]
    """
    attrs = node.get("attributes") or {}
    node_id = node.get("node_id")
    parsed = {}
    endpoints = set()
    clusters = {}
    for k, v in attrs.items():
        p = _parse_key(k)
        if not p:
            continue
        parsed[p] = v
        endpoints.add(p[0])
        clusters.setdefault(p[0], set()).add(p[1])

    # Bridge: Endpunkte mit "Bridged Device Basic Information" (0x0039) sind eigene Geräte
    owner = {}
    bridged_roots = sorted(ep for ep in endpoints if 0x0039 in clusters.get(ep, ()))
    for root in bridged_roots:
        owner[root] = root
        parts = attrs.get(f"{root}/29/3")
        if isinstance(parts, list):
            for child in parts:
                if isinstance(child, int):
                    owner.setdefault(child, root)

    vendor = attrs.get("0/40/1") or ""
    product = attrs.get("0/40/3") or ""
    label = attrs.get("0/40/5") or ""
    available = bool(node.get("available", True))

    devices = {}

    def dev_for(ep):
        root = owner.get(ep)
        key = f"n{node_id}" if root is None else f"n{node_id}e{root}"
        if key not in devices:
            if root is None:
                auto = label or product or f"Gerät {node_id}"
                d = dict(id=key, node_id=node_id, endpoint=None, name_auto=auto, vendor=vendor,
                         product=product, available=available, bridged=False, values=[])
            else:
                blabel = attrs.get(f"{root}/57/5") or ""
                bprod = attrs.get(f"{root}/57/3") or ""
                reach = attrs.get(f"{root}/57/17")
                auto = blabel or bprod or f"Gerät {node_id}.{root}"
                d = dict(id=key, node_id=node_id, endpoint=root, name_auto=auto,
                         vendor=attrs.get(f"{root}/57/1") or vendor, product=bprod or product,
                         available=available and (reach is not False), bridged=True, values=[])
            devices[key] = d
        return devices[key]

    if not bridged_roots:
        dev_for(0)  # normales Gerät immer anzeigen, auch ohne bekannte Messwerte
    for root in bridged_roots:
        dev_for(root)  # jedes Gerät hinter einer Bridge anzeigen

    for (ep, cl, at), raw in sorted(parsed.items()):
        d = DEFS.get((cl, at))
        if not d:
            continue
        key, label_txt, unit, conv, dec, kind = d
        if cl == 0x0045:
            types = _device_types(attrs, ep)
            if DT_CONTACT in types:
                key, label_txt = "kontakt", "Kontakt"
            elif DT_LEAK in types:
                key, label_txt = "wasser", "Wassermelder"
            elif DT_RAIN in types:
                key, label_txt = "regen", "Regen"
        if cl == 0x0201 and at == 0 and (ep, 0x0402, 0) in parsed:
            continue  # Thermostat mit eigenem Temperaturfühler: nicht doppelt
        try:
            val = fmt(conv(raw), dec)
        except Exception:
            val = None
        dev = dev_for(ep)
        dev["values"].append(dict(key=key, label=label_txt, unit=unit, value=val, kind=kind,
                                  endpoint=ep, cluster=cl, attribute=at, path=f"{ep}/{cl}/{at}"))

    # Doppelte Schlüssel innerhalb eines Geräts eindeutig machen (z. B. zwei Temperaturfühler)
    for dev in devices.values():
        dev["values"].sort(key=lambda v: (_rank(v["key"]), v["endpoint"]))
        seen = {}
        for v in dev["values"]:
            seen[v["key"]] = seen.get(v["key"], 0) + 1
        for v in dev["values"]:
            if seen[v["key"]] > 1:
                v["key"] = f"{v['key']}_{v['endpoint']}"
                v["label"] = f"{v['label']} (EP {v['endpoint']})"
    return list(devices.values())


def node_info(node):
    attrs = node.get("attributes") or {}
    return dict(
        node_id=node.get("node_id"),
        vendor=attrs.get("0/40/1") or "",
        vendor_id=attrs.get("0/40/2"),
        product=attrs.get("0/40/3") or "",
        product_id=attrs.get("0/40/4"),
        label=attrs.get("0/40/5") or "",
        sw=attrs.get("0/40/10") or "",
        serial=attrs.get("0/40/15") or "",
        available=bool(node.get("available", True)),
        is_bridge=bool(node.get("is_bridge", False)),
        commissioned=node.get("date_commissioned") or "",
        last_interview=node.get("last_interview") or "",
        thread="0/53/0" in attrs,
        wifi="0/54/0" in attrs,
    )
