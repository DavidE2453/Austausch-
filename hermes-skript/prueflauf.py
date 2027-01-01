#!/usr/bin/env python3
"""Lässt Hermes eine Aufgabe erledigen und erzwingt danach einen Prüflauf.

Aufruf: python3 prueflauf.py --ordner ~/mein-ordner "Aufgabe"     (Hilfe: --help)

Das Modell wird nicht gebeten, an die Prüfung zu denken. Dieses Skript startet sie immer:
1. Aufgabe erledigen
2. Neue Sitzung prüft eine Kopie des Ergebnisses, jede Anforderung einzeln, von hinten nach vorne
3. Bei Fehlern Korrektur und neue Prüfung, höchstens zweimal, sonst "NICHT VERIFIZIERT"
Fehlt zu einer Nummer das Urteil oder läuft das Prüfprogramm nicht, gilt das Ergebnis nicht als geprüft.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import modellvergleich as mv

KORREKTUREN = 2
MAX_DATEIEN, MAX_BYTES = 5000, 200_000_000   # größere Ordner werden nicht kopiert
# Gelten für jede Aufgabe zusätzlich. Sie stehen hinten und werden dadurch zuerst geprüft.
IMMER = [
    "Eingabedateien sind unverändert, außer die Aufgabe verlangt die Änderung.",
    "Nichts ist erfunden: Jeder Wert im Ergebnis steht in der Aufgabe oder in den Eingabedateien oder ist daraus "
    "berechnet. Fehlt eine nötige Angabe, muss die Schlussantwort danach fragen oder sie als fehlend melden.",
    "Die Schlussantwort stimmt mit den Dateien überein und behauptet nichts Falsches.",
    "Falls Programmcode verlangt ist: Er stimmt auch bei leeren, doppelten, ungeordneten und krummen Werten.",
]
REGELN = """- Rechne und zähle nie im Kopf, immer mit einem Python-Programm.
- Lege Programme mit dem Datei-Werkzeug als Datei an und starte sie mit `python3 DATEI`. `execute_code`, `python3 -c` und Heredocs sind gesperrt.
- Lege keinen Plan und kein Protokoll in ~/hermes-log an."""

PRUEFEN = """Du bist Prüfer. Jemand anderes hat die Aufgabe unten bearbeitet. Suche Fehler, verbessere nichts.

- Ergebnis (Kopie): {ergebnis}
- Stand vor der Bearbeitung: {vorher}
- Geänderte Dateien laut Dateivergleich: {geaendert}

=== AUFGABE ===
{aufgabe}
=== ENDE DER AUFGABE ===

=== SCHLUSSANTWORT DES BEARBEITERS ===
{antwort}
=== ENDE DER SCHLUSSANTWORT ===

{schritt1}Prüfe jede dieser Anforderungen einzeln und wörtlich, in genau dieser Reihenfolge von hinten nach vorne:

{liste}

Regeln:
{regeln}
- Übernimm keine Behauptung des Bearbeiters, prüfe selbst.
- Fehlt in der Aufgabe eine nötige Angabe und der Bearbeiter hat danach gefragt, statt zu raten, dann sind alle davon abhängigen Anforderungen OK.
- Ist eine Nummer nur Erklärung oder trifft sie nicht zu, dann schreibe OK mit dem Beleg „keine Anforderung“.

Deine Schlussantwort besteht nur aus einer Zeile je Nummer, keine Nummer auslassen:

[Nummer] OK: Beleg
[Nummer] FEHLER: was genau falsch ist, mit gefundenem und richtigem Wert
[Nummer] UNKLAR: was sich nicht prüfen ließ
"""
SCHRITT1 = """Schreibe zuerst das Prüfprogramm {skript}. Es wird so gestartet:

    python3 {skript} {ergebnis} {vorher}

- Es prüft alles, was sich berechnen, zählen oder vergleichen lässt. Bei Programmcode ruft es ihn mit eigenen Testfällen auf. Leg die richtigen Ergebnisse vorher aus der Aufgabe fest, nicht aus dem Code.
- Für jeden Fehler gibt es eine Zeile aus: FEHLER [Nummer]: Grund
- Als letzte Zeile gibt es immer FERTIG aus.
- Es ändert keine Dateien.

Starte es und nutze seine Ausgabe für deine Urteile.

"""
KORREKTUR = """Eine Aufgabe wurde bearbeitet, die Prüfung hat Fehler gefunden. Berichtige das Ergebnis im Ordner {ordner}.

=== AUFGABE ===
{aufgabe}
=== ENDE DER AUFGABE ===

=== BISHERIGE SCHLUSSANTWORT ===
{antwort}
=== ENDE DER SCHLUSSANTWORT ===

Gefundene Fehler:
{fehler}

Der Stand vor der Bearbeitung liegt in {vorher}. Dort nichts ändern.

Regeln:
{regeln}
- Vergleiche jeden Fehler mit dem genauen Wortlaut der Aufgabe. Ist ein Einwand falsch, ändere dafür nichts.
- Was richtig ist, bleibt unverändert.
- Fehlt eine nötige Angabe, rate nicht: Stelle den alten Stand der Datei wieder her und frage nach.

Gib zum Schluss die vollständige Schlussantwort zur ursprünglichen Aufgabe, nicht nur die Änderungen.
"""


def anforderungen(aufgabe):
    """Zerlegt den Auftrag ohne Modell in nummerierte Punkte: Listenpunkte und Sätze. So kann keiner verloren gehen."""
    bloecke = []
    neu = True
    for zeile in aufgabe.splitlines():
        if not zeile.strip():
            neu = True
        elif re.match(r"(?: {4,}|\t)", zeile) and bloecke:   # eingerückte Vorlage gehört zum Satz davor
            bloecke[-1][1].append(zeile.strip())
            neu = True
        elif neu or re.match(r"\s*(?:[-*+]|\d+[.)])\s", zeile) or not bloecke:
            bloecke.append(([zeile.strip()], []))
            neu = False
        else:
            bloecke[-1][0].append(zeile.strip())
    aus = []
    for text, vorlage in bloecke:
        saetze = re.split(r"(?<=[^\W\d_]{2}[.!?])\s+|(?<=[`\")][.!?])\s+", re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", " ".join(text)))
        saetze = [s for s in saetze if re.search(r"\w", s)]
        if vorlage and saetze:
            saetze[-1] += " / ".join(["", *vorlage])
        aus += saetze
    return aus


def urteile_lesen(antwort, nummern):
    """{Nummer: (Urteil, Beleg)}. Ohne Beleg zählt ein Urteil nicht."""
    aus = {}
    for z in antwort.splitlines():
        m = re.match(r"^[\s>*_`-]*\[?(\d+)\]?[\s.:)*_`-]*(OK|FEHLER|UNKLAR)\b[\s:*_`–—-]*(.*)$", z)
        if m and int(m.group(1)) in nummern and re.search(r"\w", m.group(3)):
            aus[int(m.group(1))] = (m.group(2), m.group(3).strip())
    return aus


def ohne_anzeige(antwort, laenge=6000):
    """Hermes stellt der Antwort angezeigte Dateiänderungen voran (Zeilen mit │). Die gehören nicht zur Antwort."""
    return "\n".join(z for z in antwort.splitlines() if not z.startswith("│")).strip()[-laenge:]


def dateien(ordner):
    return {str(p.relative_to(ordner)): p.read_bytes() for p in Path(ordner).rglob("*")
            if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts}


def unterschiede(vorher, nachher):
    a, b = dateien(vorher), dateien(nachher)
    return ([f"{n} (neu)" for n in sorted(b.keys() - a.keys())] + [f"{n} (gelöscht)" for n in sorted(a.keys() - b.keys())]
            + [f"{n} (geändert)" for n in sorted(a.keys() & b.keys()) if a[n] != b[n]])


def starten(befehl, ordner, home, shell=False, sekunden=60):
    """Rückgabe: (Rückgabewert oder None nach Zeitablauf, Ausgabe)."""
    try:
        r = subprocess.run(befehl, shell=shell, cwd=ordner, capture_output=True, text=True, errors="replace", timeout=sekunden,
                           stdin=subprocess.DEVNULL, env={**os.environ, "HOME": str(home), "PYTHONIOENCODING": "utf-8",
                                                          "PYTHONDONTWRITEBYTECODE": "1"})
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return None, f"nach {sekunden} Sekunden abgebrochen"


class Prueflauf:
    """Vor der Aufgabe anlegen (merkt sich den Ausgangszustand), danach pruefen() aufrufen."""

    def __init__(self, modell, aufgabe, ordner, stamm, args, befehle=(), korrekturen=KORREKTUREN):
        self.modell, self.aufgabe, self.ordner, self.stamm = modell, aufgabe, Path(ordner), str(stamm)
        self.args, self.befehle, self.korrekturen = args, list(befehle), korrekturen
        groessen = []
        for p in self.ordner.rglob("*"):
            if p.is_file() and not p.is_symlink():
                groessen.append(p.stat().st_size)
                if len(groessen) > MAX_DATEIEN or sum(groessen) > MAX_BYTES:
                    raise mv.Abbruch(f"{ordner} ist zu groß für den Prüflauf. Bitte einen eigenen Ordner für die Aufgabe nehmen.")
        self.punkte = dict(enumerate(anforderungen(aufgabe) + IMMER, 1))
        self.arbeit = Path(tempfile.mkdtemp(prefix="prueflauf-"))
        self.vorher = self.arbeit / "vorher"
        shutil.copytree(self.ordner, self.vorher, symlinks=True)
        self.sitzungen, self.nr, self.antwort, self.code = [], 0, "", 0

    def fragen(self, name, prompt, ordner):
        lauf = mv.frage_hermes(self.modell, prompt, ordner, f"{self.stamm}_{name}", self.args, self.args.zeitlimit)
        if lauf["zeit_um"]:
            mv.warten_bis_frei(lauf["sitzung"])
        if lauf["sitzung"]:
            self.sitzungen.append(lauf["sitzung"])
        return lauf

    def kopie(self, name):
        ziel = self.arbeit / name
        shutil.copytree(self.ordner, ziel, symlinks=True)
        return ziel

    def feste_pruefungen(self):
        """Ohne Modell: eigene Prüfbefehle und lesbare Dateien. Geht vor dem Urteil des Modells."""
        fehler = []
        for n, befehl in enumerate(self.befehle, 1):
            code, text = starten(befehl, self.kopie(f"fest{self.nr}_{n}"), self.arbeit, shell=True, sekunden=300)
            if code != 0:
                fehler.append(f"Prüfbefehl `{befehl}` schlägt fehl: {text[-800:]}")
        alt = dateien(self.vorher)
        for name, inhalt in dateien(self.ordner).items():
            if alt.get(name) == inhalt:
                continue
            try:
                if name.endswith(".py"):
                    compile(inhalt, name, "exec")
                elif name.endswith(".json"):
                    json.loads(inhalt)
            except (SyntaxError, ValueError) as f:
                fehler.append(f"{name} ist nicht lesbar: {f}")
        return fehler

    def pruefrunde(self):
        """Ein Prüfdurchgang, bei Lücken ein zweiter Versuch. Rückgabe: (Fehler, Offenes)."""
        fehler, urteile, programm_lief = self.feste_pruefungen(), {}, False
        stand = dateien(self.ordner)
        for _ in range(2):
            self.nr += 1
            offen = [n for n in self.punkte if n not in urteile] or [max(self.punkte)]
            ort = self.arbeit / f"pruefung{self.nr}"
            ort.mkdir()
            skript, ergebnis = ort / "pruefung.py", self.kopie(f"pruefung{self.nr}/ergebnis")
            # Der Prüfer sieht nur die Kopie, auch in den Pfaden der Aufgabe und der Antwort.
            um = lambda t: t.replace(str(self.ordner), str(ergebnis))
            werte = {"skript": skript, "ergebnis": ergebnis, "vorher": self.vorher}
            lauf = self.fragen(f"pruefung{self.nr}", PRUEFEN.format(
                **{k: v for k, v in werte.items() if k != "skript"}, aufgabe=um(self.aufgabe), antwort=um(ohne_anzeige(self.antwort)),
                geaendert=", ".join(unterschiede(self.vorher, self.ordner)[:50]) or "keine", regeln=REGELN,
                schritt1="" if programm_lief else SCHRITT1.format(**werte),
                liste="\n".join(f"[{n}] {um(self.punkte[n])}" for n in sorted(offen, reverse=True))), ort)
            if dateien(self.ordner) != stand:
                return fehler, ["Prüfer hat das Ergebnis selbst verändert"]
            urteile.update(urteile_lesen(lauf["antwort"], offen))
            if not programm_lief and skript.is_file():
                shutil.copy(skript, f"{self.stamm}_pruefung{self.nr}.py")
                # Selbst starten, auf einer frischen Kopie: eine behauptete Ausgabe zählt nicht.
                _, text = starten([sys.executable, str(skript), str(self.kopie(f"probe{self.nr}")), str(self.vorher)], ort, self.arbeit)
                zeilen = [z.strip() for z in text.splitlines()]
                programm_lief = "FERTIG" in zeilen
                if programm_lief:
                    fehler += [f"Prüfprogramm: {z}" for z in zeilen if re.match(r"FEHLER\b", z)][:20]
            if programm_lief and len(urteile) == len(self.punkte):
                break
        fehler += [f"Anforderung „{self.punkte[n]}“: {t}" for n, (u, t) in sorted(urteile.items()) if u == "FEHLER"]
        offen = [f"Anforderung „{self.punkte[n]}“: {t}" for n, (u, t) in sorted(urteile.items()) if u == "UNKLAR"]
        offen += [f"Nicht beurteilt: „{t}“" for n, t in self.punkte.items() if n not in urteile]
        if not programm_lief:
            offen.append("Prüfprogramm fehlt oder läuft nicht durch")
        return fehler, offen

    def pruefen(self, antwort):
        """Rückgabe: dict mit verifiziert, korrekturen, offen, antwort, sitzungen, code."""
        self.antwort = antwort
        korrekturen = 0
        try:
            while True:
                print(f"    Prüflauf {korrekturen + 1} ...", flush=True)
                fehler, offen = self.pruefrunde()
                if not fehler or korrekturen >= self.korrekturen:
                    break
                korrekturen += 1
                print(f"    {len(fehler)} Einwände, Korrektur {korrekturen} ...", flush=True)
                shutil.copytree(self.ordner, f"{self.stamm}.vor_korrektur{korrekturen}", symlinks=True)
                lauf = self.fragen(f"korrektur{korrekturen}", KORREKTUR.format(
                    ordner=self.ordner, aufgabe=self.aufgabe, antwort=ohne_anzeige(self.antwort), vorher=self.vorher,
                    fehler="\n".join(f"- {f}" for f in fehler), regeln=REGELN), self.ordner)
                if lauf["zeit_um"] or lauf["code"] != 0:
                    self.code = lauf["code"] or 1
                    offen = [*fehler, "Korrektur abgebrochen, Ergebnis eventuell unvollständig"]
                    fehler = []
                    break
                self.antwort = lauf["antwort"]
        finally:
            shutil.rmtree(self.arbeit, ignore_errors=True)
        return {"verifiziert": not fehler and not offen, "korrekturen": korrekturen, "offen": fehler + offen,
                "antwort": self.antwort, "sitzungen": self.sitzungen, "code": self.code}


def main():
    a = argparse.ArgumentParser(description="Hermes-Aufgabe mit erzwungenem Prüflauf", allow_abbrev=False)
    a.add_argument("aufgabe", nargs="?", help="Text der Aufgabe, ohne Angabe von der Standardeingabe")
    a.add_argument("--datei", type=Path, help="Aufgabe aus dieser Textdatei")
    a.add_argument("--ordner", type=Path, required=True, help="Arbeitsordner der Aufgabe")
    a.add_argument("--modell", default=mv.MODELLE[0], help=f"Modellname (Standard {mv.MODELLE[0]})")
    a.add_argument("--pruefbefehl", action="append", default=[], metavar="BEFEHL",
                   help="eigene feste Prüfung, läuft in einer Kopie des Ordners, Rückgabewert 0 = gut (mehrfach möglich)")
    a.add_argument("--korrekturen", type=int, default=KORREKTUREN, metavar="N", help=f"höchstens so viele (Standard {KORREKTUREN})")
    a.add_argument("--provider", help="Hermes-Provider, falls nicht der eingestellte gelten soll")
    a.add_argument("--zeitlimit", type=float, default=45, metavar="MIN", help="Minuten je Durchgang (Standard 45)")
    a.add_argument("--max-schritte", type=int, default=80, metavar="N", help="Werkzeugrunden je Durchgang (Standard 80)")
    args = a.parse_args()
    if args.datei and args.aufgabe:
        a.error("Aufgabe entweder als Text oder mit --datei")
    try:
        mv.sicherheitscheck()
        aufgabe = args.datei.read_text(encoding="utf-8") if args.datei else args.aufgabe or sys.stdin.read()
        ordner = args.ordner.expanduser().resolve()
        if not aufgabe.strip():
            raise mv.Abbruch("Keine Aufgabe angegeben.")
        if not ordner.is_dir() or ordner == mv.HOME.resolve() or ordner in mv.HOME.resolve().parents:
            raise mv.Abbruch(f"{ordner} gibt es nicht oder ist kein eigener Arbeitsordner.")
        aus = mv.BASIS / "prueflauf" / f"{datetime.now():%Y-%m-%d_%H%M%S}"
        aus.mkdir(parents=True)
        text = f"Arbeite im Ordner {ordner}.\n\n{aufgabe}"
        p = Prueflauf(args.modell, text, ordner, aus / "lauf", args, args.pruefbefehl, args.korrekturen)
        print("Aufgabe läuft ...", flush=True)
        lauf = p.fragen("aufgabe", text, ordner)
        if lauf["zeit_um"] or lauf["code"] != 0:
            raise mv.Abbruch(f"Hermes hat die Aufgabe nicht beendet: {lauf['meldung'][:300]}\nNICHT VERIFIZIERT")
        e = p.pruefen(lauf["antwort"])
    except mv.Abbruch as f:
        print(f"\nAbgebrochen: {f}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nVon Hand abgebrochen, NICHT VERIFIZIERT", file=sys.stderr)
        return 2
    print(f"\n{ohne_anzeige(e['antwort'])}\n\n{'VERIFIZIERT' if e['verifiziert'] else 'NICHT VERIFIZIERT'}, Korrekturen: {e['korrekturen']}")
    for o in e["offen"]:
        print(f"- {o}")
    print(f"Belege: {aus}")
    return 0 if e["verifiziert"] else 1


if __name__ == "__main__":
    sys.exit(main())
