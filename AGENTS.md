# Matroschka entwickeln

- Vor Änderungen README.txt, PRODUCT.md, docs/sync.md, betroffene Implementierung und Tests lesen. Git-Status, Remote und Zielbranch prüfen. Für die Beta vom aktuellen Card-Modus-Beta abzweigen. Nur im eigenen Feature-Branch arbeiten, PR gegen die vereinbarte Basis öffnen. Keine Force-Pushes oder eigenständigen Merges.
- IndexedDB ist primär. Schreiben, Navigation und Wiedervorlage funktionieren offline ohne Backend. Synchronisation nur auf ausdrückliche Nutzeraktion.
- Halte Oberfläche und Wartungsaufwand klein. Keine unbeauftragten Funktionen, Infrastrukturänderungen, Frameworks oder unnötigen Abhängigkeiten. Bestehende mobile Bedienung und Tastaturinteraktionen erhalten.
- IDs, Zitate, Textanker, Herkunft, Struktur und Review-Zustand bewahren. Vor Migrationen Wiederherstellung sichern. Alte Backups testen, ungültige Daten ablehnen und Kompatibilitätsgrenzen dokumentieren.
- Regressionstests aus README.txt vor und nach Änderungen ausführen und gezielt ergänzen. Ausschließlich synthetische Daten verwenden. Keine Schreibdaten, Schlüssel, Tokens, lokalen Konfigurationen oder Backups einchecken oder protokollieren.
