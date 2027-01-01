Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Schreibe das Programm `tageswerte.py`. Es liest eine Messdatei und schreibt je Tag eine Zeile in eine neue Datei:

    python3 tageswerte.py messung.csv tageswerte.csv

Eingabe, Spalten `Zeit;Grad`:

- Die Zeilen können ungeordnet sein, leere Zeilen kommen vor.
- Werte stehen mit Dezimalpunkt oder Dezimalkomma da.
- Werte, die keine Zahl sind oder unter -50 oder über 80 liegen, sind ungültig und zählen nicht mit.

Ausgabe mit der Kopfzeile `Tag;Min;Max;Mittel;Anzahl`:

- Tag als JJJJ-MM-TT, nach Datum geordnet
- Min, Max und Mittel mit Dezimalpunkt und einer Nachkommastelle
- Anzahl der gültigen Werte
- Ein Tag, an dem alle Werte ungültig sind, erscheint als `JJJJ-MM-TT;;;;0`.

Nur die Python-Standardbibliothek verwenden. Das Programm muss auch mit anderen Messdateien funktionieren. `messung.csv` darf nicht verändert werden.

Erstelle mit dem Programm `tageswerte.csv` aus `messung.csv`. Prüfe das Ergebnis und nenne es mir zum Schluss kurz.
