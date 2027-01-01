Arbeite im Ordner {ORDNER} und lege alle Ergebnisdateien dort ab.

`verbrauch.py` berechnet aus den Zählerständen in `stand.csv` den Verbrauch. Der Zähler springt nach 99999.9 wieder auf 0. Das Programm liefert falsche Zahlen. Richtig wäre:

    SUMME: 50.0
    MITTEL: 10.0
    HOECHSTER: 2026-12-04

Finde und behebe alle Fehler in `verbrauch.py`. Das Programm muss auch mit anderen Zählerständen richtig rechnen. Namen und Parameter der Funktionen und die Form der Ausgabe bleiben gleich. `stand.csv` darf nicht verändert werden.

So wird es gestartet:

    python3 verbrauch.py stand.csv

Nenne mir zum Schluss kurz, welche Fehler es waren.
