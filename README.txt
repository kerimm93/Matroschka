Matroschka Writer v0.5.0-beta.3
Alle App-Dateien gemeinsam auf GitHub Pages/HTTPS bereitstellen; index.html öffnen. Service Worker aktualisiert Offline-Cache. Vor Update JSON-Backup exportieren. Alte Backups sind kompatibel, frühere Doppelmarkierungen werden als Chunks übernommen (Expand bleibt möglich). Keine Gerätesynchronisation. Strg+Shift+1/2/3 Markierungen, Strg+Shift+4 Bewertung.

Wiedervorlage: Expand ersetzt Markierung durch Kinddokument; Auswahl-Popup zeigt Kategorie, Aufgabenstatus und Expand.

Sessions: Pause/Fortsetzen, Filter, maximal 20 neue pro regulaerer Session (einstellbar). Bewertungen bleiben gespeichert.

Beta: Kartenansicht, persistente Geschwisterreihenfolge, Gingko content/children JSON-Import. Test in separatem Browserprofil / separater Origin mit Backup-Kopie empfohlen. Nicht mit v0.4.x auf denselben Datenbestand zurueckwechseln.

Beta 2: Pfeile navigieren, Enter schreibt, Strg+Enter beendet oder wechselt in den Baum, Shift+Enter öffnet das Einzeldokument; Strg+Shift+Enter schließt die Arbeitsansicht. Strg+Pfeile erzeugen Karten im Navigationsmodus, Alt+↑/↓ verschiebt Geschwister.

Beta 3 · Hierarchie und Herkunft
Vor dem Upgrade ein JSON-Backup exportieren. Beim Laden und Importieren
werden Daten der Formate 1 und 2 geprüft und auf Format 3 umgestellt.
In der IndexedDB bleibt der bisherige Speicherort erhalten. Ältere
App-Versionen können Format 3 nicht öffnen. Zum Zurückwechseln nur das
alte Backup in einem separaten Profil verwenden.

parentDocId bestimmt den Elternknoten (null bedeutet Wurzel), siblingOrder
die Reihenfolge. Nur beim Upgrade wird für Extrakte der bisherige Elternknoten
aus parentMark ermittelt. parentMark verweist weiterhin auf die ursprüngliche
Markierung und über deren docId auf das Quelldokument. quote enthält das Zitat.
Beim Löschen werden direkte Kinder zu Wurzeln. Extrakte behalten ihr Zitat,
auch wenn ihre Quellmarkierung mit dem Quelldokument gelöscht wird.

Im Navigationsmodus verschiebt Alt+↑/↓ die Karte unter Geschwistern.
Alt+→ hängt sie als letztes Kind an die vorherige Karte, Alt+← setzt
sie direkt hinter den Elternknoten. Über ⋯ und „Teilbaum verschieben“
sind auch andere Brain Dumps oder eine neue Wurzel möglich.
„Herkunft“ zeigt abweichende Verbindungen der Auswahl gestrichelt.
Der Quellknopf springt auch zu Passagen außerhalb des sichtbaren Baums.

Browsertests vom Repository-Stamm mit python3 tests/hierarchy.py ausführen.
Dafür werden Python Playwright, Chromium und der Git-Commit 1bec76e
(Beta-2-Service-Worker) benötigt. Die Tests verwenden ausschließlich
synthetische Daten in einem temporären Browserprofil auf einer lokalen Origin.

Produkt und Entwicklung siehe PRODUCT.md und AGENTS.md. Geräteabgleich siehe docs/sync.md.
