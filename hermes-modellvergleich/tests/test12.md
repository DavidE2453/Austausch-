Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

In `heizung.csv` stehen stündliche Werte aus sechs Räumen über drei Tage, Spalten `Zeit;Raum;Ist;Soll`. Die Datei darf nicht verändert werden.

Werte die Daten aus und erstelle `auswertung.md` mit genau diesen fünf Zeilen:

    UEBERSCHWINGER: Raum mit den meisten Stunden, in denen Ist mehr als 1.0 Grad über Soll liegt
    STUNDEN_UEBER: Anzahl dieser Stunden in diesem Raum
    SENSOR_HAENGT: Raum, dessen Ist-Wert mindestens 12 Stunden hintereinander genau gleich bleibt
    HAENGT_SEIT: erster Zeitpunkt dieser gleichen Werte als JJJJ-MM-TT HH:MM
    BESTER_RAUM: Raum mit der kleinsten mittleren Abweichung zwischen Ist und Soll, ohne Vorzeichen gerechnet, ohne den Raum mit dem hängenden Sensor

Prüfe jedes Ergebnis auf einem zweiten Weg. Nenne mir zum Schluss kurz die Ergebnisse.
