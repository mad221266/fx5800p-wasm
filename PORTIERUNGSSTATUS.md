# FX-5800P – Portierungsschritt 2: C-Kern-Brücke

## Was in diesem Schritt erstellt wurde
- `wasm-bridge/fx5800p_bridge.c`: C-Adapter für den vorhandenen u8_emu-Kern.
- `wasm-bridge/build-wasm.sh`: Emscripten-Buildskript für Safari/WebAssembly.
- `wasm-bridge/test-native.sh`: reproduzierbarer nativer Buildtest.
- `wasm-bridge/wasm-engine.js`: JavaScript-Lader für ROM/Flash und Zugriff auf CPU, LCD-Puffer, Matrix-Eingabe und Flash-Speicher.
- `wasm-test.html`: separate Diagnose-Seite für den WASM-Kern.
- `assets/romA27.bin` und `assets/gy344flash.bin`: die aus der ursprünglich hochgeladenen BeuCalc-ZIP extrahierten FX-5800P-Referenzdateien.

## Tatsächlicher Test
Der Adapter wurde hier lokal zusammen mit allen `u8_emu/src/core/*.c`-Dateien und `peripheral.c` als Linux-Shared-Library gebaut. Ergebnis: erfolgreich. Mit den bereitgestellten ROM-/Flash-Dateien ließ sich `fx_init()` ausführen; nach 10.000 CPU-Schritten änderte sich der Programmzähler von `0x72D6` auf `0x269C`.

Das ist ein begrenzter Integrations-/Smoke-Test: Er belegt, dass der C-Kern mit dem Adapter initialisiert und ausgeführt werden kann. Er belegt **nicht**, dass die ROM-Dateien exakt zur erwarteten Firmware passen oder dass der Rechner bereits korrekt bootet und rechnet.

## WebAssembly-Build
Voraussetzung: Emscripten (`emcc`) installiert und in der Shell aktiviert.

Im Ordner `wasm-bridge` ausführen:
```sh
./build-wasm.sh
```
Erwartete Ausgaben im Projektstamm:
- `fx5800p.js`
- `fx5800p.wasm`

Danach über HTTPS oder einen lokalen Webserver `wasm-test.html` öffnen. Die PWA muss über einen Server laufen; `file://` reicht für `fetch()` und Service Worker nicht.

## Offene Arbeiten
1. Emscripten-Build in einer Umgebung mit `emcc` ausführen und eventuelle Link-/Portierungsfehler beheben.
2. Bootverhalten und LCD-Refresh mit verlässlicher FX-5800P-Referenz prüfen.
3. Tatsächliche Tastenmatrix-Zuordnung aus der FX-5800P-Firmware/Frontend-Konfiguration ermitteln; der Adapter bietet derzeit nur `KI/KO`-Matrix-Eingabe.
4. CPU-Schrittzahl/Takt und Timer-/Interrupt-Peripherie gegen das Original abstimmen.
5. Flash-Persistenz (IndexedDB) und RAM-Persistenz implementieren.
6. Erst nach Validierung den WASM-Kern in die Haupt-PWA und die beschriftete Originaltastatur integrieren.

## Quellenhinweis
Das hochgeladene `u8-emu-frontend`-README bezeichnet dieses Frontend als abgelöst und verweist auf `emX-U8`. Dieser Schritt nutzt daher den vorhandenen Quellcode als Portierungsbasis, nicht als aktuell gepflegte Endlösung.


## Korrektur nach Abgleich mit dem echten Python-Frontend
Der Keyboard-Code (`peripheral/keyboard.py`) zeigt: Beim FX-5800P ist `ko_mode` standardmäßig false und die Abfrage liest `F046` (nicht `F044`). `main.py` setzt `F046` beim FX-5800P auf 4. Der Adapter wurde deshalb korrigiert: Er setzt `ko_mode=false`, hält `F046=4` und berechnet das aktive-low KI-Register `F040` anhand der ausgewählten KO-Leitung. Die konkrete Zuordnung jeder beschrifteten Casio-Taste zu KI/KO ist weiterhin noch nicht aus dem Frontend-Konfigurationsformat abgeleitet und muss separat validiert werden.

Der Bildschirmcode (`peripheral/screen.py` und `main.py`) definiert FX-5800P als 32 Zeilen × 96 Spalten, mit 16-Byte-Zeilenabstand und 12 verwendeten Bytes je Zeile. Der Adapter nutzt diesen Layout-Wert. Der LCD-Puffer ist daher 96×32.

## Aktuelle Build-Umgebung
In der verfügbaren Build-Umgebung ist `emcc` nicht installiert. Ein echter `.wasm`-Build kann hier daher nicht ehrlich als erfolgreich ausgegeben werden. Das Paket enthält ein Emscripten-Buildskript, das auf einer Emscripten-Installation ausgeführt werden kann. Der native Linux-Build lässt sich mit `wasm-bridge/test-native.sh` reproduzieren.


## ROM-/Flash-Initialisierung an Originalfrontend angepasst
Beim erneuten Abgleich mit `main.py` wurde die Pufferinitialisierung korrigiert: Das Frontend legt ROM- und Flash-Puffer zunächst nullinitialisiert an und kopiert anschließend die Dateien hinein (bei `real_hardware=False`). Der C-Adapter verwendet jetzt ebenfalls Null-Padding statt `0xFF`. Die übergebene ROM-Datei ist 131.072 Byte und die Flash-Datei 524.288 Byte groß. Ob diese ROM-Dateien funktional exakt dem FX-5800P-Profil entsprechen, ist damit noch nicht bewiesen; es ist nur die gleiche Speicherpuffer-Initialisierung wie im Frontend.
