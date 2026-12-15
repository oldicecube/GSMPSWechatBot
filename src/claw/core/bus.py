import json
import time

from .events import WakeSignal
from ..contracts import json_text


class EventBus:
    def __init__(self, store):
        self.store = store

    def publish(self, signal: WakeSignal):
        with self.store.transaction() as db:
            db.execute("INSERT OR IGNORE INTO signals(id,source,stream_id,payload,created_at,expires_at) VALUES(?,?,?,?,?,?)",
                       (signal.signal_id, signal.source, signal.stream_id, json_text(signal.payload),
                        signal.created_at, signal.expires_at))

    def claim(self, now=None):
        now = time.time() if now is None else now
        with self.store.transaction() as db:
            db.execute("UPDATE signals SET state='EXPIRED' WHERE state='PENDING' AND expires_at<=?", (now,))
            row = db.execute("SELECT * FROM signals WHERE state='PENDING' ORDER BY created_at LIMIT 1").fetchone()
            if row is None:
                return None
            db.execute("UPDATE signals SET state='CLAIMED' WHERE id=? AND state='PENDING'", (row['id'],))
            return WakeSignal(row['id'], row['source'], row['stream_id'], json.loads(row['payload']),
                              row['created_at'], row['expires_at'])

    def finish(self, signal_id, state="HANDLED"):
        if state not in {"HANDLED", "REJECTED", "FAILED", "EXPIRED"}:
            raise ValueError("invalid signal state")
        with self.store.transaction() as db:
            db.execute("UPDATE signals SET state=? WHERE id=? AND state='CLAIMED'", (state, signal_id))

    def reconcile(self):
        # An interrupted decision might already have external effects. Never replay it blindly.
        with self.store.transaction() as db:
            db.execute("UPDATE signals SET state='INTERRUPTED' WHERE state='CLAIMED'")
