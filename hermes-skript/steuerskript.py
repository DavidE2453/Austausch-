"""Läuft auf dem KI-Server, solange der Test verbunden ist. ki_server.py schickt es per SSH, es wird dort nicht gespeichert.

Endet die Verbindung, egal warum, holt es die alte models.ini zurück und startet llama.cpp neu.
"""
import fcntl
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

STILLE = 300   # Sekunden ohne Lebenszeichen vom Hermes-Rechner, danach gilt die Verbindung als verloren
INI, SICHERUNG, TESTSTAND = "models.ini", "models.ini.vor-test.bak", "models.ini.teststand"
MTP = ("spec-type", "spec-draft-n-max")


class Fehler(Exception):
    pass


def lies(pfad):
    with open(pfad, encoding="utf-8", newline="") as f:
        return f.read()


def schreib(pfad, text):   # am selben Platz, weil Docker die Datei einzeln eingebunden haben kann
    with open(pfad, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())


def befehl(*teile, zeit=600):
    try:
        r = subprocess.run(teile, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=zeit)
    except FileNotFoundError:
        raise Fehler(f"Befehl {teile[0]} fehlt auf dem KI-Server")
    except subprocess.TimeoutExpired:
        raise Fehler(f"{' '.join(teile[:3])} antwortet nicht")
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode:
        if "permission denied" in text.lower():
            raise Fehler("Dieser Benutzer darf Docker auf dem KI-Server nicht bedienen")
        raise Fehler(f"{' '.join(teile[:3])}: {(text.strip().splitlines() or ['Fehler'])[-1]}")
    return text


def umgeschrieben(alt, modell, werte, weg):
    """Setzt Werte nur im Abschnitt des Modells. weg: Einträge, die vorher dort entfernt werden."""
    kopf = re.findall(r"(?m)^\[" + re.escape(modell) + r"\][ \t]*\r?\n", alt)
    if len(kopf) != 1:
        raise Fehler(f"Abschnitt [{modell}] in models.ini nicht eindeutig gefunden")
    vor, rest = alt.split(kopf[0])
    ende = re.search(r"(?m)^\[", rest)
    ende = ende.start() if ende else len(rest)
    teil = re.sub(r"(?m)^[ \t]*(?:" + "|".join(map(re.escape, weg)) + r")[ \t]*=.*\n?", "", rest[:ende]) if weg else rest[:ende]
    return vor + kopf[0] + "".join(f"{k} = {v}\n" for k, v in werte.items()) + teil + rest[ende:]


class Server:
    def __init__(self):
        self.original = self.gesetzt = self.sperre = None

    def neustart(self):
        befehl("docker", "compose", "up", "-d", "--force-recreate", "--pull", "never")

    def start(self, ordner, container):
        try:
            os.chdir(ordner)
            self.sperre = open(".modellvergleich.sperre", "w")
            original = lies(INI)
            if not os.access(INI, os.W_OK):
                raise PermissionError
        except FileNotFoundError:
            raise Fehler(f"{ordner}/models.ini nicht gefunden")
        except PermissionError:
            raise Fehler(f"Dieser Benutzer darf in {ordner} nicht schreiben")
        for _ in range(120):   # ein abgebrochener Test stellt eventuell gerade noch zurück
            try:
                fcntl.flock(self.sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                time.sleep(1)
        else:
            raise Fehler("Ein anderer Test steuert den KI-Server gerade")
        self.container = container
        laufend = befehl("docker", "ps", "--format", "{{.Names}}", zeit=60).split()
        if "llama-bench" in laufend:
            raise Fehler("Auf dem KI-Server läuft noch ein Benchmark (llama-bench)")
        if container not in laufend:
            raise Fehler(f"Container {container} läuft nicht")
        original, rest = lies(INI), False
        if os.path.exists(SICHERUNG):   # Rest eines Tests, der nicht zurückstellen konnte, z. B. nach Stromausfall
            if original not in (lies(SICHERUNG), lies(TESTSTAND) if os.path.exists(TESTSTAND) else None):
                raise Fehler(f"models.ini wurde nach einem abgebrochenen Test geändert. Bitte prüfen, dann {ordner}/{SICHERUNG} löschen")
            rest = True
            original = lies(SICHERUNG)
            schreib(INI, original)
            self.neustart()
            self.aufraeumen()
        self.original = self.gesetzt = original
        return {"rest": rest}

    def aufraeumen(self):
        for p in (TESTSTAND, SICHERUNG):
            if os.path.exists(p):
                os.remove(p)

    def stufe(self, modell, mtp, sampling):
        """mtp: None (wie bisher), aus oder Zahl. sampling: None oder Werte. Basis ist immer die alte models.ini."""
        if lies(INI) != self.gesetzt:
            raise Fehler("models.ini wurde während des Tests von Hand geändert")
        neu = self.original
        if mtp is not None:
            neu = umgeschrieben(neu, modell, {} if mtp == "aus" else {"spec-type": "draft-mtp", "spec-draft-n-max": mtp}, MTP)
        if sampling:
            neu = umgeschrieben(neu, modell, sampling, tuple(sampling))
        if neu == self.gesetzt:
            return {"neu": False}
        if not os.path.exists(SICHERUNG):
            shutil.copy2(INI, SICHERUNG)
        schreib(TESTSTAND, neu)
        self.gesetzt = neu
        schreib(INI, neu)
        self.neustart()
        return {"neu": True}

    def zurueck(self):
        if self.original is None or not os.path.exists(SICHERUNG):
            return {"geaendert": False}
        if lies(INI) not in (self.gesetzt, self.original):
            raise Fehler(f"models.ini wurde von Hand geändert und bleibt so. Alter Stand: {SICHERUNG}")
        if self.gesetzt != self.original or lies(INI) != self.original:
            schreib(INI, self.original)
            self.neustart()
        self.gesetzt = self.original
        self.aufraeumen()
        return {"geaendert": True}

    def uhr(self):
        return {"zeit": time.time()}

    def messen(self, seit):
        """Tempo aller Anfragen seit dem Zeitpunkt, aus dem Log von llama.cpp."""
        text = befehl("docker", "logs", "--since", f"{seit:.3f}", self.container, zeit=120)
        paare = lambda muster: [(float(a), int(b)) for a, b in re.findall(muster, text)]
        lesen = paare(r"prompt eval time\s*=\s*([\d.]+) ms\s*/\s*(\d+)")
        antwort = paare(r"(?<!prompt )eval time\s*=\s*([\d.]+) ms\s*/\s*(\d+)")
        mtp = paare(r"draft acceptance\s*=.*?\(\s*(\d+) accepted\s*/\s*(\d+) generated")
        return {"anfragen": len(antwort), "ms": sum(a for a, _ in antwort), "token": sum(b for _, b in antwort),
                "lesen_ms": sum(a for a, _ in lesen), "lesen_token": sum(b for _, b in lesen),
                "mtp_ja": int(sum(a for a, _ in mtp)), "mtp_alle": sum(b for _, b in mtp)}

    def abfragen(self, url):
        """Fragt llama.cpp mit dem Schlüssel, der auf dem KI-Server liegt. Er verlässt den Server nicht."""
        kopf = {"Authorization": "Bearer " + lies("api-key.txt").strip()} if os.path.exists("api-key.txt") else {}
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(url, headers=kopf), timeout=20) as a:
                return {"json": json.loads(a.read().decode("utf-8"))}
        except urllib.error.HTTPError as f:
            raise Fehler(f"KI-Server antwortet mit Fehler {f.code}")


def antworten(d):
    try:
        sys.stdout.write(json.dumps(d) + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def main():
    for s in (signal.SIGHUP, signal.SIGPIPE):
        signal.signal(s, signal.SIG_IGN)

    def ende(*_):
        raise SystemExit
    signal.signal(signal.SIGTERM, ende)
    signal.signal(signal.SIGINT, ende)
    post = queue.Queue()

    def lesen():
        for zeile in iter(sys.stdin.buffer.readline, b""):
            post.put(zeile)
        post.put(None)
    threading.Thread(target=lesen, daemon=True).start()
    server = Server()
    antworten({"bereit": True})
    try:
        while True:
            zeile = post.get(timeout=STILLE)
            if zeile is None:
                break
            d = json.loads(zeile.decode("utf-8"))
            if d["tu"] == "puls":
                continue
            try:
                if d["tu"] not in ("start", "stufe", "zurueck", "uhr", "messen", "abfragen"):
                    raise Fehler("Unbekannter Befehl")
                antworten({"nr": d["nr"], "ok": getattr(server, d["tu"])(**d["mit"])})
            except Exception as f:
                antworten({"nr": d["nr"], "fehler": str(f) if isinstance(f, Fehler) else repr(f)})
    except queue.Empty:
        pass
    finally:
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, signal.SIG_IGN)
        try:
            server.zurueck()
        except Exception:
            pass   # Sicherung liegt noch da, der nächste Test holt sie zurück


main()
