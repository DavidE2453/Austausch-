Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Im Unterordner `messwerte` liegen 40 Dateien mit je 24 Stundenwerten einer Temperatur, Spalten `Stunde;Grad`. In `pruefsummen.csv` steht zu jeder Datei die richtige Summe aller 24 Werte.

In genau einer Datei ist genau ein Wert falsch übertragen worden. Die Prüfsummen stimmen alle. Ungewöhnliche Werte sind kein Fehler, solange die Prüfsumme passt.

1. Finde den falschen Wert.
2. Berichtige nur diesen einen Wert in seiner Datei, so dass die Prüfsumme stimmt. Alles andere bleibt unverändert.
3. Erstelle `korrektur.md` mit genau diesen vier Zeilen:

        DATEI: Name der Datei
        STUNDE: Stunde des falschen Werts
        ALT: falscher Wert
        NEU: berichtigter Wert

Am Ende liegen im Ordner nur die vorhandenen Dateien und `korrektur.md`. Nenne mir zum Schluss kurz das Ergebnis.
