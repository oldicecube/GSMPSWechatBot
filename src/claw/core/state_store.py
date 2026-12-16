from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from .state import ClawState
from ..contracts import json_text

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO schema_version VALUES(2);
CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL, revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS tasks(
 id TEXT PRIMARY KEY, goal_key TEXT NOT NULL, intent TEXT NOT NULL, status TEXT NOT NULL,
 terminal_status TEXT, result TEXT, verification TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL,
 deadline REAL NOT NULL, absorbed_at REAL, shared_at REAL, enthusiasm REAL NOT NULL, domain TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS active_goal ON tasks(goal_key)
 WHERE status IN ('CREATED','DISPATCHED','RUNNING','VERIFYING');
CREATE TABLE IF NOT EXISTS outbox(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, created_at REAL NOT NULL,
 consumed_at REAL, attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT);
CREATE TABLE IF NOT EXISTS absorptions(task_id TEXT PRIMARY KEY, event_id TEXT UNIQUE NOT NULL, absorbed_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS signals(
 id TEXT PRIMARY KEY, source TEXT NOT NULL, stream_id TEXT NOT NULL, payload TEXT NOT NULL,
 created_at REAL NOT NULL, expires_at REAL NOT NULL, state TEXT NOT NULL DEFAULT 'PENDING');
CREATE TABLE IF NOT EXISTS messages(
 id TEXT PRIMARY KEY, stream_id TEXT NOT NULL, timestamp REAL NOT NULL, is_self INTEGER NOT NULL, body TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chat_history ON messages(stream_id,timestamp);
CREATE TABLE IF NOT EXISTS sends(
 id TEXT PRIMARY KEY, stream_id TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL,
 created_at REAL NOT NULL, updated_at REAL NOT NULL, receipt TEXT, task_ids TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS boundaries(
 stream_id TEXT NOT NULL, sender TEXT NOT NULL, rule TEXT NOT NULL, evidence_id TEXT NOT NULL,
 created_at REAL NOT NULL, PRIMARY KEY(stream_id,sender,rule));
CREATE TABLE IF NOT EXISTS audit(
 id INTEGER PRIMARY KEY, at REAL NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expressions(
 source_id INTEGER PRIMARY KEY, situation TEXT NOT NULL, expression TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
 task_id TEXT PRIMARY KEY, executor TEXT NOT NULL, body TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS memory_writes(
 id TEXT PRIMARY KEY, body TEXT NOT NULL, state TEXT NOT NULL, external_id TEXT, error TEXT, updated_at REAL NOT NULL);
"""


class StateStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.path, timeout=30, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)
        columns = {x[1] for x in self.db.execute('PRAGMA table_info(outbox)')}
        if 'next_attempt_at' not in columns:
            self.db.execute('ALTER TABLE outbox ADD COLUMN next_attempt_at REAL NOT NULL DEFAULT 0')
        self.db.execute("INSERT OR IGNORE INTO state VALUES(1,?,0)", (json_text(ClawState()),))

    @contextmanager
    def transaction(self):
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def read_state(self) -> ClawState:
        with self._lock:
            return ClawState(**json.loads(self.db.execute("SELECT body FROM state WHERE id=1").fetchone()[0]))

    def mutate(self, fn):
        with self.transaction() as db:
            state = ClawState(**json.loads(db.execute("SELECT body FROM state WHERE id=1").fetchone()[0]))
            result = fn(state)
            state.validate()
            db.execute("UPDATE state SET body=?,revision=revision+1 WHERE id=1", (json.dumps(asdict(state), ensure_ascii=False),))
            return result

    def rows(self, sql, params=()):
        with self._lock:
            return [dict(x) for x in self.db.execute(sql, params).fetchall()]

    def audit(self, kind: str, body: dict):
        body = {**body, 'origin': getattr(self, 'audit_origin', 'runtime')}
        with self.transaction() as db:
            db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (time.time(), kind, json_text(body)))

    def outbox(self, db, event_id: str, kind: str, payload: dict):
        db.execute("INSERT OR IGNORE INTO outbox(id,kind,payload,created_at) VALUES(?,?,?,?)",
                   (event_id, kind, json_text(payload), time.time()))

    def close(self):
        with self._lock:
            self.db.close()
