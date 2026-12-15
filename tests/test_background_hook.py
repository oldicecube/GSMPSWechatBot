"""HTTP regression with mocked desktop, including Unicode and atomic batches."""
import threading
import unittest
from unittest.mock import patch

import requests

from core.wechat_sender import wechat_hook_server as hook


class FakeSender:
    dry_run = True
    last_error = None
    last_receipt = {'status': 'submitted_unverified', 'submitted': True}

    def __init__(self):
        self.calls = []

    def send_text(self, content, target):
        self.calls.append((target, content))
        return content != 'fail'


class BackgroundHookTests(unittest.TestCase):
    def setUp(self):
        self.sender = FakeSender()
        self.queue = hook.PrioritySendQueue()
        self.server = hook.PersistentHTTPServer(('127.0.0.1', 0), hook.WeChatHookHandler)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.patches = [patch.object(hook, '_send_queue', self.queue),
                        patch.object(hook.WeChatHookHandler, '_get_sender', return_value=self.sender)]
        for item in self.patches:
            item.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(2)
        self.queue.stop()
        for item in reversed(self.patches):
            item.stop()

    def send(self, operations, request_id='test', **kwargs):
        return requests.post(f'http://127.0.0.1:{self.server.server_port}/wxSend/batch',
                             json={'target': 'A', 'operations': operations,
                                   'request_id': request_id, **kwargs}, timeout=3)

    def test_unicode_and_duplicate_request(self):
        ops = [{'content': '中文😀\n第二行', 'preserve_text': True},
               {'content': '独立消息', 'preserve_text': True}]
        response = self.send(ops)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['results']), 2)
        self.assertEqual(self.sender.calls, [('A', '中文😀\n第二行'), ('A', '独立消息')])
        self.assertEqual(self.send(ops).status_code, 200)
        self.assertEqual(len(self.sender.calls), 2)

    def test_batch_failure_stops_following_operations(self):
        response = self.send([{'content': s} for s in ['good', 'fail', 'after']])
        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(response.json()['results']), 2)
        self.assertEqual(self.sender.calls, [('A', 'good'), ('A', 'fail')])

    def test_batch_cannot_override_destination(self):
        response = self.send([{'target': 'B', 'content': 'text'}])
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.sender.calls)


if __name__ == '__main__':
    unittest.main()
