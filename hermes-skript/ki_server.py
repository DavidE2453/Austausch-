"""Steuert den KI-Server während eines Tests per SSH. Anmeldung mit Benutzer und Passwort.

Das Passwort steht nur im Speicher: nicht in Dateien, Befehlszeilen, Umgebungsvariablen oder im Log.
"""
import fcntl
import getpass
import json
import os
import pty
import queue
import re
import select
import signal
import subprocess
import sys
import tempfile
import termios
import threading
import time
from pathlib import Path

STEUERSKRIPT = Path(__file__).resolve().parent / "steuerskript.py"
LADER = "python3 -u -c 'import sys; exec(sys.stdin.buffer.read(int(sys.stdin.buffer.readline())).decode())'"
OPTIONEN = ["-T", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=6", "-o", "ControlMaster=no",
            "-o", "ControlPath=none", "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes", "-o", "PubkeyAuthentication=no"]
FRAGE = rb"(?i)(password|passwort|kennwort)[^\n]*: ?$"
ABGELEHNT = "Anmeldung abgelehnt: Benutzer oder Passwort falsch, oder der KI-Server erlaubt keine Anmeldung mit Passwort"


class ServerFehler(Exception):
    pass


def anmeldung_fragen(adresse):
    """Fragt am Terminal. Ist der Server noch unbekannt, fragt ssh hier auch nach seinem Fingerabdruck."""
    if not sys.stdin.isatty():
        raise ServerFehler("Für Benutzer und Passwort bitte in einem Terminal starten, ohne nohup und ohne &")
    try:
        benutzer = input("Benutzer auf dem KI-Server: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._@-]*", benutzer):
            raise ServerFehler("Ungültiger Benutzername")
        subprocess.run(["ssh", *OPTIONEN, "-o", "StrictHostKeyChecking=ask", "-o", "PreferredAuthentications=none", "-l", benutzer, "--", adresse, "true"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return benutzer, getpass.getpass("Passwort: ")
    except FileNotFoundError:
        raise ServerFehler("Befehl ssh fehlt. Installieren mit: sudo apt install openssh-client") from None
    except EOFError:
        raise ServerFehler("Keine Eingabe") from None


class Steuerung:
    def __init__(self, adresse, benutzer, passwort):
        self.nr, self.schloss, self.post = 0, threading.Lock(), queue.Queue()
        self.meldungen = tempfile.TemporaryFile()
        haupt, neben = pty.openpty()
        self.terminal = haupt   # offen halten, sonst beendet sich ssh
        self.p = subprocess.Popen(
            ["ssh", *OPTIONEN, "-o", "StrictHostKeyChecking=yes", "-o", "NumberOfPasswordPrompts=1",
             "-o", "PreferredAuthentications=keyboard-interactive,password", "-l", benutzer, "--", adresse, LADER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.meldungen, start_new_session=True,
            preexec_fn=lambda: fcntl.ioctl(neben, termios.TIOCSCTTY, 0), pass_fds=(neben,), env={**os.environ, "LC_ALL": "C"})
        os.close(neben)
        try:
            self._anmelden(passwort)
            code = STEUERSKRIPT.read_bytes()
            self.p.stdin.write(b"%d\n" % len(code) + code)
            self.p.stdin.flush()
            threading.Thread(target=self._lesen, daemon=True).start()
            self._bereit_abwarten()
        except OSError:
            grund = self._grund()
            self.schliessen()
            raise ServerFehler(grund) from None
        except BaseException:
            self.schliessen()
            raise
        threading.Thread(target=self._puls, daemon=True).start()

    def _anmelden(self, passwort):
        text, ende = b"", time.time() + 60
        while time.time() < ende:
            if self.p.poll() is not None:
                raise ServerFehler(self._grund())
            if select.select([self.terminal], [], [], 0.2)[0]:
                try:
                    text += os.read(self.terminal, 4096)
                except OSError:
                    time.sleep(0.2)
                    continue
                if re.search(FRAGE, text):
                    os.write(self.terminal, passwort.encode() + b"\n")
                    return
        raise ServerFehler("KI-Server fragt nicht nach dem Passwort")

    def _bereit_abwarten(self):
        text, ende = b"", time.time() + 60
        while time.time() < ende:
            try:
                d = self.post.get(timeout=0.2)
            except queue.Empty:
                if select.select([self.terminal], [], [], 0)[0]:
                    try:
                        text += os.read(self.terminal, 4096)
                    except OSError:
                        pass
                if re.search(FRAGE, text):   # ssh fragt noch einmal, also war es falsch
                    raise ServerFehler(ABGELEHNT)
                continue
            if d is None:
                raise ServerFehler(self._grund())
            return
        raise ServerFehler("KI-Server antwortet nicht")

    def _grund(self):
        """Eigene Worte, damit weder Adresse noch Benutzer im Log landen."""
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        self.meldungen.seek(0)
        text = self.meldungen.read().decode("utf-8", "replace").lower()
        for muster, grund in (("permission denied", ABGELEHNT),
                              ("host key verification failed", "Fingerabdruck des KI-Servers nicht bestätigt oder geändert"),
                              ("connection refused", "KI-Server nimmt kein SSH an"), ("timed out", "KI-Server per SSH nicht erreichbar"),
                              ("no route", "KI-Server per SSH nicht erreichbar"), ("could not resolve", "Name des KI-Servers unbekannt"),
                              ("python3", "python3 fehlt auf dem KI-Server")):
            if muster in text:
                return grund
        return "Verbindung zum KI-Server verloren"

    def _lesen(self):
        for zeile in self.p.stdout:
            try:
                self.post.put(json.loads(zeile))
            except ValueError:
                pass   # Begrüßungstext des Servers
        self.post.put(None)

    def _antwort(self, zeit):
        try:
            d = self.post.get(timeout=zeit)
        except queue.Empty:
            raise ServerFehler("KI-Server antwortet nicht") from None
        if d is None:
            self.post.put(None)
            raise ServerFehler(self._grund())
        return d

    def _senden(self, d):
        with self.schloss:
            self.p.stdin.write(json.dumps(d).encode() + b"\n")
            self.p.stdin.flush()

    def _puls(self):
        while self.p.poll() is None:
            time.sleep(30)
            try:
                self._senden({"tu": "puls"})
            except (OSError, ValueError):
                return

    def tu(self, was, **mit):
        self.nr += 1
        nr = self.nr
        try:
            self._senden({"nr": nr, "tu": was, "mit": mit})
        except (OSError, ValueError):
            raise ServerFehler(self._grund()) from None
        while True:
            d = self._antwort(1500)
            if d.get("nr") == nr:   # Antworten auf unterbrochene Befehle überspringen
                if "fehler" in d:
                    raise ServerFehler(d["fehler"])
                return d["ok"]

    def schliessen(self):
        """Danach stellt das Steuerskript von selbst zurück, falls das noch nicht geschehen ist."""
        try:
            self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.terminate()
        try:
            os.close(self.terminal)
        except OSError:
            pass


def in_den_hintergrund(log):
    """Der Test läuft ohne Terminal weiter. Rückgabe: Funktion, die dem Terminal 'läuft' meldet. Der Vordergrund kehrt nicht zurück."""
    lesen, schreiben = os.pipe()
    log.parent.mkdir(parents=True, exist_ok=True)
    ab = log.stat().st_size if log.exists() else 0
    sys.stdout.flush()
    kind = os.fork()
    if kind:
        os.close(schreiben)
        try:
            with open(log, "a+", encoding="utf-8", errors="replace") as f:
                f.seek(ab)
                offen = True
                while offen:
                    offen = not select.select([lesen], [], [], 0.3)[0]
                    print(f.read(), end="", flush=True)
            gut = os.read(lesen, 2) == b"ok"
        except KeyboardInterrupt:
            os.kill(kind, signal.SIGINT)
            print("\nAbgebrochen, der KI-Server wird zurückgestellt.")
            os._exit(1)
        if gut:
            print(f"\nLäuft im Hintergrund, das Terminal kann zu. Log: {log}", flush=True)
        os._exit(0 if gut else 1)
    os.close(lesen)
    os.setsid()
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    ziel, leer = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644), os.open(os.devnull, os.O_RDONLY)
    os.dup2(leer, 0)
    os.dup2(ziel, 1)
    os.dup2(ziel, 2)
    sys.stdout.reconfigure(line_buffering=True)

    def laeuft():
        os.write(schreiben, b"ok")
        os.close(schreiben)
    return laeuft
