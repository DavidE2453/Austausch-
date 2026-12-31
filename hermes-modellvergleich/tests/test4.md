Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

Plane, wann heute welches Gerät läuft. In `geraete.csv` stehen Laufzeit und Leistung. Die Datei darf nicht verändert werden.

Es gelten alle Regeln gleichzeitig:

- Jedes Gerät läuft genau einmal, ohne Unterbrechung und so lange wie in `geraete.csv` angegeben.
- Gestartet wird nur zur vollen Stunde, frühestens um 8 Uhr. Um 16 Uhr müssen alle Geräte fertig sein.
- Die Leistung aller gleichzeitig laufenden Geräte darf nie über 3500 Watt liegen. Endet ein Gerät um 10 Uhr, darf ein anderes um 10 Uhr starten.
- Der Trockner startet erst, wenn die Waschmaschine fertig ist.
- Der Backofen startet genau um 12 Uhr.
- Das Warmwasser muss spätestens um 14 Uhr fertig sein.

Erstelle daraus:

1. `plan.csv` mit der Kopfzeile `Geraet;Start;Ende`, einem Gerät je Zeile und Start und Ende als ganze Stunde, zum Beispiel `8`.
2. `plan.md` mit genau dieser Zeile, mit dem Wert aus deinem Plan:

        HOECHSTLAST: höchste gleichzeitige Leistung in Watt

Prüfe den Plan danach gegen jede Regel. Nenne mir zum Schluss kurz das Ergebnis.
