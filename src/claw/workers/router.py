from __future__ import annotations

import asyncio
import json
import time

from ..contracts import SessionIntent, TaskStatus, json_text


class WorkerRouter:
    def __init__(self, tasks, workers, verifier):
        self.tasks, self.workers, self.verifier = tasks, workers, verifier
        self.running = {}

    def dispatch(self, task_id):
        if task_id in self.running:
            return self.running[task_id]
        record = self.tasks.get(task_id)
        if record['status'] != TaskStatus.CREATED:
            return None
        self.tasks.transition(task_id, TaskStatus.DISPATCHED)
        job = asyncio.create_task(self._run(task_id), name='claw.worker.' + task_id)
        self.running[task_id] = job
        job.add_done_callback(lambda _: self.running.pop(task_id, None))
        return job  # Caller never waits for this task on the brain's decision path.

    def recover(self, task_id):
        if task_id in self.running:
            return self.running[task_id]
        job = asyncio.create_task(self._run(task_id, recovering=True), name='claw.recover.' + task_id)
        self.running[task_id] = job
        job.add_done_callback(lambda _: self.running.pop(task_id, None))
        return job

    async def _run(self, task_id, recovering=False):
        row = self.tasks.get(task_id)
        intent = SessionIntent.from_dict(json.loads(row['intent']))
        try:
            if not recovering:
                self.tasks.transition(task_id, TaskStatus.RUNNING)
                with self.tasks.store.transaction() as db:
                    db.execute('INSERT OR REPLACE INTO jobs VALUES(?,?,?,?)',
                               (task_id, intent.executor, json_text({'started_at': time.time()}), time.time()))
            async with asyncio.timeout(max(0.1, row['deadline'] - time.time())):
                if recovering and row['status'] == TaskStatus.VERIFYING:
                    result = json.loads(row['result'] or '{}')
                else:
                    result = await self.workers[intent.executor].execute(task_id, intent)
                    self.tasks.transition(task_id, TaskStatus.VERIFYING, result=result)
                verification = await self.verifier.verify(intent, result, row['created_at'])
                status = TaskStatus.COMPLETED if verification['passed'] else TaskStatus.FAILED
                self.tasks.transition(task_id, status, result=result, verification=verification)
        except TimeoutError:
            self._terminal(task_id, TaskStatus.TIMED_OUT, 'execution_timeout')
        except asyncio.CancelledError:
            self._terminal(task_id, TaskStatus.CANCELLED, 'execution_cancelled')
            raise
        except Exception as exc:
            self._terminal(task_id, TaskStatus.FAILED, type(exc).__name__ + ' ' + str(exc)[:300])
        finally:
            with self.tasks.store.transaction() as db:
                db.execute('DELETE FROM jobs WHERE task_id=?', (task_id,))

    def _terminal(self, task_id, status, error):
        if self.tasks.get(task_id)['status'] in {'CREATED','DISPATCHED','RUNNING','VERIFYING'}:
            self.tasks.transition(task_id, status, result={'error': error})

    async def cancel(self, task_id):
        job = self.running.get(task_id)
        if job:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)
        else:
            self._terminal(task_id, TaskStatus.CANCELLED, 'cancelled_before_execution')

    async def close(self):
        for task in list(self.running.values()):
            task.cancel()
        await asyncio.gather(*list(self.running.values()), return_exceptions=True)
        for worker in self.workers.values():
            if hasattr(worker, 'close'):
                await worker.close()
