"""No provider calls, database mutations or desktop input in these regressions."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from src.llm_models.exceptions import ModelCooldownError
from src.llm_models.model_client.embedding_rate_limit import EmbeddingRateLimit
from src.A_memorix.core.runtime.services.delete_admin_service import MemoryDeleteAdminService


class RuntimeRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_embedding_429_cooldown_skips_network_and_then_recovers(self):
        limiter = EmbeddingRateLimit()
        with patch('src.llm_models.model_client.embedding_rate_limit.time.monotonic', return_value=100):
            generation, _ = await limiter.wait()
            limiter.reduce(generation)
            limiter.reduce(generation)  # Concurrent failure must not double the cooldown.
            self.assertEqual(limiter.cooldown_until, 160)
            with self.assertRaises(ModelCooldownError) as caught:
                await limiter.wait()
            self.assertEqual(caught.exception.retry_after, 60)
        with patch('src.llm_models.model_client.embedding_rate_limit.time.monotonic', return_value=161):
            generation, _ = await limiter.wait()
            limiter.reduce(generation)
            self.assertEqual(limiter.cooldown_until, 281)
        with patch('src.llm_models.model_client.embedding_rate_limit.time.monotonic', return_value=282):
            generation, _ = await limiter.wait()
            limiter.succeeded(generation)
            self.assertEqual(limiter.failures, 0)

    async def test_missing_vector_pool_retains_cleanup_job_until_recovery(self):
        metadata = MagicMock()
        job = {'job_id': 39, 'action': 'vector_delete', 'operation_id': 'op', 'attempt_count': 1}
        metadata.claim_storage_cleanup_jobs.return_value = [job]
        metadata.authorize_storage_cleanup_job.return_value = {
            'operation_matches': True, 'resource_type': 'relation', 'resource_ids': ['r1']}
        metadata.reconcile_settled_delete_operations.return_value = []
        kernel = SimpleNamespace(metadata_store=metadata, vector_store=None,
                                 _storage_cleanup_lock=asyncio.Lock(),
                                 _dual_vector_pools_enabled=lambda: False)
        service = MemoryDeleteAdminService(kernel)
        report = await service.process_pending_storage_cleanup_jobs()
        self.assertEqual((report['deferred'], report['failed'], report['completed']), (1, 0, 0))
        self.assertEqual(metadata.fail_storage_cleanup_job.call_args.kwargs['retry_delay_seconds'], 300)
        metadata.complete_storage_cleanup_job.assert_not_called()
        # When the dependency comes back, process the original outbox job.
        store = MagicMock()
        kernel.vector_store = store
        kernel._save_vector_store = MagicMock()
        kernel._delete_vectors_by_type = MagicMock(return_value=1)
        report = await service.process_pending_storage_cleanup_jobs()
        self.assertEqual((report['deferred'], report['failed'], report['completed']), (0, 0, 1))
        kernel._delete_vectors_by_type.assert_called_once_with(
            paragraph_hashes=[], entity_hashes=[], relation_hashes=['r1'])


if __name__ == '__main__':
    unittest.main()
