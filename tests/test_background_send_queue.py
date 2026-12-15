"""Concurrent queue behavior; no desktop or external message traffic."""
import threading
import unittest

from core.wechat_sender.send_queue import PrioritySendQueue, SendQueueClosed


class BackgroundQueueTests(unittest.TestCase):
    def setUp(self):
        self.queue = PrioritySendQueue(idle_grace_seconds=0)
        self.release = threading.Event()
        self.started = threading.Event()
        self.order = []
        def gate():
            self.started.set()
            self.release.wait(3)
        self.gate = self.queue.enqueue(gate, priority=-1, target='gate')
        self.assertTrue(self.started.wait(1))

    def tearDown(self):
        self.release.set()
        self.queue.stop()

    def add(self, name, target, priority=100, **kwargs):
        return self.queue.enqueue(lambda: self.order.append(name) or name,
                                  target=target, priority=priority, **kwargs)

    def finish(self, items):
        self.release.set()
        for item in items:
            self.queue.wait(item, 3)

    def test_noncontiguous_targets_are_coalesced(self):
        items = [self.add('A1','A'), self.add('B1','B'), self.add('A2','A'),
                 self.add('C1','C'), self.add('A3','A')]
        self.finish(items)
        self.assertEqual(self.order, ['A1','A2','A3','B1','C1'])

    def test_priority_and_bulk_policy(self):
        items = [self.add('bulk','A', source=self.queue.BULK_SOURCE),
                 self.add('normal','A'), self.add('print','B',0)]
        self.finish(items)
        self.assertEqual(self.order, ['print','normal','bulk'])

    def test_target_batch_is_bounded(self):
        items = [self.add('A0','A'), self.add('B','B')]
        items += [self.add('A'+str(i),'A') for i in range(1,9)]
        self.finish(items)
        self.assertLessEqual(self.order.index('B'), 5)

    def test_new_priority_arrival_does_not_interrupt_active_request(self):
        active, release = threading.Event(), threading.Event()
        def transaction():
            self.order.append('begin')
            active.set()
            release.wait(2)
            self.order.append('end')
        first = self.queue.enqueue(transaction, target='A')
        second = self.add('A2','A')
        self.release.set()
        self.assertTrue(active.wait(1))
        urgent = self.add('urgent','B',0)
        self.assertEqual(self.order, ['begin'])
        release.set()
        for item in (first,second,urgent):
            self.queue.wait(item,3)
        self.assertEqual(self.order,['begin','end','urgent','A2'])

    def test_group_and_user_sends_never_interleave(self):
        group_started, group_release = threading.Event(), threading.Event()
        def group_send():
            self.order.append('group-begin')
            group_started.set()
            group_release.wait(2)
            self.order.append('group-end')
        def user_send():
            self.order.append('user')
        group_item = self.queue.enqueue(group_send, priority=0, target='group')
        user_item = self.queue.enqueue(user_send, priority=0, target='user')
        self.release.set()
        self.assertTrue(group_started.wait(1))
        self.assertEqual(self.order, ['group-begin'])
        group_release.set()
        for item in (group_item, user_item):
            self.queue.wait(item, 3)
        self.assertEqual(self.order, ['group-begin', 'group-end', 'user'])

    def test_request_ids_deduplicate_and_reject_different_payloads(self):
        a = self.add('once','A',request_id='id',fingerprint='same')
        b = self.add('duplicate','A',request_id='id',fingerprint='same')
        self.assertIs(a,b)
        with self.assertRaises(ValueError):
            self.add('bad','A',request_id='id',fingerprint='different')
        self.finish([a,b])
        self.assertEqual(self.order,['once'])

    def test_cancel_only_pending(self):
        item = self.add('cancelled','A',request_id='cancel',fingerprint='x')
        self.assertTrue(self.queue.cancel('cancel'))
        self.assertFalse(self.queue.cancel('cancel'))
        with self.assertRaises(SendQueueClosed):
            self.queue.wait(item,1)

    def test_failure_does_not_drop_next_request(self):
        def fail():
            raise RuntimeError('expected')
        bad = self.queue.enqueue(fail,target='A')
        good = self.add('good','A')
        self.release.set()
        with self.assertRaises(RuntimeError):
            self.queue.wait(bad,3)
        self.assertEqual(self.queue.wait(good,3),'good')

    def test_idle_callback_waits_for_grace_and_runs_serially(self):
        import time
        self.queue._idle_grace_seconds = .06
        fired = threading.Event()
        def idle():
            self.order.append('idle')
            fired.set()
        self.queue.set_idle_callback(idle)
        items = [self.add('A1','A'), self.add('A2','A')]
        self.finish(items)
        self.assertFalse(fired.wait(.02))
        self.assertTrue(fired.wait(1))
        self.assertEqual(self.order, ['A1','A2','idle'])
        self.assertEqual(self.queue.snapshot()['active'],0)

    def test_arrival_during_idle_can_enqueue_and_waits_for_idle_completion(self):
        idle_started, idle_release = threading.Event(), threading.Event()
        def idle():
            self.order.append('idle-begin')
            idle_started.set()
            idle_release.wait(1)
            self.order.append('idle-end')
        self.queue.set_idle_callback(idle)
        self.release.set()
        self.assertTrue(idle_started.wait(1))
        self.queue.set_idle_callback(None)
        item=self.add('A','A')
        self.assertFalse(item.done.is_set())
        idle_release.set()
        self.assertEqual(self.queue.wait(item,2),'A')
        self.assertEqual(self.order,['idle-begin','idle-end','A'])


if __name__ == '__main__':
    unittest.main()
