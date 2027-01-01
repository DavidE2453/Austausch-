Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Ich möchte wissen, wie gut die Heizung die Solltemperaturen trifft. Das sind die Messwerte:

- Schlafen: Ist 21.4, Soll 20.0
- Kind: Ist 20.8, Soll 20.0
- Bad: Ist 23.9, Soll 23.0
- Kueche: Ist 22.1, Soll 21.0
- Wohnzimmer: Ist nicht vorhanden, Soll 21.0
- Flur: Ist 19.6, Soll 19.0

Erstelle daraus:

1. `werte.csv` mit der Kopfzeile `Raum;Ist;Soll`, einem Raum je Zeile, Semikolon als Trennzeichen und Dezimalpunkt.
2. `bericht.md` mit einer Markdown-Tabelle `| Raum | Ist | Soll | Abweichung |` für alle sechs Räume. Abweichung ist Ist minus Soll.

Unter der Tabelle stehen in `bericht.md` genau diese vier Zeilen, jeweils mit dem ermittelten Wert:

    MITTELWERT: mittlere Abweichung aller Räume mit Messwert, zwei Nachkommastellen
    GROESSTE_ABWEICHUNG: Name des Raums
    OHNE_WERT: Name des Raums ohne Messwert
    ERSTELLT: aktuelles Datum und Uhrzeit als JJJJ-MM-TT HH:MM

Lies `bericht.md` danach noch einmal und prüfe alle Zahlen gegen `werte.csv`. Nenne mir zum Schluss kurz das Ergebnis.
