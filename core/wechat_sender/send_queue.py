"""Serialize WeChat UI sends and the post-send idle chat restoration.

The idle callback runs on the same worker as send operations. While it is
switching chats, submissions wait at the condition boundary instead of racing
the UI. A grace period coalesces sends arriving just after the prior send.
"""
from __future__ import annotations

import heapq
import itertools
import logging
import threading
import time
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class SendQueueClosed(RuntimeError):
    pass


class _Item:
    def __init__(self, priority: int, sequence: int, operation: Callable[[], Any], source: str,
                 target=None, request_id=None, fingerprint=None):
        self.priority = priority
        self.sequence = sequence
        self.operation = operation
        self.source = source
        self.target = target
        self.request_id = request_id
        self.fingerprint = fingerprint
        self.created = time.monotonic()
        self.finished = None
        self.state = 'pending'
        self.done = threading.Event()
        self.result: Any = None
        self.error: Optional[BaseException] = None


class PrioritySendQueue:
    PRINT_PRIORITY = 0
    NORMAL_PRIORITY = 100
    BULK_SOURCE = "print-bulk-image"
    # A reserved class below every finite priority, not just a large number.
    BULK_PRIORITY = float("inf")
    POLICY_VERSION = "target-coalesce-v2"

    def __init__(self, name: str = "wechat-send-queue", idle_grace_seconds: float = 2.0):
        self._heap = []
        self._sequence = itertools.count()
        self._condition = threading.Condition(threading.RLock())
        self._closed = False
        self._stopping = False
        self._active = 0
        self._requests = {}
        self._target = None
        self._target_count = 0
        self._target_started = 0.0
        self._active_request = None
        self._waiting_submissions = 0
        self._submitters_lock = threading.Lock()
        self._idle_callback: Optional[Callable[[], Any]] = None
        self._idle_notified = False
        self._ever_had_task = False
        self._idle_deadline: Optional[float] = None
        self._idle_grace_seconds = max(0.0, float(idle_grace_seconds))
        self._worker = threading.Thread(target=self._run, name=name, daemon=True)

    def set_idle_callback(self, callback: Optional[Callable[[], Any]]) -> None:
        with self._condition:
            self._idle_callback = callback if callable(callback) else None
            self._condition.notify_all()
        logger.info("send queue idle callback %s", "installed" if callable(callback) else "cleared")
        # Installing a callback on an empty queue is NOT an idle transition.

    def notify_when_idle(self) -> None:
        """Request a check after the grace period, never execute UI off-worker."""
        with self._condition:
            if self._ever_had_task and not self._closed and not self._stopping:
                self._idle_deadline = time.monotonic() + self._idle_grace_seconds
                self._condition.notify_all()

    def start(self) -> None:
        with self._condition:
            if not self._worker.is_alive() and not self._closed:
                self._worker.start()

    def enqueue(self, operation: Callable[[], Any], *, priority: int = NORMAL_PRIORITY,
                source: str = "bot", target=None, request_id=None, fingerprint=None):
        """Register immediately; no UI or caller lock is held while waiting."""
        if not callable(operation):
            raise TypeError("operation must be callable")
        source = str(source or "bot").strip().lower()
        if source == self.BULK_SOURCE:
            priority = self.BULK_PRIORITY
        else:
            try:
                priority = int(priority)
            except (TypeError, ValueError, OverflowError):
                priority = self.NORMAL_PRIORITY
        item = _Item(priority, next(self._sequence), operation, source,
                     target=target, request_id=request_id, fingerprint=fingerprint)
        # Register callers before the condition so idle selection observes
        # arrivals. The actual callback runs outside the condition lock.
        with self._submitters_lock:
            self._waiting_submissions += 1
        try:
            with self._condition:
                if self._closed:
                    raise SendQueueClosed("send queue is closed")
                now = time.monotonic()
                self._requests = {k: v for k, v in self._requests.items()
                                  if v.finished is None or now - v.finished < 600}
                finished = sorted((v for v in self._requests.values() if v.finished is not None),
                                  key=lambda v: v.finished)
                for old in finished[:-2048]:
                    self._requests.pop(old.request_id, None)
                if request_id and request_id in self._requests:
                    prior = self._requests[request_id]
                    if prior.fingerprint != fingerprint:
                        raise ValueError("request_id was reused with different content")
                    return prior
                if len(self._heap) >= 1000:
                    raise RuntimeError("send queue capacity reached")
                self._idle_deadline = None
                self._idle_notified = False
                self._ever_had_task = True
                self.start()
                heapq.heappush(self._heap, (item.priority, item.sequence, item))
                if request_id:
                    self._requests[request_id] = item
                self._condition.notify_all()
        finally:
            with self._submitters_lock:
                self._waiting_submissions -= 1
            with self._condition:
                self._condition.notify_all()
        return item

    @staticmethod
    def wait(item, timeout=None):
        if not item.done.wait(timeout):
            raise TimeoutError("send still pending; retry using the same request_id")
        if item.error is not None:
            raise item.error
        return item.result

    def submit(self, operation, *, priority=NORMAL_PRIORITY, source="bot", target=None,
               request_id=None, fingerprint=None):
        return self.wait(self.enqueue(operation, priority=priority, source=source,
                                      target=target, request_id=request_id, fingerprint=fingerprint))

    def cancel(self, request_id):
        with self._condition:
            item = self._requests.get(request_id)
            if item is None or item.state != 'pending':
                return False
            self._heap = [entry for entry in self._heap if entry[2] is not item]
            heapq.heapify(self._heap)
            item.state = 'cancelled'
            item.error = SendQueueClosed('request cancelled before execution')
            item.finished = time.monotonic()
            item.done.set()
            self._condition.notify_all()
            return True

    def _take_next(self):
        """Re-evaluate the live queue only at an operation's safe boundary."""
        best_priority = min(entry[0] for entry in self._heap)
        candidates = [entry for entry in self._heap if entry[0] == best_priority]
        oldest = min(candidates, key=lambda entry: entry[1])
        others = [entry for entry in candidates if entry[2].target != self._target]
        now = time.monotonic()
        must_yield = others and (self._target_count >= 5 or
                                 now - self._target_started >= 10 or
                                 now - min(others, key=lambda e: e[1])[2].created >= 15)
        matching = [entry for entry in candidates
                    if self._target is not None and entry[2].target == self._target]
        selected = min(others, key=lambda e: e[1]) if must_yield else (
            min(matching, key=lambda e: e[1]) if matching else oldest)
        self._heap.remove(selected)
        heapq.heapify(self._heap)
        item = selected[2]
        if item.target != self._target:
            self._target, self._target_count, self._target_started = item.target, 0, now
        self._target_count += 1
        item.state = 'active'
        self._active_request = item.request_id
        return item

    def _run(self) -> None:
        while True:
            item = None
            idle_operation = None
            with self._condition:
                while item is None and idle_operation is None:
                    if self._stopping and not self._heap:
                        return
                    if self._heap:
                        item = self._take_next()
                        self._idle_deadline = None
                        self._active += 1
                        break
                    if (
                        not self._stopping
                        and self._ever_had_task
                        and self._idle_callback is not None
                        and not self._idle_notified
                        and self._idle_deadline is not None
                        and self._waiting_submissions == 0
                    ):
                        remaining = self._idle_deadline - time.monotonic()
                        if remaining <= 0:
                            self._idle_notified = True
                            self._idle_deadline = None
                            logger.info("send queue became idle; invoking idle callback active=%s pending=%s waiting=%s", self._active, len(self._heap), self._waiting_submissions)
                            idle_operation = self._idle_callback
                            self._active += 1
                            break
                        self._condition.wait(remaining)
                    else:
                        self._condition.wait()
            if idle_operation is not None:
                try:
                    idle_operation()
                except Exception:
                    logger.exception('send queue idle callback raised')
                finally:
                    with self._condition:
                        self._active -= 1
                        self._target = None
                        self._condition.notify_all()
                continue
            try:
                try:
                    item.result = item.operation()
                except BaseException as exc:
                    item.error = exc
            finally:
                with self._condition:
                    self._active -= 1
                    self._active_request = None
                    item.state = 'failed' if item.error is not None else 'finished'
                    item.finished = time.monotonic()
                    item.done.set()
                    if not self._heap and not self._stopping:
                        self._idle_deadline = time.monotonic() + self._idle_grace_seconds
                    self._condition.notify_all()

    def stop(self, drain: bool = True) -> None:
        with self._condition:
            if self._closed:
                return
            self._closed = True
            self._idle_deadline = None
            if drain:
                while self._heap or self._active:
                    self._condition.wait()
            else:
                while self._heap:
                    _, _, item = heapq.heappop(self._heap)
                    item.error = SendQueueClosed("send queue stopped before dispatch")
                    item.state = 'cancelled'
                    item.finished = time.monotonic()
                    item.done.set()
            self._stopping = True
            self._condition.notify_all()
        if self._worker is not threading.current_thread() and self._worker.ident is not None:
            self._worker.join(timeout=10.0)

    def snapshot(self) -> dict:
        """Read-only policy/queue health; no message bodies or UI operations."""
        with self._condition:
            bulk = sum(item.source == self.BULK_SOURCE for _, _, item in self._heap)
            return {
                "policy_version": self.POLICY_VERSION,
                "bulk_source": self.BULK_SOURCE,
                "bulk_is_lowest": True,
                "pending": len(self._heap),
                "pending_bulk": bulk,
                "pending_non_bulk": len(self._heap) - bulk,
                "active": self._active,
                "closed": self._closed,
                "ui_operation_preemptible": False,
                "active_request_id": self._active_request,
                "target_coalescing": True,
                "max_consecutive_target_requests": 5,
                "requests": [{"request_id": e[2].request_id, "state": e[2].state,
                              "priority": str(e[0]), "sequence": e[1]}
                             for e in sorted(self._heap, key=lambda e: e[1])],
            }

    @property
    def pending(self) -> int:
        with self._condition:
            return len(self._heap)
