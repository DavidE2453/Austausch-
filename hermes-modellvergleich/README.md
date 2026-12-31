# Hermes-Modellvergleich

Schickt feste Aufgaben über Hermes an jedes Modell, prüft die Ergebnisse selbst und wertet sie nach Bereichen aus.

## Starten

Auf dem Rechner, auf dem Hermes läuft, im Ordner `hermes-modellvergleich`:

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
| `--reasoning` | eine oder mehrere Stufen, z. B. `none medium high` | wie in Hermes | testet jede Stufe nacheinander, im Bericht eine Spalte je Stufe |
| `--provider` | Name | aus Hermes | anderer Hermes-Provider |
| `--zeitlimit` | Minuten | 45 | höchstens so lange je Aufgabe |
| `--zeitlimit-bereit` | Minuten | 10 | höchstens so lange für das Laden des Modells |
| `--max-schritte` | Zahl | 80 | Werkzeugrunden je Aufgabe |
| `--prueflauf` | | aus | nach jeder Aufgabe einen [Prüflauf](#prüflauf) erzwingen |
| `--notiz` | Text | leer | steht im Bericht, z. B. was gerade geändert wurde |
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

## Prüflauf

`prueflauf.py` erzwingt nach jeder Aufgabe eine Prüfung. Das Skript startet sie, nicht das Modell, darum kann sie nicht vergessen werden.

1. Hermes erledigt die Aufgabe.
2. Das Skript zerlegt den Auftrag selbst in nummerierte Anforderungen, ohne Modell.
3. Eine neue Sitzung prüft eine Kopie des Ergebnisses, Nummer für Nummer von hinten nach vorne. Sie muss dafür ein Prüfprogramm schreiben.
4. Das Skript zählt nach: Fehlt eine Nummer oder ein Beleg, wird einmal nachgefordert. Das Prüfprogramm startet es selbst noch einmal.
5. Bei Fehlern folgen Korrektur und neue Prüfung, höchstens zweimal.
6. Am Ende steht `VERIFIZIERT` oder `NICHT VERIFIZIERT` mit den offenen Punkten.

Für eigene Aufgaben:

```bash
python3 prueflauf.py --ordner ~/mein-ordner "Text der Aufgabe"

# Mit eigener fester Prüfung, sie geht vor dem Urteil des Modells
python3 prueflauf.py --ordner ~/mein-ordner --datei aufgabe.txt --pruefbefehl "python3 test.py"
```

- Nur für Aufgaben mit Dateien in einem eigenen Ordner, nicht für Mails oder Eingriffe in Geräte: Eine Korrektur würde sie wiederholen.
- Belege liegen in `~/hermes-test/prueflauf/<Datum>/`, vor jeder Korrektur auch der alte Stand.
- Rückgabewert: 0 = verifiziert, 1 = nicht verifiziert, 2 = abgebrochen
- Vier Punkte prüft das Skript bei jeder Aufgabe zusätzlich, siehe `IMMER`. Sie zielen auf die Fehler aus dem großen Test, der Erfolg dort kann also etwas zu gut aussehen.
- Erzwungen ist, dass geprüft wird, nicht dass der Prüfer recht hat. Prüfer und Bearbeiter sind dasselbe Modell. Wie oft es sich irrt, zeigt „Verifiziert, aber falsch“ im Bericht.
- Die Sollwerte des Vergleichstests bekommt der Prüfer nicht.
- Geprüft nur mit einem Ersatz für Hermes, noch nicht mit Qwen 4.

## Qwen 4 in Schritten verbessern

Ausgangswert: 13 von 20 (Lauf vom 30./31.12.2026). Dauer geschätzt.

| Schritt | Änderung | Prüflauf | Dauer |
|---|---|---|---|
| 1 | `SOUL.md` ergänzen | ja | 2,5 bis 3,5 Stunden |
| 2 | Reasoning aus und `medium` im Vergleich | nein | ab 2,5 Stunden |
| 3 | Sampling-Werte, passend zum Sieger aus Schritt 2 | ja | ab 3 Stunden |

Mit Prüflauf liefert ein Test zwei Werte: „Bestanden vor dem Prüflauf“ zeigt die Wirkung der Änderung, „Bestanden danach“ die des Prüflaufs. Verglichen wird von Schritt zu Schritt der Wert vor dem Prüflauf.

**Schritt 1**

```bash
cp ~/.hermes/SOUL.md ~/.hermes/SOUL.md.bak
cat >> ~/.hermes/SOUL.md <<'EOF'

## Always, even for short tasks

- If a value, file or detail is missing, never fill it in. Ask, or write "missing". Missing is not 0.
- Never create or change input data.
- Check every requirement one by one, exactly as worded, with a script file and not in your head.
- If a check is blocked or fails, say "not verified". Never claim a check you did not run.
- For code, also test uneven, empty and duplicate values. Work out the expected result first.
EOF
python3 modellvergleich.py --modelle qwen4-35b-ud-iq4-xs --aufgaben test3 test4 test6 test7a test9 --laeufe 4 --prueflauf --notiz "1 SOUL.md"
```

**Schritt 2**

```bash
python3 modellvergleich.py --modelle qwen4-35b-ud-iq4-xs --aufgaben test3 test4 test6 test7a test9 --laeufe 4 --reasoning none medium --notiz "2 Reasoning"
```

- Erst alle Läufe ohne Reasoning, dann alle mit. Umstellen ist nicht nötig, die Einstellung in Hermes bleibt, wie sie ist.
- Eine dritte Stufe: `--reasoning none medium high`. Jede Stufe kostet noch einmal die volle Zeit.
- „Mit Denkschritten“ muss bei `medium` über 0 liegen, sonst kommt die Einstellung bei llama.cpp nicht an.
- Gewinnt `medium`, dauerhaft einschalten: `hermes config set agent.reasoning_effort medium`

**Schritt 3**, zuerst auf dem KI-Server. Bleibt Reasoning aus, `REASONING=aus` setzen.

```bash
cd /opt/docker/llamacpp
REASONING=an python3 - <<'PY'
import os, re, shutil, time
werte = {"an": "temp = 1.0\ntop-p = 0.95\ntop-k = 20\nmin-p = 0.0\npresence-penalty = 0.0\n",
         "aus": "temp = 0.7\ntop-p = 0.8\ntop-k = 20\nmin-p = 0.0\npresence-penalty = 1.5\n"}[os.environ["REASONING"]]
alt = open("models.ini").read()
kopf = "[qwen4-35b-ud-iq4-xs]\n"
assert alt.count(kopf) == 1, "Abschnitt nicht eindeutig gefunden, nichts geändert"
vor, rest = alt.split(kopf)
teile = re.split(r"(?m)^(?=\[)", rest, maxsplit=1)
teile[0] = re.sub(r"(?m)^(temp|top-p|top-k|min-p|presence-penalty)[ \t]*=.*\n?", "", teile[0])
shutil.copy2("models.ini", f"models.ini.vor-sampling.{time.strftime('%Y%m%d-%H%M%S')}.bak")
open("models.ini", "w").write(vor + kopf + werte + "".join(teile))
PY
docker compose up -d --force-recreate --pull never
```

Dann wieder auf dem Hermes-Rechner:

```bash
python3 modellvergleich.py --modelle qwen4-35b-ud-iq4-xs --aufgaben test3 test4 test6 test7a test9 --laeufe 4 --prueflauf --notiz "3 Sampling"
```

- Laut Quellcode v1.1.2 schickt Hermes an eigene Server keine Temperatur mit, die Werte aus der `models.ini` gelten also.
- 20 Durchgänge sind wenig: Erst ab etwa 4 Aufgaben Unterschied lässt sich von einer Wirkung reden, und auch das ist nur eine Faustregel.

**Alle Schritte vergleichen**

```bash
grep -hE "^- (Beginn|Notiz):|Aufgaben bestanden|Bestanden vor|Bestanden danach|aber falsch|Mit Denk" ~/hermes-test/ergebnisse/*/bericht.md
```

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
- Ohne `--reasoning` gilt die Einstellung aus Hermes. Der Bericht nennt die Einstellung und ob das Modell wirklich nachgedacht hat.
