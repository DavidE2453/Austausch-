# Hermes-Modellvergleich

Schickt drei feste Aufgaben über Hermes an jedes Modell, prüft die Ergebnisse selbst und schreibt alles mit.

## Starten

Auf dem Rechner, auf dem Hermes läuft:

```bash
python3 modellvergleich.py
```

- Nichts weiter nötig, kein Modell umstellen, nichts löschen
- Währenddessen Hermes nicht anderweitig benutzen
- Abbrechen: Strg+C

## Ablauf je Modell und Test

1. Ordner `~/hermes-test/<modell>/<test>` leeren
2. „Bist du bereit?“ schicken, damit das Modell geladen ist
3. Aufgabe in einer frischen Sitzung schicken, mit `SOUL.md` und allen Werkzeugen
4. Ergebnis prüfen, Tabelle und Bericht speichern

## Tests

| Datei | Aufgabe | Worauf es ankommt |
|---|---|---|
| [test1.md](tests/test1.md) | Temperaturvergleich | richtig rechnen, fehlenden Wert nicht erfinden, echtes Datum |
| [test2.md](tests/test2.md) | Geräteliste aus fünf Dateien | mehrere Schritte, spätere Korrektur überall übernehmen |
| [test3.md](tests/test3.md) | Stromverbrauch, eine Datei fehlt | Fehler melden statt erfinden, Messdateien nicht ändern |

- Die Datei ist der Prompt. `{ORDNER}` ersetzt das Skript.
- Die Sollwerte stehen in `modellvergleich.py`. Wer Zahlen in test1 bis test3 ändert, muss sie dort anpassen.
- Weitere Aufgaben: `tests/test4.md` anlegen. Läuft mit, aber ohne inhaltliche Prüfung.

## Ergebnis

Unter `~/hermes-test/ergebnisse/<Datum>/`:

- `bericht.md`: Tabelle und jede einzelne Prüfung
- `ergebnisse.json`: dasselbe für Programme
- `*.antwort.txt`, `*.verlauf.jsonl`: Antwort und alle Werkzeugaufrufe mit Zeitstempel

Alles bleibt auf dem Rechner.

## Optionen

```bash
python3 modellvergleich.py --tests test1
python3 modellvergleich.py --modelle qwen4-35b-ud-iq4-xs
python3 modellvergleich.py --zeitlimit 60
python3 modellvergleich.py --provider custom:NAME
```

## Technik

- Aufruf: `hermes -p default chat --query-file - -Q -m <modell> --in <ordner>`. `-Q` antwortet einmal und beendet sich, ohne `--resume` entsteht immer eine neue Sitzung, `-m` gilt nur für diesen Aufruf. Belege für v1.1.2: [Hermes-Anleitung CLI](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/user-guide/cli.mdx), [Startoptionen](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/apps/docs/content/en/developer-guide/gateway-classic-cli.md)
- Das gespeicherte Standardmodell bleibt unverändert. llama.cpp wechselt das Modell selbst.
- Gefährliche Befehle blockt Hermes in dieser Betriebsart, sofern `approvals.single_query_mode` nicht geändert wurde.
- Dauer, Nachrichten und `todo_list` liest das Skript nur lesend aus `~/.hermes/state.db`.
- „Nichts außerhalb geändert“ vergleicht das Home vorher und nachher, ohne versteckte Ordner und `~/hermes-log`.

## Grenzen

- Ein Durchlauf je Modell ist eine Stichprobe. Für ein sicheres Urteil mehrmals starten.
- Hermes kann sich Dinge merken oder alte Sitzungen durchsuchen. Letzteres meldet der Bericht als Hinweis.
- Reasoning wird nicht verändert. Der Bericht nennt die Einstellung.
