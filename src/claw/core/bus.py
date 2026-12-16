import json
import time

from .events import WakeSignal
from ..contracts import json_text


class EventBus:
    def __init__(self, store):
        self.store = store

    def publish(self, signal: WakeSignal):
        with self.store.transaction() as db:
            inserted = db.execute("INSERT OR IGNORE INTO signals(id,source,stream_id,payload,created_at,expires_at) VALUES(?,?,?,?,?,?)",
                       (signal.signal_id, signal.source, signal.stream_id, json_text(signal.payload),
                        signal.created_at, signal.expires_at)).rowcount
            if inserted:
                db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (signal.created_at, 'wake_published', json_text({'signal_id': signal.signal_id, 'source': signal.source, 'stream_id': signal.stream_id})))

    def claim(self, now=None):
        now = time.time() if now is None else now
        with self.store.transaction() as db:
            expired = db.execute("SELECT id,source,stream_id FROM signals WHERE state='PENDING' AND expires_at<=?", (now,)).fetchall()
            db.execute("UPDATE signals SET state='EXPIRED' WHERE state='PENDING' AND expires_at<=?", (now,))
            for item in expired:
                db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (now, 'wake_expired', json_text({'signal_id': item['id'], 'source': item['source'], 'stream_id': item['stream_id']})))
            row = db.execute("SELECT * FROM signals WHERE state='PENDING' ORDER BY created_at LIMIT 1").fetchone()
            if row is None:
                return None
            db.execute("UPDATE signals SET state='CLAIMED' WHERE id=? AND state='PENDING'", (row['id'],))
            db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (now, 'wake_claimed', json_text({'signal_id': row['id'], 'source': row['source'], 'stream_id': row['stream_id']})))
            return WakeSignal(row['id'], row['source'], row['stream_id'], json.loads(row['payload']),
                              row['created_at'], row['expires_at'])

    def finish(self, signal_id, state="HANDLED"):
        if state not in {"HANDLED", "REJECTED", "FAILED", "EXPIRED"}:
            raise ValueError("invalid signal state")
        with self.store.transaction() as db:
            row = db.execute("SELECT source,stream_id FROM signals WHERE id=? AND state='CLAIMED'", (signal_id,)).fetchone()
            changed = db.execute("UPDATE signals SET state=? WHERE id=? AND state='CLAIMED'", (state, signal_id)).rowcount
            if changed:
                db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (time.time(), 'wake_finished', json_text({'signal_id': signal_id, 'source': row['source'], 'stream_id': row['stream_id'], 'state': state})))

    def reconcile(self):
        # An interrupted decision might already have external effects. Never replay it blindly.
        with self.store.transaction() as db:
            interrupted = db.execute("SELECT id,source,stream_id FROM signals WHERE state='CLAIMED'").fetchall()
            db.execute("UPDATE signals SET state='INTERRUPTED' WHERE state='CLAIMED'")
            for row in interrupted:
                db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (time.time(), 'wake_finished', json_text({'signal_id': row['id'], 'source': row['source'], 'stream_id': row['stream_id'], 'state': 'INTERRUPTED'})))
