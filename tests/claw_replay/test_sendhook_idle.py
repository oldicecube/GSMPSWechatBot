"""Sendhook idle restoration with a real queue and fake HTTP/desktop boundaries."""
import threading

import pytest

from core.wechat_sender.send_queue import PrioritySendQueue
from core.wechat_sender import wechat_hook_server as hook


@pytest.mark.parametrize('settings, expected', [
    ({'current_wechat': 'root-idle'}, 'root-idle'),
    ({'current_wechat': 'root-idle', 'auto_restore_idle': True}, 'root-idle'),
    ({'current_wechat': 'root-idle', 'auto_restore_idle': False}, None),
    ({'current_wechat': 'root-idle', 'auto_restore_idle': False,
      'wechat_sender': {'auto_restore_idle': True}}, 'root-idle'),
    ({'current_wechat': 'root-idle', 'auto_restore_idle': True,
      'wechat_sender': {'auto_restore_idle': False}}, None),
    ({'current_wx_account': 'alias-idle'}, 'alias-idle'),
    ({'wechat_sender': {'current_wechat': 'nested-idle'}}, 'nested-idle'),
    ({'wechat_sender': {'current_wx_account': 'nested-alias',
                       'restore_idle_account': True}}, 'nested-alias'),
    ({'current_wechat': 'root-idle', 'current_wx_account': 'alias-idle',
      'wechat_sender': {'current_wechat': 'nested-idle'}}, 'root-idle'),
    ({'current_wechat': 'root-idle', 'wechat_sender': {'restore_idle_account': False}}, None),
    ({}, None),
])
def test_sendhook_restores_only_after_send_on_same_worker(monkeypatch, settings, expected):
    operations, queues = [], []
    restored = threading.Event()
    class Sender:
        def switch_chat(self, target):
            operations.append(('restore', target, threading.get_ident()))
            restored.set()
            return True
    def queue_factory():
        queue = PrioritySendQueue(idle_grace_seconds=0.02)
        queues.append(queue)
        return queue
    class Server:
        def __init__(self, *args):
            pass
        def serve_forever(self, **kwargs):
            # Starting with no work must leave the real desktop untouched.
            assert not restored.wait(0.04)
            queue = queues[0]
            work = queue.enqueue(
                lambda: operations.append(('send', 'synthetic', threading.get_ident())),
                target='synthetic')
            queue.wait(work, 2)
            if expected is not None:
                assert restored.wait(2)
            else:
                assert not restored.wait(0.08)
        def server_close(self):
            pass
    monkeypatch.setattr(hook, 'PrioritySendQueue', queue_factory)
    monkeypatch.setattr(hook, 'PersistentHTTPServer', Server)
    monkeypatch.setattr(hook.WeChatHookHandler, '_get_sender', staticmethod(lambda: Sender()))
    monkeypatch.setattr(hook.WeChatHookHandler, '_sender_config', {})
    monkeypatch.setattr(hook, '_httpd', None)
    monkeypatch.setattr(hook, '_send_queue', None)
    ready, startup = threading.Event(), {}
    hook.run_server(config=settings, ready_event=ready, startup_state=startup)
    assert ready.is_set() and startup == {'bound': True}
    assert operations[0][:2] == ('send', 'synthetic')
    if expected is not None:
        assert [x[:2] for x in operations] == [('send', 'synthetic'), ('restore', expected)]
        assert operations[0][2] == operations[1][2]
    else:
        assert len(operations) == 1
    assert hook._httpd is None and hook._send_queue is None
