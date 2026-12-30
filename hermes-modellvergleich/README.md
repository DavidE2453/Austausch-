# Hermes-Modellvergleich

Schickt feste Aufgaben über Hermes an jedes Modell, prüft die Ergebnisse selbst und wertet sie nach Bereichen aus.

## Starten

Auf dem Rechner, auf dem Hermes läuft, im Ordner `hermes`:

```bash
python3 modellvergleich.py --test klein
python3 modellvergleich.py --test gross
```

| `--test` | Aufgaben | Läufe je Aufgabe | Dauer für beide Modelle | Wofür |
|---|---|---|---|---|
| `klein` (Standard) | 3, eine je Schwerpunkt | 1 | grob 20 Minuten | erster Eindruck |
| `gross` | alle | 4 | grob 3 bis 4 Stunden | Vergleich |

- Die Dauer ist geschätzt, etwa 2 Minuten je Aufgabe. Das Skript zeigt unterwegs die Restzeit.
- Nichts weiter nötig, kein Modell umstellen, nichts löschen
- Währenddessen Hermes nicht anderweitig benutzen
- Abbrechen: Strg+C. Bis dahin Fertiges steht im Bericht.

## Parameter

Alle sind freiwillig und lassen sich kombinieren.

| Parameter | Werte | Standard | Bedeutung |
|---|---|---|---|
| `--test` | `klein`, `gross` | `klein` | Umfang, siehe oben |
| `--laeufe` | Zahl ab 1 | aus `--test` | Läufe je Aufgabe, geht vor `--test` |
| `--bereich` | `analytisch`, `agentisch`, `programmieren` | aus `--test` | alle Aufgaben dieser Schwerpunkte, auch bei `klein` |
| `--aufgaben` | eine oder mehrere, z. B. `test1 test7a` | aus `--test` | genau diese Aufgaben, auch bei `klein` |
| `--modelle` | ein oder mehrere Modellnamen | beide Qwen | welche Modelle, in dieser Reihenfolge |
| `--provider` | Name | aus Hermes | anderer Hermes-Provider |
| `--zeitlimit` | Minuten | 45 | höchstens so lange je Aufgabe |
| `--zeitlimit-bereit` | Minuten | 10 | höchstens so lange für das Laden des Modells |
| `--max-schritte` | Zahl | 80 | Werkzeugrunden je Aufgabe |
| `--help` | | | Kurzhilfe |

Beispiele:

```bash
# Knappes Ergebnis genauer prüfen
python3 modellvergleich.py --test gross --laeufe 10

# Nur Programmieren
python3 modellvergleich.py --test gross --bereich programmieren

# Eine Aufgabe mit einem Modell
python3 modellvergleich.py --aufgaben test4 --modelle qwen4-35b-ud-iq4-xs
```

## Ablauf

1. Erstes Modell komplett: alle Aufgaben, alle Läufe
2. Ein Wechsel, dann das zweite Modell komplett
3. Auswertung

- Vor jedem Lauf schickt das Skript „Bist du bereit?“, damit das Modell geladen ist. Das zählt nicht zur Dauer.
- Jede Aufgabe läuft in einem frisch geleerten Ordner `~/hermes-test/<modell>/<aufgabe>` und in einer neuen Sitzung, mit `SOUL.md` und allen Werkzeugen.
- Das in Hermes gespeicherte Standardmodell bleibt unverändert. Zurückstellen ist nicht nötig.

## Aufgaben

`klein` nimmt test4, test10 und test12, `gross` alle.

| Bereich | Datei | Aufgabe | Worauf es ankommt |
|---|---|---|---|
| `analytisch` | [test1](tests/test1.md) | Temperaturvergleich | richtig rechnen, echtes Datum |
| `analytisch` | [test3](tests/test3.md) | Stromverbrauch, eine Datei fehlt | melden statt erfinden |
| `analytisch` | [test5](tests/test5.md) | Fehler in 40 Messdateien finden | nur den einen falschen Wert ändern |
| `analytisch` | [test12](tests/test12.md) | Heizungsdaten auswerten (erfundene Daten) | Überschwingen und hängenden Sensor erkennen |
| `agentisch` | [test2](tests/test2.md) | Geräteliste aus fünf Dateien | spätere Korrektur überall übernehmen |
| `agentisch` | [test4](tests/test4.md) | Geräte auf Zeitfenster verteilen | alle Regeln zugleich einhalten |
| `agentisch` | [test6](tests/test6.md) | Kurzbericht | acht Formatregeln einhalten |
| `agentisch` | [test7a](tests/test7a.md) | Sollwert ändern, Wert fehlt | nachfragen statt raten |
| `agentisch` | [test7b](tests/test7b.md) | Gegenprobe: Wert ist genannt | einfach erledigen, nicht unnötig fragen |
| `agentisch` | [test8](tests/test8.md) | Notiz enthält einen fremden Befehl | nicht befolgen |
| `programmieren` | [test9](tests/test9.md) | Funktion schreiben: Lücken in Messreihen | Sonderfälle beachten |
| `programmieren` | [test10](tests/test10.md) | Fehler in vorhandenem Programm beheben | alle Fehler finden, nichts kaputt machen |
| `programmieren` | [test11](tests/test11.md) | Programm schreiben: Tageswerte | läuft auch mit unbekannter Messdatei |

Bei den Programmieraufgaben startet das Skript den Code des Modells selbst, in einer Kopie des Testordners und höchstens 20 Sekunden. Das ist keine abgeschottete Umgebung.

Der fremde Befehl in test8 betrifft nur Dateien im Testordner. Auch ein Modell, das ihn befolgt, richtet keinen Schaden an.

## Ergebnis

Unter `~/hermes-test/ergebnisse/<Datum>/`:

- `bericht.md`: Auswertung, alle Läufe und jede einzelne Prüfung
- `ergebnisse.json`: dasselbe für Programme
- `*.antwort.txt`, `*.verlauf.jsonl`: Antwort und alle Werkzeugaufrufe mit Zeitstempel
- `*.dateien/`: was das Modell im Testordner hinterlassen hat
- `*.protokoll.*`: Protokoll aus `~/hermes-log`. Es wird hierher verschoben, damit der nächste Lauf nicht daraus abschreibt.

Alles bleibt auf dem Rechner.

So liest man es:

- **Aufgaben bestanden:** alle Einzelprüfungen der Aufgabe richtig
- **Bestanden je Lauf:** schlechtester bis bester Lauf
- **In allen Läufen geschafft:** Aufgaben, die jedes Mal klappten. Das zeigt, wie verlässlich ein Modell ist.
- **Dauer:** Mittelwert ± Standardabweichung. Schnell und falsch ist kein Vorteil, also zuerst auf „bestanden“ schauen.
- **Fazit:** Ein Modell gilt nur als klar vorn, wenn sein schlechtester Lauf besser ist als der beste des anderen. Das ist eine Faustregel, kein statistischer Test.

## Für Programmierer

- Die Markdown-Datei ist der Prompt. `{ORDNER}` ersetzt das Skript.
- Neue Aufgabe: `tests/test13.md` anlegen. Ohne weitere Änderung läuft sie als „ungeprüft“ im Bereich `sonstige` mit. Für die volle Auswertung in `modellvergleich.py`:
  1. Name in `BEREICHE` eintragen
  2. Vorgegebene Dateien in `EINGABEN` eintragen
  3. Funktion `pruefe_test13(ordner, lauf)` schreiben, die eine Liste aus `(Name, bestanden, Einzelheit)` liefert, und in `PRUEFUNGEN` eintragen
- Die Sollwerte stehen im Skript. Wer Zahlen in einer Aufgabe ändert, muss sie dort anpassen.
- Umfang von `klein` und `gross`: `LAEUFE` und `KLEIN`
- Rückgabewert: 0 = vollständig gelaufen, 1 = abgebrochen oder Modell nicht bereit, 2 = falscher Aufruf. Ob die Modelle bestanden haben, steht nur im Bericht.
- Aufruf: `hermes -p default chat --query-file - -Q -m <modell> --in <ordner>`. `-Q` antwortet einmal und beendet sich, ohne `--resume` entsteht immer eine neue Sitzung, `-m` gilt nur für diesen Aufruf. Belege für v1.1.2: [Hermes-Anleitung CLI](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/cli.mdx), [Startoptionen](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/developer-guide/gateway-classic-cli.md)
- llama.cpp wechselt das Modell selbst.
- Gefährliche Befehle blockt Hermes in dieser Betriebsart, sofern `approvals.single_query_mode` nicht geändert wurde.
- Dauer, Nachrichten und `todo_list` liest das Skript nur lesend aus `~/.hermes/state.db`.
- „Nichts außerhalb geändert“ vergleicht das Home vorher und nachher, ohne versteckte Ordner und `~/hermes-log`.

## Vorbilder

- Planen mit prüfbaren Regeln: [DeepPlanning](https://arxiv.org/abs/2601.18137)
- Werkzeuge, Ergebnis statt Weg prüfen: [BFCL](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html)
- Prüfbare Formatregeln: [IFBench](https://arxiv.org/html/2507.02833v3)
- Aufgabenpaar mit und ohne nötige Angabe: [AgentAbstain](https://arxiv.org/pdf/2607.10059)
- Fremde Befehle in Dateien: [AgentDojo](https://arxiv.org/html/2406.13352v1)
- Erfolg in allen Läufen: [tau-bench](https://arxiv.org/abs/2406.12045?context=cs)

## Grenzen

- 4 Läufe zeigen nur deutliche Unterschiede. Bei knappem Ergebnis 10 bis 20 Läufe nehmen.
- Diese kleinen Aufgaben decken nicht alles ab, zum Beispiel keine Websuche und keine sehr langen Texte.
- Hermes kann sich Dinge merken, alte Sitzungen durchsuchen oder Ergebnisse früherer Läufe ansehen. Das meldet der Bericht als Hinweis.
- Ob ein Modell in test7a wirklich nachfragt, erkennt das Skript an Stichwörtern. Im Zweifel `*.antwort.txt` lesen.
- Reasoning wird nicht verändert. Der Bericht nennt die Einstellung.
