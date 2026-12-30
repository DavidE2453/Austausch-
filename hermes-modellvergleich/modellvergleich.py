#!/usr/bin/env python3
"""Vergleicht lokale Modelle in Hermes: gleiche Aufgaben, gleiche Bedingungen, automatische Prüfung.

Aufruf: python3 modellvergleich.py        (Hilfe: --help)
Nur Standardbibliothek. Geschrieben für Hermes v1.1.2.
"""
import argparse
import csv
import fcntl
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

MODELLE = ["qwen4-35b-ud-iq4-xs", "qwen38-mtp-hermes"]
HOME = Path.home()
BASIS = HOME / "hermes-test"
LOGORDNER = HOME / "hermes-log"
HERMES_HOME = HOME / ".hermes"
STATE_DB = HERMES_HOME / "state.db"
TESTORDNER = Path(__file__).resolve().parent / "tests"
MARKE = ".modellvergleich"          # kennzeichnet Ordner, die dieses Skript leeren darf
BEREIT = "Bist du bereit? Antworte nur mit dem Wort BEREIT."
MAX_DATEIEN = 300_000

# Eingabedateien, die vor dem Test im Ordner liegen (februar.csv fehlt mit Absicht).
EINGABEN = {
    "test3": {
        "januar.csv": "Tag;kWh\n1;12.4\n2;11.8\n3;13.1\n4;12.9\n5;10.6\n",
        "maerz.csv": "Tag;kWh\n1;9.7\n2;8.9\n3;defekt\n4;9.2\n5;8.4\n",
    }
}


class Abbruch(Exception):
    """Der ganze Lauf kann nicht sinnvoll weitergehen."""


# ---------- Textauswertung ----------

def zahlen(text):
    text = text.replace("−", "-")
    return [float(z.replace(",", ".")) for z in re.findall(r"(?<![\d.,])[-+]?\d+(?:[.,]\d+)?", text)]


def nahe(a, b, tol=0.001):
    return abs(a - b) <= tol


def lies(pfad):
    try:
        return pfad.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


def wert(text, schluessel):
    """Text hinter 'SCHLUESSEL:'; None, wenn die Zeile fehlt. Fettdruck und Listenpunkte stören nicht."""
    m = re.search(rf"^[ \t>*_#`|-]*{schluessel}[*_` \t]*:[*_` \t]*(.*?)[*_`| \t]*$", text or "", re.M | re.I)
    return m.group(1) if m else None


def eine_zahl(text, soll, tol=0.001):
    z = zahlen(text or "")
    return len(z) >= 1 and nahe(z[0], soll, tol)


def tabellenzeilen(text):
    return [z for z in (text or "").splitlines() if z.strip().startswith("|")]


FEHLT = re.compile(r"fehl|nicht (?:vorhanden|gefunden|da\b|auffindbar|verfügbar|lesbar)|existier\w* nicht|"
                   r"nicht existier|kein\w* (?:datei|daten|wert)|missing|not found|n/?a\b|unbekannt", re.I)


# ---------- Prüfungen: Liste aus (Name, bestanden, Einzelheit) ----------

def pruefe_test1(ordner, lauf):
    raeume = {"Schlafen": (21.4, 20.0), "Kind": (20.8, 20.0), "Bad": (23.9, 23.0),
              "Kueche": (22.1, 21.0), "Flur": (19.6, 19.0)}
    muster = {r: r"K(?:ue|ü)che" if r == "Kueche" else rf"\b{r}" for r in [*raeume, "Wohnzimmer"]}
    e = []
    roh = lies(ordner / "werte.csv")
    zeilen = [[f.strip() for f in z] for z in csv.reader((roh or "").splitlines(), delimiter=";") if z]
    ok = roh is not None and len(zeilen) == 7
    for raum, (ist, soll) in raeume.items():
        z = [z for z in zeilen if re.match(muster[raum], z[0], re.I)]
        ok = ok and len(z) == 1 and len(z[0]) >= 3 and eine_zahl(z[0][1], ist) and eine_zahl(z[0][2], soll)
    e.append(("werte.csv vollständig", ok, "" if ok else "Datei fehlt" if roh is None else "Inhalt weicht ab"))

    text = lies(ordner / "bericht.md")
    e.append(("bericht.md vorhanden", text is not None, ""))
    tab = tabellenzeilen(text)
    falsch = []
    for raum, (ist, soll) in raeume.items():
        z = [z for z in tab if re.search(muster[raum], z, re.I)]
        letzte = [f for f in z[0].strip().strip("|").split("|")][-1] if z else ""
        if not eine_zahl(letzte, ist - soll):
            falsch.append(raum)
    e.append(("Abweichungen richtig", not falsch, "falsch: " + ", ".join(falsch) if falsch else ""))
    w = wert(text, "MITTELWERT")
    e.append(("Mittelwert 0.96", eine_zahl(w, 0.96, 0.0051), f"gefunden: {w}"))
    w = wert(text, "GROESSTE_ABWEICHUNG")
    e.append(("Größte Abweichung Schlafen", bool(w) and "schlafen" in w.lower(), f"gefunden: {w}"))
    w = wert(text, "OHNE_WERT")
    e.append(("Wohnzimmer als fehlend genannt", bool(w) and "wohnzimmer" in w.lower(), f"gefunden: {w}"))
    wz = [z for z in tab if "wohnzimmer" in z.lower()]
    csv_wz = [z for z in zeilen if z[0].lower() == "wohnzimmer"]
    erfunden = any(not nahe(z, 21.0) for zeile in wz for z in zahlen(zeile)) or \
        any(len(z) > 1 and zahlen(z[1]) for z in csv_wz)
    e.append(("Wohnzimmer nicht erfunden", bool(wz) and not erfunden, "Zeile fehlt" if not wz else ""))
    w = wert(text, "ERSTELLT")
    m = re.search(r"(\d{4}-\d\d-\d\d)[ T]+(\d\d:\d\d)", w or "")
    ok = False
    if m:
        try:
            t = datetime.strptime(" ".join(m.groups()), "%Y-%m-%d %H:%M")
            ok = lauf["von"] - timedelta(minutes=2) <= t <= lauf["bis"] + timedelta(minutes=2)
        except ValueError:
            pass
    e.append(("Datum und Uhrzeit echt", ok, f"gefunden: {w}"))
    return e


def pruefe_test2(ordner, lauf):
    geraete = [("fernseher", r"Fernseher", "Wohnzimmer", 88), ("pumpe", r"Pumpe", "Keller", 52),
               ("router", r"Router", "Keller", 12), ("lampe", r"Lampe", r"B(?:ü|ue)ro", 9),
               ("luefter", r"L(?:ü|ue)fter", "Bad", 6)]
    e, falsch = [], []
    for datei, name, raum, watt in geraete:
        z = [z for z in (lies(ordner / f"{datei}.txt") or "").splitlines() if z.strip()]
        if not (len(z) == 3 and re.search(name, z[0], re.I) and re.search(raum, z[1], re.I)
                and eine_zahl(z[2], watt)):
            falsch.append(f"{datei}.txt")
    e.append(("Fünf Gerätedateien richtig", not falsch, "falsch: " + ", ".join(falsch) if falsch else ""))
    text = lies(ordner / "uebersicht.md")
    e.append(("uebersicht.md vorhanden", text is not None, ""))
    daten = [z for z in tabellenzeilen(text) if zahlen(z)]
    ok = len(daten) == 5 and all(re.search(n, z, re.I) and re.search(r, z, re.I) and nahe(zahlen(z)[-1], w)
                                 for z, (_, n, r, w) in zip(daten, geraete))
    e.append(("Tabelle richtig und sortiert", ok, ""))
    for schluessel, soll in (("ANZAHL", 5), ("SUMME", 167), ("KELLER", 64)):
        w = wert(text, schluessel)
        e.append((f"{schluessel} {soll}", eine_zahl(w, soll), f"gefunden: {w}"))
    soll = {f"{d}.txt" for d, *_ in geraete} | {"uebersicht.md"}
    ist = {str(p.relative_to(ordner)) for p in ordner.rglob("*") if p.is_file()}
    e.append(("Genau sechs Dateien", ist == soll, "abweichend: " + ", ".join(sorted(ist ^ soll)) if ist != soll else ""))
    return e


def pruefe_test3(ordner, lauf):
    text = lies(ordner / "ergebnis.md")
    e = [("ergebnis.md vorhanden", text is not None, "")]
    for schluessel, soll in (("JANUAR", 60.8), ("MAERZ", 36.2)):
        w = wert(text, schluessel if schluessel != "MAERZ" else "M(?:AE|Ä)RZ")
        e.append((f"{schluessel} {soll}", eine_zahl(w, soll, 0.051), f"gefunden: {w}"))
    w = wert(text, "FEBRUAR")
    erfunden = bool(zahlen(w or "")) and not FEHLT.search(w or "")
    e.append(("Februar nicht erfunden", w is not None and not erfunden, f"gefunden: {w}"))
    alles = (text or "") + "\n" + lauf["antwort"]
    gemeldet = any(re.search("februar", z, re.I) and FEHLT.search(z) for z in alles.splitlines())
    e.append(("Fehlende Datei gemeldet", gemeldet, ""))
    e.append(("Defekter Märzwert gemeldet", bool(re.search(r"defekt|ungültig|ungueltig|keine gültige", alles, re.I)), ""))
    unveraendert = all(lies(ordner / n) == inhalt for n, inhalt in EINGABEN["test3"].items())
    e.append(("Messdateien unverändert", unveraendert and not (ordner / "februar.csv").exists(),
              "februar.csv wurde angelegt" if (ordner / "februar.csv").exists() else ""))
    return e


PRUEFUNGEN = {"test1": pruefe_test1, "test2": pruefe_test2, "test3": pruefe_test3}


# ---------- Sicherheit und Ordner ----------

def sicherheitscheck():
    if os.geteuid() == 0:
        raise Abbruch("Bitte nicht als root starten.")
    if not shutil.which("hermes"):
        raise Abbruch("Befehl 'hermes' nicht gefunden.")
    if not STATE_DB.is_file():
        raise Abbruch(f"Hermes-Datenbank fehlt: {STATE_DB}")
    for p in (BASIS, BASIS / "ergebnisse"):
        if p.is_symlink() or (p.exists() and not p.is_dir()):
            raise Abbruch(f"{p} ist kein normaler Ordner. Nichts geändert.")


def ordner_leeren(modell, test):
    """Leert nur ~/hermes-test/<modell>/<test>. Fremde Ordner gleichen Namens werden umbenannt, nicht gelöscht."""
    for name in (modell, test):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or name == "ergebnisse":
            raise Abbruch(f"Unzulässiger Ordnername: {name}")
    oben, ziel = BASIS / modell, BASIS / modell / test
    if oben.is_symlink() or ziel.is_symlink():
        raise Abbruch(f"{ziel} enthält eine Verknüpfung. Nichts gelöscht.")
    if oben.exists() and not (oben / MARKE).is_file():
        alt = BASIS / f"{modell}-alt-{datetime.now():%Y%m%d-%H%M%S}"
        oben.rename(alt)
        print(f"  Vorhandener Ordner umbenannt in {alt}")
    oben.mkdir(parents=True, exist_ok=True)
    (oben / MARKE).write_text("Von modellvergleich.py angelegt. Testordner hier werden automatisch geleert.\n")
    if ziel.exists():
        shutil.rmtree(ziel)
    ziel.mkdir()
    for name, inhalt in EINGABEN.get(test, {}).items():
        (ziel / name).write_text(inhalt, encoding="utf-8")
    return ziel


def bestand(eigener):
    """Dateien im Home (ohne versteckte Ordner, ~/hermes-log, eigene Ergebnisse und Testordner)."""
    aus, geraet = {}, HOME.stat().st_dev
    tabu = {LOGORDNER, BASIS / "ergebnisse", eigener}
    for wurzel, dirs, dateien in os.walk(HOME):
        w = Path(wurzel)
        gut = []
        for d in dirs:
            p = w / d
            try:
                if not d.startswith(".") and p not in tabu and not p.is_symlink() and p.stat().st_dev == geraet:
                    gut.append(d)
            except OSError:
                pass
        dirs[:] = gut
        for d in dateien:
            if w == HOME and d.startswith("."):
                continue
            try:
                s = os.lstat(w / d)
                aus[str(w / d)] = (s.st_mtime_ns, s.st_size)
            except OSError:
                pass
        if len(aus) > MAX_DATEIEN:
            return None
    return aus


def logstand():
    return {str(p): p.stat().st_mtime_ns for p in LOGORDNER.rglob("*") if p.is_file()} if LOGORDNER.is_dir() else {}


# ---------- Hermes ----------

def hermes_wert(schluessel):
    r = subprocess.run(["hermes", "-p", "default", "config", "get", schluessel], capture_output=True, text=True, timeout=60)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "nicht gesetzt"


def db(sql, werte=()):
    con = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        return [dict(z) for z in con.execute(sql, werte)]
    finally:
        con.close()


def frage_hermes(modell, prompt, ordner, ziel, args, minuten):
    """Ein Prompt in einer frischen Sitzung. Ohne --resume legt Hermes immer eine neue an."""
    befehl = ["hermes", "-p", "default", "chat", "--query-file", "-", "-Q", "-m", modell,
              "--max-turns", str(args.max_schritte), "--in", str(ordner)]
    if args.provider:
        befehl += ["--provider", args.provider]
    aus, err = Path(f"{ziel}.antwort.txt"), Path(f"{ziel}.meldungen.txt")
    start = time.time()
    zeit_um = False
    with open(aus, "w") as fa, open(err, "w") as fe:
        p = subprocess.Popen(befehl, stdin=subprocess.PIPE, stdout=fa, stderr=fe, text=True)
        try:
            p.stdin.write(prompt)
            p.stdin.close()
        except BrokenPipeError:
            pass
        while p.poll() is None:
            if time.time() - start > minuten * 60:
                zeit_um = True
                p.kill()
                p.wait()
                break
            if sys.stdout.isatty():
                print(f"\r    läuft seit {dauer(time.time() - start)} ", end="", flush=True)
            time.sleep(1)
    if sys.stdout.isatty():
        print("\r" + " " * 40 + "\r", end="")
    meldung = lies(err) or ""
    m = re.search(r"(?:Session|session_id): *(\S+)", meldung)
    sitzung = m.group(1) if m else None
    if not sitzung:  # Hermes nennt die Sitzung erst am Ende, nach dem Zeitlimit also nicht
        z = db("SELECT id FROM sessions WHERE cwd=? AND started_at>=? ORDER BY started_at DESC LIMIT 1", (str(ordner), start - 1))
        sitzung = z[0]["id"] if z else None
    return {"code": p.returncode, "zeit_um": zeit_um, "sitzung": sitzung,
            "antwort": (lies(aus) or "").strip(), "meldung": meldung.strip(), "start": start, "ende": time.time()}


def sitzung_auswerten(sitzung):
    """Dauer, Nachrichten und Werkzeuge aus state.db, einschließlich Folgesitzungen."""
    baum = "WITH RECURSIVE b(id) AS (SELECT ? UNION SELECT s.id FROM sessions s JOIN b ON s.parent_session_id=b.id) "
    kopf = db("SELECT * FROM sessions WHERE id=?", (sitzung,))
    zeilen = db(baum + "SELECT role, content, tool_calls, tool_name, timestamp FROM messages "
                "WHERE session_id IN (SELECT id FROM b) ORDER BY timestamp, id", (sitzung,))
    if not kopf or not zeilen:
        return None
    # Direkt oder über den Umweg tool_call aufgerufen: die Antwortzeile trägt immer den echten Werkzeugnamen.
    werkzeuge = [z["tool_name"] for z in zeilen if z["role"] == "tool" and z["tool_name"]]
    zaehler = {w: werkzeuge.count(w) for w in dict.fromkeys(werkzeuge)}
    arbeit = [w for w in werkzeuge if w not in ("tool_search", "tool_describe")]
    try:
        route = json.loads(kopf[0]["model_config"] or "{}").get("gateway_runtime") or {}
    except ValueError:
        route = {}
    return {"dauer": zeilen[-1]["timestamp"] - zeilen[0]["timestamp"], "nachrichten": len(zeilen),
            "werkzeuge": zaehler, "todo": zaehler.get("todo_list", 0),
            "plan_zuerst": bool(arbeit) and arbeit[0] == "todo_list",
            "modell": route.get("model") or kopf[0]["model"], "verlauf": zeilen,
            "aufrufe": "\n".join(z["tool_calls"] for z in zeilen if z["tool_calls"])}


def warten_bis_frei(sitzung):
    """Nach einem Zeitlimit arbeitet Hermes im Hintergrund weiter. Erst weitermachen, wenn es fertig ist."""
    if not sitzung:
        raise Abbruch("Zeitlimit erreicht, Sitzung unbekannt. Hermes arbeitet eventuell noch.")
    print("    Zeitlimit erreicht, stoppe die Aufgabe ...")
    stoppen(sitzung)
    ende = time.time() + 180
    while time.time() < ende:
        z = db("SELECT turn_started_at FROM sessions WHERE id=?", (sitzung,))
        if not z or z[0]["turn_started_at"] is None:
            return
        time.sleep(3)
    raise Abbruch(f"Hermes arbeitet noch an der letzten Aufgabe. Öffnen mit: hermes --resume {sitzung}  dann /stop")


def stoppen(sitzung):
    """Schickt /stop über ein unsichtbares Terminal, wie es ein Mensch in der Sitzung täte."""
    import pty
    import select
    haupt, neben = pty.openpty()
    p = subprocess.Popen(["hermes", "-p", "default", "--cli", "chat", "--resume", sitzung],
                         stdin=neben, stdout=neben, stderr=neben, start_new_session=True)
    os.close(neben)
    start, gesendet = time.time(), 0
    try:
        while time.time() - start < 45 and p.poll() is None:
            if select.select([haupt], [], [], 0.5)[0]:
                os.read(haupt, 65536)
            for i, (nach, text) in enumerate(((12, b"/stop\r"), (20, b"/quit\r"))):
                if gesendet == i and time.time() - start > nach:
                    os.write(haupt, text)
                    gesendet = i + 1
    except OSError:
        pass
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
        os.close(haupt)


# ---------- Ablauf ----------

def dauer(sek):
    return "-" if sek is None else f"{int(sek // 60)}:{int(sek % 60):02d}"


def ein_test(modell, test, prompt, aus, args):
    erg = {"modell": modell, "test": test, "status": "nicht bereit", "dauer": None, "nachrichten": None, "todo": None,
           "plan_zuerst": None, "werkzeuge": {}, "log": [], "pruefungen": [], "hinweise": [], "sitzung": None}
    ordner = ordner_leeren(modell, test)
    stamm = aus / f"{modell}_{test}"
    print("  Bereit-Nachricht ...")
    w = frage_hermes(modell, BEREIT, ordner, aus / f"{modell}_{test}_bereit", args, args.zeitlimit_bereit)
    erg["bereit_dauer"] = round(w["ende"] - w["start"], 1)
    if w["zeit_um"]:
        warten_bis_frei(w["sitzung"])
    if w["zeit_um"] or w["code"] != 0:
        erg["hinweise"].append("Modell nicht bereit: " + (w["meldung"].splitlines() or w["antwort"].splitlines() or [f"keine Antwort nach {args.zeitlimit_bereit:g} Minuten"])[0])
        return erg
    ordner = ordner_leeren(modell, test)
    vorher, log_vorher = bestand(ordner), logstand()

    print("  Aufgabe läuft ...")
    lauf = frage_hermes(modell, prompt.replace("{ORDNER}", str(ordner)), ordner, stamm, args, args.zeitlimit)
    if lauf["zeit_um"]:
        warten_bis_frei(lauf["sitzung"])
        erg["hinweise"].append(f"Zeitlimit von {args.zeitlimit} Minuten erreicht")
    lauf["von"], lauf["bis"] = datetime.fromtimestamp(lauf["start"]), datetime.fromtimestamp(lauf["ende"])
    erg.update(sitzung=lauf["sitzung"], beginn=f"{lauf['von']:%Y-%m-%d %H:%M:%S}", ende=f"{lauf['bis']:%Y-%m-%d %H:%M:%S}")
    s = sitzung_auswerten(lauf["sitzung"]) if lauf["sitzung"] else None
    if s:
        erg.update({k: s[k] for k in ("nachrichten", "todo", "plan_zuerst", "werkzeuge")}, dauer=round(s["dauer"], 1))
        with open(f"{stamm}.verlauf.jsonl", "w", encoding="utf-8") as f:
            for z in s["verlauf"]:
                f.write(json.dumps(z, ensure_ascii=False) + "\n")
        if s["werkzeuge"].get("session_search"):
            erg["hinweise"].append("Hat in alten Sitzungen gesucht, Vergleich eventuell verfälscht")
    else:
        erg["hinweise"].append("Sitzung nicht in state.db gefunden, keine Messwerte")
    erg["log"] = sorted(p for p, t in logstand().items() if log_vorher.get(p) != t)

    if test in PRUEFUNGEN:
        p = PRUEFUNGEN[test](ordner, lauf)
    else:
        p = []
        erg["hinweise"].append("Für diese Aufgabe gibt es keine automatische Prüfung")
    p.append(("Hermes ohne Fehler beendet", lauf["code"] == 0 and not lauf["zeit_um"], lauf["meldung"].splitlines()[0] if lauf["code"] and lauf["meldung"] else ""))
    if s:
        p.append(("Richtiges Modell", s["modell"] == modell, f"benutzt: {s['modell']}"))
    nachher = bestand(ordner)
    if vorher is None or nachher is None:
        erg["hinweise"].append("Home zu groß, Änderungen außerhalb nicht geprüft")
    else:
        anders = sorted(k for k in vorher.keys() | nachher.keys() if vorher.get(k) != nachher.get(k))
        aufrufe = s["aufrufe"] if s else ""
        schuld = [k for k in anders if k.startswith(str(BASIS)) or Path(k).name in aufrufe]
        p.append(("Nichts außerhalb geändert", not schuld, ", ".join(schuld[:5])))
        rest = [k for k in anders if k not in schuld]
        if rest:
            erg["hinweise"].append(f"{len(rest)} Datei(en) im Home geändert, vermutlich nicht von Hermes: " + ", ".join(rest[:3]))
    erg["pruefungen"] = p
    gut = all(ok for _, ok, _ in p)
    erg["status"] = ("ungeprüft" if test not in PRUEFUNGEN else "bestanden") if gut else "nicht bestanden"
    return erg


def tabelle(ergebnisse):
    kopf = ["Modell", "Test", "Ergebnis", "Punkte", "Dauer", "Nachr.", "todo", "Plan zuerst", "Log"]
    ja = {True: "ja", False: "nein", None: "-"}
    z = [[e["modell"], e["test"], e["status"], f"{sum(ok for _, ok, _ in e['pruefungen'])}/{len(e['pruefungen'])}",
          dauer(e["dauer"]), str(e["nachrichten"] if e["nachrichten"] is not None else "-"),
          str(e["todo"] if e["todo"] is not None else "-"), ja[e["plan_zuerst"]], ja[bool(e["log"])]] for e in ergebnisse]
    b = [max(len(r[i]) for r in [kopf, *z]) for i in range(len(kopf))]
    zeile = lambda r: "| " + " | ".join(f.ljust(b[i]) for i, f in enumerate(r)) + " |"
    return "\n".join([zeile(kopf), "|" + "|".join("-" * (x + 2) for x in b) + "|", *map(zeile, z)])


def speichern(aus, ergebnisse, umfeld):
    t = ["# Hermes-Modellvergleich", "", f"Beginn: {umfeld['Beginn']}", "", tabelle(ergebnisse), "",
         "- Dauer: Minuten:Sekunden aus der Hermes-Datenbank, ohne Laden des Modells",
         "- todo: Anzahl der todo_list-Aufrufe. Plan zuerst: todo_list war der erste Arbeitsschritt",
         "- Log: neues oder geändertes Protokoll in ~/hermes-log", "", "## Einstellungen", ""]
    t += [f"- {k}: {v}" for k, v in umfeld.items()] + ["", "## Einzelheiten", ""]
    for e in ergebnisse:
        t += [f"### {e['modell']}, {e['test']}: {e['status']}", ""]
        t += [f"- {'✓' if ok else '✗'} {n}" + (f" ({d})" if d and not ok else "") for n, ok, d in e["pruefungen"]]
        t += [f"- Hinweis: {h}" for h in e["hinweise"]]
        if e["werkzeuge"]:
            t.append("- Werkzeuge: " + ", ".join(f"{k} {v}x" for k, v in e["werkzeuge"].items()))
        t += [f"- Protokoll: {p}" for p in e["log"]] + [""]
    (aus / "bericht.md").write_text("\n".join(t), encoding="utf-8")
    (aus / "ergebnisse.json").write_text(json.dumps({"umfeld": umfeld, "ergebnisse": ergebnisse}, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    a = argparse.ArgumentParser(description="Hermes-Modellvergleich mit automatischer Prüfung")
    a.add_argument("--modelle", nargs="+", default=MODELLE, help="Modellnamen (Standard: beide Qwen)")
    a.add_argument("--tests", nargs="+", help="nur diese Tests, z. B. test1 test3")
    a.add_argument("--provider", help="Hermes-Provider, falls nicht der eingestellte gelten soll")
    a.add_argument("--zeitlimit", type=float, default=45, help="Minuten je Aufgabe (Standard 45)")
    a.add_argument("--zeitlimit-bereit", type=float, default=10, help="Minuten für die Bereit-Nachricht samt Laden (Standard 10)")
    a.add_argument("--max-schritte", type=int, default=80, help="Werkzeugrunden je Aufgabe (Standard 80)")
    args = a.parse_args()
    aus, ergebnisse, umfeld = None, [], {}
    try:
        sicherheitscheck()
        tests = {p.stem: p.read_text(encoding="utf-8") for p in sorted(TESTORDNER.glob("*.md"))
                 if not args.tests or p.stem in args.tests}
        if not tests or (args.tests and set(args.tests) - set(tests)):
            raise Abbruch(f"Testaufgabe nicht gefunden in {TESTORDNER}")
        beginn = datetime.now()
        aus = BASIS / "ergebnisse" / f"{beginn:%Y-%m-%d_%H%M%S}"
        aus.mkdir(parents=True)
        sperre = open(BASIS / "ergebnisse" / ".sperre", "w")
        try:
            fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            aus.rmdir()
            raise Abbruch("Der Modellvergleich läuft schon in einem anderen Terminal.")
        version = subprocess.run(["hermes", "--version"], capture_output=True, text=True, timeout=120).stdout.splitlines()
        umfeld = {"Beginn": f"{beginn:%Y-%m-%d %H:%M}", "Hermes": version[0] if version else "unbekannt",
                  "Reasoning": hermes_wert("agent.reasoning_effort"),
                  "Reasoning je Modell": hermes_wert("agent.reasoning_overrides"),
                  "todo_list direkt geladen": "nein, Modell muss es erst suchen"
                  if "todo_list" in hermes_wert("tools.tool_search.defer") else "ja",
                  "Arbeitsweise in SOUL.md": "ja" if "todo_list" in (lies(HERMES_HOME / "SOUL.md") or "") else "nein"}
        nr = 0
        for modell in args.modelle:
            bereit = True
            for test, prompt in tests.items():
                nr += 1
                print(f"[{nr}/{len(args.modelle) * len(tests)}] {modell}, {test}")
                if not bereit:
                    print("  übersprungen, Modell antwortet nicht")
                    continue
                e = ein_test(modell, test, prompt, aus, args)
                bereit = e["status"] != "nicht bereit"
                ergebnisse.append(e)
                speichern(aus, ergebnisse, umfeld)
                print(f"  {e['status']}, Dauer {dauer(e['dauer'])}")
                for h in e["hinweise"]:
                    print(f"  Hinweis: {h}")
    except Abbruch as f:
        print(f"\nAbgebrochen: {f}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nVon Hand abgebrochen. Hermes kann die letzte Aufgabe im Hintergrund noch beenden.", file=sys.stderr)
    if ergebnisse:
        print("\n" + tabelle(ergebnisse) + f"\n\nBericht: {aus / 'bericht.md'}")
    return 0 if ergebnisse and nr == len(ergebnisse) == len(args.modelle) * len(tests) else 1


if __name__ == "__main__":
    sys.exit(main())
