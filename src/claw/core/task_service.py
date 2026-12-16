from __future__ import annotations

import json
import re
import time
from uuid import uuid4

from ..contracts import SessionIntent, TaskStatus, TERMINAL, TRANSITIONS, json_text, stable_id


class TaskService:
    def __init__(self, store, max_active=3):
        self.store = store
        self.max_active = max_active

    def create(self, intent: SessionIntent) -> str:
        intent.validate()
        goal = stable_id(re.sub(r"[\W_]+", "", intent.objective).casefold())
        now = time.time()
        with self.store.transaction() as db:
            prior = db.execute("SELECT id FROM tasks WHERE goal_key=? AND (status IN ('CREATED','DISPATCHED','RUNNING','VERIFYING') OR created_at>?) ORDER BY created_at DESC LIMIT 1",
                               (goal, now - 86400)).fetchone()
            if prior:
                return prior['id']
            active = db.execute("SELECT count(*) FROM tasks WHERE status IN ('CREATED','DISPATCHED','RUNNING','VERIFYING')").fetchone()[0]
            if active >= self.max_active:
                raise ValueError("global active obsession capacity reached")
            task_id = "task-" + uuid4().hex
            intent = SessionIntent.from_dict(json.loads(json_text(intent).replace("{task_id}", task_id)))
            db.execute("INSERT INTO tasks(id,goal_key,intent,status,created_at,updated_at,deadline,enthusiasm,domain) VALUES(?,?,?,?,?,?,?,?,?)",
                       (task_id, goal, json_text(intent), TaskStatus.CREATED, now, now,
                        now + intent.timeout_seconds, intent.enthusiasm, intent.domain))
            state = json.loads(db.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
            state['active_obsessions_count'] = active + 1
            db.execute("UPDATE state SET body=?,revision=revision+1 WHERE id=1", (json_text(state),))
            db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (now, 'task_created', json_text({'task_id': task_id, 'domain': intent.domain, 'stream_id': intent.stream_id})))
            return task_id

    def get(self, task_id):
        rows = self.store.rows("SELECT * FROM tasks WHERE id=?", (task_id,))
        if not rows:
            raise KeyError("task ID required, direction/report identifiers are not accepted")
        return rows[0]

    def transition(self, task_id, status, *, result=None, verification=None):
        status = TaskStatus(status)
        now = time.time()
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise KeyError("unknown task ID, expected task- identifier")
            current = TaskStatus(row['status'])
            if current == status:
                return False
            if status not in TRANSITIONS[current]:
                raise ValueError(f"illegal task transition {current} -> {status}")
            if status == TaskStatus.COMPLETED and not (verification or {}).get('passed'):
                raise ValueError("completion requires independent verification")
            db.execute("UPDATE tasks SET status=?,terminal_status=COALESCE(?,terminal_status),result=COALESCE(?,result),verification=COALESCE(?,verification),updated_at=? WHERE id=?",
                       (status, status if status in TERMINAL else None,
                        json_text(result) if result is not None else None,
                        json_text(verification) if verification is not None else None, now, task_id))
            db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (now, 'task_transition', json_text({'task_id': task_id, 'from': current, 'to': status})))
            if status in TERMINAL:
                self.store.outbox(db, "outcome-" + task_id, "task_outcome",
                                  {"task_id": task_id, "terminal_status": status})
                active = db.execute("SELECT count(*) FROM tasks WHERE status IN ('CREATED','DISPATCHED','RUNNING','VERIFYING')").fetchone()[0]
                state = json.loads(db.execute("SELECT body FROM state WHERE id=1").fetchone()[0])
                state['active_obsessions_count'] = active
                db.execute("UPDATE state SET body=?,revision=revision+1 WHERE id=1", (json_text(state),))
            return True

    def absorb(self, task_id, event_id=None):
        event_id = event_id or "outcome-" + task_id
        now = time.time()
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise KeyError("unknown task ID, a direction ID cannot consume a task")
            if row['status'] == TaskStatus.ABSORBED:
                return False
            if TaskStatus(row['status']) not in TERMINAL:
                raise ValueError("only terminal task results can be absorbed")
            db.execute("INSERT INTO absorptions VALUES(?,?,?)", (task_id, event_id, now))
            db.execute("UPDATE tasks SET status='ABSORBED',absorbed_at=?,updated_at=? WHERE id=?", (now, now, task_id))
            db.execute("UPDATE outbox SET consumed_at=? WHERE id=?", (now, event_id))
            db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)", (now, 'task_absorbed', json_text({'task_id': task_id, 'event_id': event_id})))
            # Result processing and any later sharing remain independent durable events.
            self.store.outbox(db, "memory-task-" + task_id, "task_memory", {"task_id": task_id})
            self.store.outbox(db, "wake-task-" + task_id, "task_absorbed", {"task_id": task_id})
            return True

    def reconcile(self):
        recoverable = []
        rows = self.store.rows("SELECT * FROM tasks WHERE status NOT IN ('ABSORBED')")
        for row in rows:
            status = TaskStatus(row['status'])
            job = self.store.rows('SELECT * FROM jobs WHERE task_id=?', (row['id'],))
            saved = json.loads(job[0]['body']) if job else {}
            resumable = (status == TaskStatus.VERIFYING or (status == TaskStatus.RUNNING and job and job[0]['executor']=='codex_async' and saved.get('session_id')))
            if resumable and row['deadline'] > time.time():
                recoverable.append(row['id'])
                continue
            if status in TERMINAL:
                with self.store.transaction() as db:
                    self.store.outbox(db, "outcome-" + row['id'], "task_outcome", {"task_id": row['id']})
            else:
                target = TaskStatus.TIMED_OUT if row['deadline'] <= time.time() else TaskStatus.FAILED
                self.transition(row['id'], target, result={"error": "runtime_restart_execution_ownership_lost"})
        with self.store.transaction() as db:
            db.execute("UPDATE sends SET state='UNCERTAIN' WHERE state IN ('SENDING','PENDING')")
        return recoverable

    def expire(self):
        for row in self.store.rows("SELECT id FROM tasks WHERE deadline<=? AND status IN ('CREATED','DISPATCHED','RUNNING','VERIFYING')", (time.time(),)):
            self.transition(row['id'], TaskStatus.TIMED_OUT, result={"error": "deadline_exceeded"})
