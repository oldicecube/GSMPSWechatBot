from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import replace

from .contracts import json_text, stable_id
from .core.state_store import StateStore
from .core.task_service import TaskService
from .core.bus import EventBus
from .core.events import WakeSignal
from .core.incubator import Incubator
from .core.grazer import Grazer
from .core.arbiter import Arbiter
from .core.social_service import SocialService
from .l1.adapters import L1Adapters, message_from_body
from .llm import ModelGateway
from .memory.memory_gateway import AMemorixBackend, MemoryGateway
from .memory.dreamer import Dreamer
from .style.maibot_renderer import MaiBotRenderer
from .workers.router import WorkerRouter
from .workers.verifier import Verifier
from .workers.restricted_python import RestrictedPythonWorker
from .workers.self_pc import SelfPCWorker
from .workers.codex_async import CodexAsyncWorker
from .workers.workspace import prepare_workspace
from .runtime_support import discomfort_rule

logger = logging.getLogger(__name__)


class ClawRuntime:
    """One serialized arbiter, asynchronous workers, and a durable result outbox."""
    def __init__(self, config, *, models=None, backend=None, transport=None, workers=None, store=None):
        self.config = config
        self.store = store or StateStore(config.path(config.values['state_db']))
        self.models = models or ModelGateway(config, self.store.audit)
        self.memory = MemoryGateway(self.models, backend or AMemorixBackend(
            config.path(config.section('memory')['backend_dir']), config.section('memory')['embedding_dimension']),
            self.store, config.section('memory')['embedding_dimension'])
        self.tasks = TaskService(self.store, config.section('planning')['max_active_obsessions'])
        self.bus = EventBus(self.store)
        self.transport = transport or L1Adapters(config, self.store, self.on_message)
        self.workers = workers if workers is not None else {
            'restricted_python': RestrictedPythonWorker(config),
            'self_pc': SelfPCWorker(config, self.store), 'codex_async': CodexAsyncWorker(config, self.store)}
        self.router = WorkerRouter(self.tasks, self.workers, Verifier(config.workspace))
        self.renderer = MaiBotRenderer(self.models, self.store, config.path(config.values["self_file"]).read_text(encoding="utf-8"),
                                        config.section("style").get("max_optional_expressions", 2), identity=config.trusted_identity())
        self.social = SocialService(config, self.store, self.renderer, self.transport)
        self.incubator = Incubator(self.models, self.store)
        self.arbiter = Arbiter(config, self.store, self.models, self.tasks, self.router,
                               self.incubator, self.social, self.memory)
        self.grazer = Grazer(config, self.store)
        self.dreamer = Dreamer(config, self.store, self.models, self.memory, self.tasks, self.router)
        self.background = []
        self.stopping = asyncio.Event()
        self.started = False
        self._decision_lock = asyncio.Lock()
        self._memory_ready = asyncio.Event()

    async def initialize(self):
        prepare_workspace(self.config.workspace)
        recoverable = self.tasks.reconcile()
        self.bus.reconcile()
        await self.memory.start()  # Hard failure prevents any L1 connections.
        self._memory_ready.set()
        self.renderer.import_expressions(self.config.path(self.config.section("style")["expressions_source"]))
        import hashlib
        digest = hashlib.sha256(self.arbiter.personality.encode()).hexdigest()
        prior_digest = self.store.read_state().self_digest
        if prior_digest and prior_digest != digest:
            self.store.audit('personality_drift', {'self_file_changed':True, 'at_startup':True})
        elif not prior_digest:
            self.store.mutate(lambda state: setattr(state, 'self_digest', digest))
        self.started = True
        self.store.audit('runtime_start', {'architecture': 'claw-v2'})
        for task_id in recoverable:
            self.router.recover(task_id)

    async def on_message(self, message):
        mid = stable_id(message.platform, message.stream_id, message.message_id)
        # Own transport echoes must not duplicate the canonical outbound event.
        if message.is_self_message:
            echoed = self.store.rows("SELECT id FROM sends WHERE stream_id=? AND body=? AND state IN ('SENDING','SENT','UNCERTAIN') AND created_at>?",
                                     (message.stream_id, message.self_text, message.timestamp - 180))
            if echoed:
                self.store.audit('self_echo_filtered', {'stream_id': message.stream_id, 'canonical_send': echoed[-1]['id']})
                return False
            message = replace(message, sender='self')
        with self.store.transaction() as db:
            if db.execute('SELECT 1 FROM messages WHERE id=?', (mid,)).fetchone():
                return False
            db.execute('INSERT INTO messages VALUES(?,?,?,?,?)',
                       (mid, message.stream_id, message.timestamp, int(message.is_self_message), json_text(message)))
            self.store.outbox(db, 'memory-in-' + mid, 'chat_memory', {'message': json.loads(json_text(message))})
            rule = discomfort_rule(message.self_text) if not message.is_self_message else None
            if rule:
                db.execute('INSERT OR IGNORE INTO boundaries VALUES(?,?,?,?,?)',
                           (message.stream_id, message.sender, rule, mid, time.time()))
            if not message.is_self_message:
                # Coalesce a burst while preserving all canonical messages in history.
                superseded = db.execute("SELECT id,source FROM signals WHERE stream_id=? AND source IN ('group_chat','idle_proactive_chat') AND state='PENDING'",
                                        (message.stream_id,)).fetchall()
                db.execute("UPDATE signals SET state='SUPERSEDED' WHERE stream_id=? AND source IN ('group_chat','idle_proactive_chat') AND state='PENDING'",
                           (message.stream_id,))
                now = time.time()
                for prior in superseded:
                    db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)",
                               (now, 'wake_finished', json_text({'signal_id': prior['id'], 'source': prior['source'], 'stream_id': message.stream_id, 'state': 'SUPERSEDED'})))
                signal = WakeSignal('chat-' + mid, 'group_chat', message.stream_id,
                                    {'message': json.loads(json_text(message))}, now,
                                    now + self.config.section('planning')['wake_ttl_seconds'])
                inserted = db.execute('INSERT OR IGNORE INTO signals(id,source,stream_id,payload,created_at,expires_at) VALUES(?,?,?,?,?,?)',
                           (signal.signal_id, signal.source, signal.stream_id, json_text(signal.payload), now, signal.expires_at)).rowcount
                if inserted:
                    db.execute("INSERT INTO audit(at,kind,body) VALUES(?,?,?)",
                               (now, 'wake_published', json_text({'signal_id': signal.signal_id, 'source': signal.source, 'stream_id': signal.stream_id})))
        return True

    async def drain_outbox(self):
        rows = self.store.rows("SELECT * FROM outbox WHERE consumed_at IS NULL AND next_attempt_at<=? ORDER BY CASE kind WHEN 'task_outcome' THEN 0 WHEN 'task_absorbed' THEN 1 ELSE 2 END,created_at LIMIT 50", (time.time(),))
        for event in rows:
            payload = json.loads(event['payload'])
            try:
                kind = event['kind']
                if kind == 'task_outcome':
                    self.tasks.absorb(payload['task_id'], event['id'])
                elif kind == 'task_absorbed':
                    task = self.tasks.get(payload['task_id'])
                    stream = json.loads(task['intent']).get('stream_id', '')
                    now = time.time()
                    self.bus.publish(WakeSignal('signal-' + event['id'], 'task_outcome', stream,
                        {'task_id': task['id'], 'terminal_status': task['terminal_status']}, now,
                        now + self.config.section('planning')['wake_ttl_seconds']))
                elif kind == 'chat_memory':
                    await self.memory.write_chat(message_from_body(payload['message']))
                elif kind == 'task_memory':
                    row = self.tasks.get(payload['task_id'])
                    intent = json.loads(row['intent'])
                    await self.memory.write({'source_type': 'verified_experience', 'evidence_ids': [row['id']],
                        'stream_id': intent.get('stream_id', ''), 'text': json_text({'objective': intent['objective'],
                        'terminal_status': row['terminal_status'], 'result': json.loads(row['result'] or '{}'),
                        'verification': json.loads(row['verification'] or '{}')})}, event['id'])
                else:
                    raise ValueError('unknown outbox event kind')
                with self.store.transaction() as db:
                    db.execute('UPDATE outbox SET consumed_at=?,last_error=NULL WHERE id=?', (time.time(), event['id']))
            except Exception as exc:
                with self.store.transaction() as db:
                    db.execute('UPDATE outbox SET attempts=attempts+1,last_error=?,next_attempt_at=? WHERE id=?',
                               (type(exc).__name__, time.time()+min(3600, 15*2**min(event['attempts'],8)), event['id']))
                self.store.audit('outbox_failure', {'event_id': event['id'], 'error_type': type(exc).__name__})
                logger.error('Outbox event blocked %s %s', event['kind'], type(exc).__name__)

    async def decision_once(self):
        async with self._decision_lock:
            signal = self.bus.claim()
            if not signal:
                return False
            try:
                await self.arbiter.handle(signal)
                self.bus.finish(signal.signal_id)
            except Exception as exc:
                self.bus.finish(signal.signal_id, 'FAILED')
                self.store.audit('decision_error', {'signal_id': signal.signal_id, 'error_type': type(exc).__name__})
                logger.exception('Decision failed')
            return True

    async def _decisions(self):
        while not self.stopping.is_set():
            if not await self.decision_once():
                await asyncio.sleep(0.5)

    async def _outbox(self):
        while not self.stopping.is_set():
            await self.drain_outbox()
            await asyncio.sleep(5)

    async def _schedule(self):
        plan = self.config.section('planning')
        last_graze = last_snapshot = 0
        last_idle = {}
        while not self.stopping.is_set():
            try:
                now = time.time()
                self.tasks.expire()
                self.arbiter.resume_attention()
                if now - last_snapshot >= self.config.section('computer')['snapshot_seconds']:
                    pc = self.workers.get('self_pc')
                    if pc and hasattr(pc, 'snapshot'):
                        await pc.snapshot()
                    last_snapshot = now
                for row in self.store.rows('SELECT stream_id,max(timestamp) AS at FROM messages GROUP BY stream_id'):
                    stream = row['stream_id']
                    if now-row['at'] >= plan['idle_seconds'] and now-last_idle.get(stream, 0) >= plan['idle_seconds']:
                        self.bus.publish(WakeSignal('idle-' + stable_id(stream, str(int(now//plan['idle_seconds']))),
                            'idle_proactive_chat', stream, {}, now, now+plan['wake_ttl_seconds']))
                        last_idle[stream] = now
                if now-last_graze >= plan['graze_interval_seconds']:
                    interests = [x['domain'] for x in self.store.rows('SELECT domain FROM tasks ORDER BY updated_at DESC LIMIT 8')]
                    material = await self.grazer.collect(interests)
                    self.bus.publish(WakeSignal('graze-' + str(int(now)), 'grazer', '', {'material': material},
                                                now, now+plan['wake_ttl_seconds']))
                    last_graze = now
                # Dreaming is serialized with social decisions and never owns a second planner.
                async with self._decision_lock:
                    await self.dreamer.run()
            except Exception as exc:
                self.store.audit('scheduler_error', {'error_type': type(exc).__name__})
                logger.exception('Scheduler error')
            await asyncio.sleep(10)

    async def run(self):
        try:
            await self.initialize()
            await self.transport.start()
            self.background = [asyncio.create_task(x()) for x in (self._decisions, self._outbox, self._schedule)]
            await self.stopping.wait()
        finally:
            await self.close()

    async def close(self):
        self.stopping.set()
        for job in self.background:
            job.cancel()
        await asyncio.gather(*self.background, return_exceptions=True)
        await self.router.close()
        if hasattr(self.transport, 'close'):
            await self.transport.close()
        self.memory.close()
        if hasattr(self.models, 'close'):
            await self.models.close()
        self.store.close()
