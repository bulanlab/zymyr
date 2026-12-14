"""Class journal for the teacher: roster, who is flying, and every assessed attempt.

Attempts are recorded from the server's own assessment (never from a client claim), keyed
by control session, so a student cannot write "passed" for themselves. The journal is
saved outside the supervisor lock: callers mark it dirty under the lock and call flush()
after releasing it, so a slow disk never delays control ticks.
"""
import json
import threading
import time
from pathlib import Path

from .core import FlightError

MAX_NAME = 40
MAX_ROSTER = 60
MAX_ATTEMPTS = 3000


def clean_name(value):
    if not isinstance(value, str):
        raise FlightError("INVALID_ARGUMENT", "Name must be text")
    name = " ".join(value.split())
    if not name or len(name) > MAX_NAME or any(ord(c) < 32 for c in name):
        raise FlightError("INVALID_ARGUMENT", "Name must be 1-%d printable characters" % MAX_NAME)
    return name


class ClassJournal:
    def __init__(self, path=None, clock=time.time):
        self.path = Path(path) if path else None
        self.clock = clock
        self.roster = []
        self.pilot = None
        self.sessions = {}  # control session -> pilot name
        self.attempts = []
        self.dirty = False
        self.io = threading.Lock()
        if self.path and self.path.exists():
            try:
                saved = json.loads(self.path.read_text())
                self.roster = [clean_name(n) for n in saved.get("roster", [])][:MAX_ROSTER]
                self.attempts = list(saved.get("attempts", []))[-MAX_ATTEMPTS:]
            except (ValueError, FlightError, OSError):
                # A damaged journal must not stop the flight service; keep it aside.
                self.path.replace(self.path.with_suffix(".damaged"))

    # --- called under the supervisor lock -------------------------------------------
    def set_roster(self, names):
        if not isinstance(names, list) or len(names) > MAX_ROSTER:
            raise FlightError("INVALID_ARGUMENT", "Roster must be a list of at most %d names" % MAX_ROSTER)
        roster = []
        for n in names:
            n = clean_name(n)
            if n not in roster:
                roster.append(n)
        self.roster = roster
        if self.pilot is not None and roster and self.pilot not in roster:
            self.pilot = None
        self.dirty = True
        return self.roster

    def set_pilot(self, name):
        if name is None or name == "":
            self.pilot = None
            return None
        name = clean_name(name)
        if self.roster and name not in self.roster:
            raise FlightError("INVALID_ARGUMENT", "Name is not on the class list")
        self.pilot = name
        return name

    def bind(self, session):
        self.sessions[session] = self.pilot
        if len(self.sessions) > 500:
            for key in list(self.sessions)[:-500]:
                del self.sessions[key]

    def record(self, session, lesson, assessment, kind):
        if not session or not isinstance(lesson, str) or not isinstance(assessment, dict):
            return
        entry = dict(session=session, lesson=lesson, pilot=self.sessions.get(session),
                     status=assessment.get("status"), code=assessment.get("code"),
                     message=assessment.get("message"), kind=kind,
                     time=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.clock())))
        for i, old in enumerate(self.attempts):
            if old["session"] == session and old["lesson"] == lesson:
                entry["time"] = old["time"]
                if old != entry:
                    self.attempts[i] = entry
                    self.dirty = True
                return
        self.attempts.append(entry)
        self.attempts = self.attempts[-MAX_ATTEMPTS:]
        self.dirty = True

    def snapshot(self, active_session=None, limit=500):
        return dict(roster=list(self.roster), pilot=self.pilot,
                    flying=self.sessions.get(active_session) if active_session else None,
                    attempts=list(self.attempts[-limit:]))

    # --- called without the supervisor lock -----------------------------------------
    def flush(self):
        if not self.path or not self.dirty:
            return
        with self.io:
            data = json.dumps(dict(schema=1, roster=self.roster, attempts=self.attempts), ensure_ascii=False, indent=1)
            self.dirty = False
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(data)
            temporary.replace(self.path)


def progress(snapshot):
    """Best result per pilot and lesson: passed > failed > anything else."""
    rank = {"passed": 3, "failed": 2}
    table = {}
    for a in snapshot["attempts"]:
        if not a.get("pilot"):
            continue
        cell = table.setdefault(a["pilot"], {})
        old = cell.get(a["lesson"])
        if old is None or rank.get(a["status"], 1) > rank.get(old, 1):
            cell[a["lesson"]] = a["status"]
    return table
