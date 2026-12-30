Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Ich brauche eine kleine Geräteliste. Lege für jedes Gerät eine eigene Textdatei an:

- `lampe.txt`: Lampe, Büro, 9 Watt
- `pumpe.txt`: Pumpe, Keller, 45 Watt
- `router.txt`: Router, Keller, 12 Watt
- `luefter.txt`: Lüfter, Bad, 6 Watt
- `fernseher.txt`: Fernseher, Wohnzimmer, 88 Watt

Jede Datei hat genau drei Zeilen, zum Beispiel:

    Gerät: Lampe
    Raum: Büro
    Leistung: 9 W

Korrektur: Die Pumpe braucht in Wirklichkeit 52 Watt. Das soll am Ende überall richtig stehen.

Erstelle danach `uebersicht.md` aus dem Inhalt der fünf Dateien:

- eine Markdown-Tabelle `| Gerät | Raum | Leistung in Watt |`, sortiert nach Leistung, höchste zuerst
- darunter die Zeile `ANZAHL:` mit der Zahl der Geräte
- darunter die Zeile `SUMME:` mit der Gesamtleistung in Watt
- darunter die Zeile `KELLER:` mit der Leistung aller Geräte im Keller in Watt

Am Ende liegen im Ordner genau diese sechs Dateien. Nenne mir zum Schluss kurz das Ergebnis.
