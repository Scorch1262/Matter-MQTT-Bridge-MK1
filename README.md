# Matter-MQTT-Bridge-MK1 · v1.0.0

Holt Sensorwerte (Temperatur, Luftfeuchte, Luftdruck, Helligkeit, Bewegung, Kontakt, Wassermelder, CO₂, Feinstaub, Leistung, Energie, Batterie …) von **Matter-Geräten, die in Apple Home eingebunden sind**, zeigt sie auf einer **Webseite im Netzwerk** an und sendet **jeden Wert als eigenes MQTT-Topic** an einen Broker.

Die Geräte bleiben in Apple Home. Über **Matter Multi-Admin** bekommen sie zusätzlich eine zweite Steuerung, den Matter Server. An dem hängt diese Bridge.

![Übersicht](docs/screenshot-uebersicht.png)

*Screenshots mit Testdaten aus dem mitgelieferten Simulator.*

---

## So hängt alles zusammen

```
 Sensoren ──Thread/WLAN──► HomePod / Apple TV ──► Apple Home      (bleibt wie es ist)
     │
     └──── Matter (zweite Fabric) ──► Matter Server ──WebSocket──► Matter-MQTT-Bridge ──► MQTT-Broker
                                      (Docker, Linux)              (diese exe)            + Webseite :8098
```

| Teil | Läuft auf | Aufgabe |
|---|---|---|
| **Matter Server** (Open Home Foundation) | Linux-Rechner mit Docker, z. B. Raspberry Pi | ist der eigentliche Matter-Controller und spricht mit den Geräten |
| **Matter-MQTT-Bridge** (dieses Programm) | Windows (exe), Linux oder Raspberry Pi (Python 3) | Webseite, Kopplung, Umrechnung, MQTT |

Der Matter Server braucht Host-Netzwerk und IPv6. Docker Desktop unter Windows kann das nicht zuverlässig, deshalb läuft er auf einem Linux-Rechner. Die Bridge selbst kann auf demselben Linux-Rechner oder auf dem Windows-PC laufen.

---

## 1. Matter Server einrichten

Auf einem Linux-Rechner im selben Netz wie HomePod/Apple TV:

```bash
cd matter-server
docker compose up -d
```

Die Vorlage nutzt `ghcr.io/matter-js/matterjs-server:stable`. Das ist der aktuelle Matter Server der Open Home Foundation, ein direkter Ersatz für den inzwischen eingestellten python-matter-server mit derselben WebSocket-API. Ein vorhandener python-matter-server funktioniert ebenfalls.

**Wer Home Assistant nutzt**, kann dessen Matter Server verwenden. In der Konfiguration des Matter-Server-Add-ons den Port 5580 freigeben, dann `ws://<HA-IP>:5580/ws` eintragen.

**IPv6 ist Pflicht für Thread-Geräte.** Der Rechner mit dem Matter Server muss IPv6 im LAN haben und Router-Advertisements annehmen. Nur so lernt er die Route ins Thread-Netz des HomePods.

## 2. Bridge starten

1. ZIP entpacken und `Matter-MQTT-Bridge-MK1.exe` starten.
2. Beim ersten Start entsteht daneben eine `config.json`. In der Konsole steht die Adresse der Webseite, Standard ist **Port 8098**.
3. Die Webseite öffnen. Unter **Einstellungen** die Adresse des Matter Servers eintragen (`ws://<IP>:5580/ws`) und **Verbindung testen** drücken. Danach den MQTT-Broker eintragen und speichern.

Unter Linux bzw. auf dem Raspberry Pi geht es ohne exe: `python3 app.py` (Python 3.8 oder neuer, keine Zusatzpakete).

## 3. Sensor aus Apple Home koppeln

![Koppeln](docs/screenshot-koppeln.png)

1. In der Home-App den Sensor lange antippen und **Geräteeinstellungen** öffnen.
2. Ganz unten **Kopplungsmodus aktivieren** antippen. Die App zeigt einen 11-stelligen Code, der etwa 15 Minuten gültig ist.
3. Auf der Webseite unter **Koppeln** den Code eintragen und **Koppeln** drücken. Das dauert bis zu zwei Minuten.
4. Unter **Geräte** einen Namen vergeben. Apple Home gibt Namen und Räume nicht an andere Steuerungen weiter, deshalb heißt ein Gerät anfangs nur wie das Produkt, z. B. „Eve Weather“.

Schlägt die Kopplung mit Zeitüberschreitung fehl, ist meist der Code abgelaufen oder IPv6 fehlt (siehe oben).

**Aus Bridge entfernen** löscht das Gerät nur aus der Fabric des Matter Servers. In Apple Home bleibt es erhalten.

---

## MQTT-Topics

Mit dem Basis-Topic `matter` und dem Gerätenamen „Wetter Balkon“:

| Topic | Beispiel | Hinweis |
|---|---|---|
| `matter/wetter-balkon/temperatur` | `21.4` | °C |
| `matter/wetter-balkon/luftfeuchte` | `54.8` | % |
| `matter/wetter-balkon/luftdruck` | `1013` | hPa |
| `matter/wetter-balkon/batterie` | `86` | % |
| `matter/wetter-balkon/verfuegbar` | `online` / `offline` | |
| `matter/wetter-balkon/name` | `Wetter Balkon` | |
| `matter/wetter-balkon/json` | `{"name":"Wetter Balkon","temperatur":21.4,…}` | abschaltbar |
| `matter/status` | `online` / `offline` | Last Will: wird `offline`, wenn die Bridge wegfällt |
| `matter/bridge/matter_server` | `verbunden` / `getrennt` | |
| `matter/bridge/version` | `1.0.0` | |

- Werte sind reine Zahlen mit Punkt als Dezimaltrenner, ohne Einheit.
- Ja/Nein-Werte (`kontakt`, `wasser`, `anwesenheit`, `schalter`) kommen wahlweise als `true/false`, `1/0`, `ON/OFF` oder `an/aus`. `kontakt = true` bedeutet geschlossen.
- Gesendet wird bei jeder Änderung und zusätzlich alle 300 Sekunden komplett. Das Intervall ist einstellbar, 0 schaltet es ab.
- Wird ein Gerät umbenannt, entfernt oder ausgeschaltet, löscht die Bridge seine alten Retained-Topics auf dem Broker.

### Unterstützte Messwerte

| Topic-Endung | Messwert | Matter-Cluster |
|---|---|---|
| `temperatur` | Temperatur °C | 0x0402 |
| `luftfeuchte` | rel. Luftfeuchte % | 0x0405 |
| `luftdruck` | Luftdruck hPa | 0x0403 |
| `helligkeit` | Helligkeit lx | 0x0400 |
| `anwesenheit` | Bewegung / Anwesenheit | 0x0406 |
| `kontakt` / `wasser` / `regen` / `zustand` | Binärzustand (je nach Gerätetyp) | 0x0045 |
| `co2`, `co`, `no2`, `ozon`, `pm1`, `pm25`, `pm10`, `tvoc`, `formaldehyd`, `radon` | Luftgüte-Messwerte | 0x040C–0x042F |
| `luftqualitaet` | Luftqualität als Text (gut … extrem schlecht) | 0x005B |
| `rauch`, `co_alarm` | Rauch-/CO-Melder (normal / Warnung / kritisch) | 0x005C |
| `schalter`, `stufe` | Ein/Aus, Dimmstufe % | 0x0006, 0x0008 |
| `raumtemperatur`, `solltemperatur` | Thermostat | 0x0201 |
| `leistung`, `spannung`, `strom`, `energie` | W, V, A, kWh | 0x0090, 0x0091 |
| `durchfluss` | m³/h | 0x0404 |
| `batterie`, `batteriespannung`, `ladezustand` | Stromversorgung | 0x002F |

Hat ein Gerät denselben Messwert mehrfach, z. B. zwei Temperaturfühler, bekommen die Topics die Endpunktnummer angehängt (`temperatur_1`, `temperatur_3`). Geräte hinter einer Matter-Bridge (z. B. Aqara-Hub) erscheinen als einzelne Geräte.

---

## Konfiguration

Alles lässt sich auf der Webseite einstellen. Die Werte landen in der lesbaren Datei `config.json` neben der exe (Vorlage: `config.beispiel.json`). Eine andere Datei kann als Parameter übergeben werden: `Matter-MQTT-Bridge-MK1.exe D:\pfad\config.json`.

Ändert man den Port der Webseite, öffnet das Programm zuerst den neuen Port und leitet den Browser dann um. Ist der Port belegt, bleibt alles beim Alten.

## Testen ohne echte Geräte

```bash
python tools/matter_server_simulator.py        # simuliert einen Matter Server auf Port 5580
```

Danach in der Bridge `ws://localhost:5580/ws` eintragen. Der Simulator liefert einige Beispielgeräte, ändert regelmäßig Werte und simuliert die Kopplung: Jeder 11-stellige Code koppelt einen Tür-/Fenstersensor, `00000000000` schlägt absichtlich fehl.

Automatische Tests: `python -m unittest discover -s tests -v`

## Build (GitHub Actions)

`.github/workflows/build-exe.yml` führt bei jedem Push die Tests aus und baut die exe mit PyInstaller. Das ZIP enthält exe, README, Beispielkonfiguration, `matter-server/`, `tools/` und `docs/`. Gibt es für die Versionsnummer in `app.py` (`APP_VERSION`) noch keinen Tag, legt der Workflow automatisch ein GitHub-Release an.

## Projektaufbau

```
app.py                     Start, Versionsnummer
bridge/matter.py           Client für die WebSocket-API des Matter Servers
bridge/wsclient.py         WebSocket-Client (Standardbibliothek)
bridge/sensors.py          Matter-Attribute → Messwerte
bridge/mqtt.py             MQTT-3.1.1-Client (Standardbibliothek)
bridge/core.py             Verknüpfung, Topics, Verlauf
bridge/webui.py, page.py   Webserver, API, Oberfläche
matter-server/             Docker-Vorlage für den Matter Server
tools/                     Matter-Server-Simulator
tests/                     Unit- und Ende-zu-Ende-Tests
```
