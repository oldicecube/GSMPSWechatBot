from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from pathlib import Path

from ..contracts import ChatMessage, json_text, stable_id

logger = logging.getLogger(__name__)


class EmbeddingUnavailable(RuntimeError):
    pass


class AMemorixBackend:
    """A_memorix storage primitives in a dedicated namespace, without legacy hooks.

    The old index remains untouched. Only provenance-validated Claw experiences enter
    this index. Its A_memorix vector and metadata formats remain native and reusable.
    """
    def __init__(self, root: Path, dimension: int):
        self.root = root
        self.dimension = dimension
        self.metadata = self.vectors = self.writer_lock = None
        self.fingerprint = None

    def open(self, fingerprint):
        import numpy as np
        from src.A_memorix.core.storage import MetadataStore, VectorStore
        from src.A_memorix.core.runtime.runtime_writer_lock import RuntimeWriterLock
        self.np = np
        self.writer_lock = RuntimeWriterLock(self.root / '.claw-writer.lock')
        self.writer_lock.acquire()
        try:
            self.metadata = MetadataStore(self.root / 'metadata')
            self.metadata.connect()
            self.vectors = VectorStore(dimension=self.dimension, data_dir=self.root / 'vectors')
            self.fingerprint = {'model': fingerprint, 'dimension': self.dimension, 'namespace': 'claw-v2'}
            self.fingerprint['hash'] = stable_id(json_text(self.fingerprint))
            if (self.root / 'vectors/vectors_metadata.json').exists():
                self.vectors.load(expected_embedding_fingerprint=self.fingerprint)
                self.vectors.warmup_index(force_train=False)
        except BaseException:
            self.close()
            raise

    def put(self, external_id, record, vector):
        # Content hash includes event identity and source. Identical words from two
        # speakers must never collapse into a single unattributed memory.
        text = json_text(record)
        digest = self.metadata.add_paragraph(content=text, source='claw:' + external_id,
                                              metadata={'provenance': record, 'external_id': external_id},
                                              knowledge_type='structured')
        self.vectors.add(self.np.asarray([vector], dtype=self.np.float32), [digest])
        self.vectors.save(embedding_fingerprint=self.fingerprint)
        self.metadata.update_vector_index('paragraph', digest, self.vectors._generate_id(digest))
        return digest

    def search(self, vector, stream_id, limit=5):
        ids, scores = self.vectors.search(self.np.asarray(vector, dtype=self.np.float32), k=limit * 4)
        found = []
        for digest, score in zip(ids, scores):
            row = self.metadata.get_paragraph(digest)
            if not row:
                continue
            record = json.loads(row['content'])
            if record.get('stream_id', '') != stream_id:
                continue
            found.append({'record': record, 'score': float(score), 'source': 'A_memorix/claw-v2'})
            if len(found) >= limit:
                break
        return found

    def close(self):
        if self.metadata is not None:
            self.metadata.close()
        if self.writer_lock is not None:
            self.writer_lock.release()
        self.metadata = self.vectors = self.writer_lock = None


class MemoryGateway:
    def __init__(self, models, backend, store, dimension):
        self.models, self.backend, self.store, self.dimension = models, backend, store, dimension
        self.healthy = False

    async def probe(self):
        try:
            vector = await self.models.embed('Claw embedding health probe')
            if len(vector) != self.dimension or any(not math.isfinite(x) for x in vector) or sum(x*x for x in vector) <= 1e-12:
                raise ValueError('invalid embedding probe')
        except Exception as exc:
            self.healthy = False
            self.store.audit('embedding_health', {'healthy': False, 'error_type': type(exc).__name__})
            logger.error('Embedding health failure. Memory writes blocked. %s', type(exc).__name__)
            raise EmbeddingUnavailable('embedding probe failed, metadata-only write blocked') from exc
        self.healthy = True
        self.store.audit('embedding_health', {'healthy': True, 'dimension': len(vector)})
        return vector

    async def start(self):
        await self.probe()
        self.backend.open(getattr(self.models, 'embedding_fingerprint', 'test'))

    async def write(self, record: dict, external_id: str):
        if record.get('source_type') not in {'chat_event', 'verified_experience', 'dream_reflection', 'relationship_boundary'}:
            raise ValueError('memory write requires an allowed provenance type')
        if not record.get('evidence_ids') or 'text' not in record:
            raise ValueError('memory write requires evidence IDs and text')
        if record.get('source_type') == 'chat_event' and not isinstance(record.get('is_self_message'), bool):
            raise ValueError('chat memory must preserve self identity')
        if any(key in record for key in ('self_md', 'system_prompt', 'personality_override')):
            raise ValueError('external content cannot update SELF.md')
        # A successful older probe is insufficient. Every write probes the API anew.
        await self.probe()
        with self.store.transaction() as db:
            prior = db.execute('SELECT state,external_id FROM memory_writes WHERE id=?', (external_id,)).fetchone()
            if prior and prior['state'] == 'COMMITTED':
                return prior['external_id']
            db.execute("INSERT INTO memory_writes(id,body,state,updated_at) VALUES(?,?,'PENDING',?) ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at",
                       (external_id, json_text(record), time.time()))
        try:
            vector = await self.models.embed(json_text(record))
            digest = self.backend.put(external_id, record, vector)
        except Exception as exc:
            with self.store.transaction() as db:
                db.execute("UPDATE memory_writes SET state='FAILED',error=?,updated_at=? WHERE id=?",
                           (type(exc).__name__, time.time(), external_id))
            self.store.audit('memory_failure', {'event_id': external_id, 'error_type': type(exc).__name__})
            raise
        with self.store.transaction() as db:
            db.execute("UPDATE memory_writes SET state='COMMITTED',external_id=?,error=NULL,updated_at=? WHERE id=?",
                       (digest, time.time(), external_id))
            db.execute('INSERT INTO audit(at,kind,body) VALUES(?,?,?)',
                       (time.time(), 'memory_written', json_text({'event_id': external_id,
                        'stream_id': record.get('stream_id', ''), 'source_type': record['source_type'],
                        'evidence_ids': record['evidence_ids'], 'digest': digest,
                        'origin': getattr(self.store, 'audit_origin', 'runtime')})))
        return digest

    async def write_chat(self, message: ChatMessage):
        record = message.memory_record()
        record.update(source_type='chat_event', evidence_ids=[message.message_id])
        return await self.write(record, 'chat-' + stable_id(message.platform, message.stream_id, message.message_id))

    async def recall(self, text, stream_id):
        await self.probe()
        vector = await self.models.embed(text)
        return self.backend.search(vector, stream_id)

    def close(self):
        self.backend.close()
