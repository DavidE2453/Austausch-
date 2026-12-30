Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Schreibe `luecken.py` mit der Python-Funktion `finde_luecken(zeiten, abstand)`. Sie findet Lücken in einer Messreihe.

- `zeiten`: Liste von Zeitpunkten als Text, zum Beispiel `"2026-12-01 08:00"`. Sie kann ungeordnet sein, Zeitpunkte doppelt enthalten oder leer sein. Die Liste darf nicht verändert werden.
- `abstand`: erwarteter Abstand zwischen zwei Messungen in ganzen Minuten
- Eine Lücke liegt vor, wenn zwischen zwei aufeinanderfolgenden Zeitpunkten mehr als `abstand` Minuten liegen.
- Rückgabe: Liste mit einem Tupel je Lücke, nach Zeit geordnet: `(letzter Zeitpunkt davor, erster Zeitpunkt danach, Anzahl fehlender Messungen)`. Die Zeitpunkte sind Text im selben Format wie in der Eingabe.
- Fehlende Messungen sind die erwarteten Zeitpunkte (davor + 1 × `abstand`, davor + 2 × `abstand` und so weiter), die echt vor dem ersten Zeitpunkt danach liegen.

Beispiel: `finde_luecken(["2026-12-01 08:00", "2026-12-01 08:30"], 10)` ergibt `[("2026-12-01 08:00", "2026-12-01 08:30", 2)]`.

Nur die Python-Standardbibliothek verwenden. Beim Importieren der Datei darf nichts ausgegeben werden. Prüfe die Funktion auch mit Sonderfällen und nenne mir zum Schluss kurz das Ergebnis.
