import json
import time
from uuid import uuid4

from ..contracts import ChatMessage, json_text, stable_id
from ..l1.adapters import message_from_body


class SocialService:
    def __init__(self, config, store, renderer, transport, memory_queue=None):
        self.config, self.store, self.renderer, self.transport = config, store, renderer, transport
        self.memory_queue = memory_queue

    async def emit(self, intent, decision_id, expires_at=None):
        send_id = 'send-' + stable_id(decision_id, intent.stream_id)
        prior = self.store.rows('SELECT state FROM sends WHERE id=?', (send_id,))
        if prior:
            return False  # SENDING/UNCERTAIN is never automatically replayed.
        boundaries = self.store.rows('SELECT rule FROM boundaries WHERE stream_id=?', (intent.stream_id,))
        if intent.proactive and any(x['rule'] == 'no_proactive' for x in boundaries):
            self.store.audit('social_silence', {'stream_id': intent.stream_id, 'reason': 'explicit_boundary'})
            return False
        if intent.proactive:
            last = self.store.rows("SELECT max(updated_at) AS at FROM sends WHERE stream_id=? AND state='SENT'", (intent.stream_id,))[0]['at']
            count = self.store.rows("SELECT count(*) AS n FROM sends WHERE stream_id=? AND state='SENT' AND created_at>?", (intent.stream_id,time.time()-86400))[0]['n']
            plan = self.config.section('planning')
            if (last and time.time() - last < plan['minimum_social_gap_seconds']) or count >= plan['max_proactive_per_day']:
                self.store.audit('social_silence', {'stream_id': intent.stream_id, 'reason': 'proactive_rate_limit'})
                return False
        self.store.audit('social_intent', {'stream_id': intent.stream_id, 'decision_id': decision_id,
            'speech_act': intent.speech_act, 'proactive': intent.proactive, 'verified_task_ids': list(intent.verified_task_ids)})
        text = await self.renderer.render(intent)
        if not text:
            self.store.audit('social_silence', {'stream_id': intent.stream_id, 'reason': 'renderer_silence'})
            return False
        now = time.time()
        if expires_at is not None and now >= expires_at:
            self.store.audit('social_silence', {'stream_id': intent.stream_id, 'reason': 'expired_after_renderer'})
            return False
        with self.store.transaction() as db:
            db.execute("INSERT INTO sends VALUES(?,?,?,'PENDING',?,?,NULL,?)", (send_id, intent.stream_id, text, now, now, json_text(intent.verified_task_ids)))
            # The durable send intent exists before any external action.
            db.execute("UPDATE sends SET state='SENDING' WHERE id=?", (send_id,))
        try:
            receipt = await self.transport.send(intent.stream_id, text, send_id)
        except Exception as exc:
            with self.store.transaction() as db:
                db.execute("UPDATE sends SET state='UNCERTAIN',updated_at=?,receipt=? WHERE id=?",
                           (time.time(), json_text({'error_type': type(exc).__name__}), send_id))
            self.store.audit('send_uncertain', {'stream_id': intent.stream_id, 'send_id': send_id})
            raise
        with self.store.transaction() as db:
            db.execute("UPDATE sends SET state='SENT',updated_at=?,receipt=? WHERE id=?", (time.time(), json_text(receipt), send_id))
            for task_id in intent.verified_task_ids:
                db.execute('UPDATE tasks SET shared_at=? WHERE id=?', (time.time(), task_id))
            message = ChatMessage(send_id, intent.stream_id.split(':')[0], intent.stream_id, 'self', text, True)
            mid = stable_id(message.platform, message.stream_id, message.message_id)
            db.execute('INSERT OR IGNORE INTO messages VALUES(?,?,?,?,?)', (mid, message.stream_id, message.timestamp, 1, json_text(message)))
            self.store.outbox(db, 'memory-send-' + send_id, 'chat_memory', {'message': json.loads(json_text(message))})
        self.store.audit('social_sent', {'stream_id': intent.stream_id, 'send_id': send_id,
                                         'delivery_level': 'backend_receipt'})
        return True
