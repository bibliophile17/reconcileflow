"""SQLite persistence. Cases and audit events are append-only; status is derived from the audit."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from src.review.workflow import PROPOSALS, next_status

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs(run INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, ids TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id),
  previous TEXT NOT NULL, new TEXT NOT NULL, action TEXT NOT NULL,
  reviewer TEXT NOT NULL CHECK(length(trim(reviewer)) > 0),
  reason TEXT NOT NULL CHECK(length(trim(reason)) > 0),
  at TEXT NOT NULL, previous_hash TEXT NOT NULL UNIQUE, hash TEXT NOT NULL UNIQUE);
"""
FIELDS = ("case_id", "previous", "new", "action", "reviewer", "reason", "at", "previous_hash")

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _hash(event):
    return hashlib.sha256(json.dumps([event[f] for f in FIELDS]).encode()).hexdigest()

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)
            for table in ("cases", "runs", "audit"):
                for verb in ("UPDATE", "DELETE"):
                    db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb} BEFORE {verb} ON {table} "
                               f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def save_run(self, cases):
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            db.executemany("INSERT OR IGNORE INTO cases VALUES(?, ?)",
                           [(c["id"], json.dumps(c)) for c in cases])
            db.execute("INSERT INTO runs(at, ids) VALUES(?, ?)", (_now(), json.dumps([c["id"] for c in cases])))
            db.execute("COMMIT")

    def audit_log(self):
        with closing(self._connect()) as db:
            return [dict(r) for r in db.execute("SELECT * FROM audit ORDER BY seq")]

    def cases(self):
        """Cases of the latest run with their current review status."""
        status = {e["case_id"]: e["new"] for e in self.audit_log()}
        with closing(self._connect()) as db:
            run = db.execute("SELECT ids FROM runs ORDER BY run DESC LIMIT 1").fetchone()
            payloads = dict(db.execute("SELECT id, payload FROM cases").fetchall())
        return [{**json.loads(payloads[i]), "status": status.get(i, "open")}
                for i in (json.loads(run["ids"]) if run else [])]

    def decide(self, case_id, action, reviewer, reason, expected_status):
        if not reviewer.strip() or not reason.strip():
            raise ValueError("reviewer name and reason are required")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")  # one writer at a time; closing rolls back on error
            row = db.execute("SELECT payload FROM cases WHERE id = ?", (case_id,)).fetchone()
            if row is None:
                raise ValueError("unknown exception ID")
            last = db.execute("SELECT new FROM audit WHERE case_id = ? ORDER BY seq DESC LIMIT 1",
                              (case_id,)).fetchone()
            current = last["new"] if last else "open"
            if current != expected_status:
                raise ValueError(f"status changed to '{current}'; reload before deciding")
            new = next_status(current, action)
            case = json.loads(row["payload"])
            if new == "approved" and case["category"] in PROPOSALS:
                used = {(e["sha256"], e["row"]) for e in case["evidence"]}
                others = db.execute("SELECT c.payload FROM audit a JOIN cases c ON c.id = a.case_id "
                                    "WHERE a.new = 'approved'").fetchall()
                for other in (json.loads(o["payload"]) for o in others):
                    if other["category"] in PROPOSALS and used & {(e["sha256"], e["row"]) for e in other["evidence"]}:
                        raise ValueError(f"a record here is already approved in {other['id']}")
            tip = db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            event = dict(zip(FIELDS, (case_id, current, new, action, reviewer.strip(), reason.strip(),
                                      _now(), tip["hash"] if tip else "start")))
            db.execute(f"INSERT INTO audit({','.join(FIELDS)},hash) VALUES({','.join('?' * 9)})",
                       (*event.values(), _hash(event)))
            db.execute("COMMIT")
        return new

    def verify_audit(self):
        previous = "start"
        for event in self.audit_log():
            if event["previous_hash"] != previous or event["hash"] != _hash(event):
                return False
            previous = event["hash"]
        return True
