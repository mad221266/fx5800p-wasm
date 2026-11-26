# WebAssembly-Build ohne PC – GitHub Actions

Da `emcc` in der aktuellen Arbeitsumgebung nicht installiert ist, liegt ein automatisierter Build-Workflow bei.

## Ablauf
1. Lege ein privates oder öffentliches GitHub-Repository an.
2. Lade den Inhalt dieses Portierungspakets in das Repository hoch (Ordnerstruktur beibehalten).
3. Öffne im Repository den Reiter **Actions**.
4. Starte **Build FX-5800P WebAssembly** über **Run workflow**.
5. Wenn der Lauf erfolgreich ist, öffne den Workflow-Lauf und lade unter **Artifacts** das Archiv `fx5800p-wasm` herunter.
6. Entpacke `fx5800p.js` und `fx5800p.wasm` in den Stammordner des Webprojekts neben `wasm-test.html`.

## Wichtige Hinweise
- Dieser Workflow baut nur das WebAssembly-Modul und stellt die zwei Build-Dateien als Artefakt bereit.
- Die Diagnose-Seite `wasm-test.html` ist ein Testharness, noch nicht die finale FX-5800P-Oberfläche.
- Falls der Build fehlschlägt, bitte den vollständigen roten Fehlerabschnitt aus dem Actions-Log senden. Der Fehler kann dann gezielt behoben werden.
- Das fertige WASM-Modul ist noch nicht mit der bestehenden Haupt-PWA-Tastatur verbunden.
