"""Sender health regression: mocked UI, isolated HTTP, no real message sends."""
import queue  # Load stdlib before the legacy sender package adjusts sys.path.
import requests
import ctypes
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.request import urlopen

from core.wechat_sender import wechat_hook_server as hook
from core.wechat_sender.wechat_sender_v3 import WeChatSenderV3


class SenderHealthTests(unittest.TestCase):
    def test_endpoint_and_send_outcomes(self):
        sender = SimpleNamespace(readiness=lambda: True)
        send_queue = hook.PrioritySendQueue(idle_grace_seconds=0)
        httpd = hook.PersistentHTTPServer(('127.0.0.1', 0), hook.WeChatHookHandler)
        worker = threading.Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        handler = object.__new__(hook.WeChatHookHandler)
        previous = hook.WeChatHookHandler._last_send_ok
        try:
            with patch.object(hook, '_send_queue', send_queue), patch.object(hook.WeChatHookHandler, '_get_sender', return_value=sender):
                def state():
                    with urlopen(f'http://127.0.0.1:{httpd.server_port}/sender/status', timeout=3) as response:
                        return json.load(response)
                hook.WeChatHookHandler._last_send_ok = None
                self.assertTrue(state()['wechatReady'])
                self.assertTrue(state()['nativeVoice'])
                self.assertEqual(state()['voiceInputMode'], 'foreground-left-shift')
                self.assertFalse(state()['voiceDeliveryVerification'])
                self.assertIsNone(state()['lastSendOk'])
                self.assertFalse(handler._submit_send(lambda: False, {}, 'health-test'))
                self.assertFalse(state()['lastSendOk'])
                self.assertTrue(handler._submit_send(lambda: True, {}, 'health-test'))
                self.assertTrue(state()['lastSendOk'])
                def fail():
                    raise RuntimeError('isolated send error')
                with self.assertRaisesRegex(RuntimeError, 'isolated send'):
                    handler._submit_send(fail, {}, 'health-test')
                self.assertFalse(state()['lastSendOk'])
                sender.readiness = lambda: False
                self.assertFalse(state()['wechatReady'])
                with patch.object(hook, '_send_queue', None):
                    self.assertTrue(state()['closed'])
                    self.assertFalse(state()['wechatReady'])
        finally:
            hook.WeChatHookHandler._last_send_ok = previous
            send_queue.stop()
            httpd.shutdown()
            httpd.server_close()
            worker.join(3)

    def test_active_sender_keeps_legacy_win_d_submission_path(self):
        sender = WeChatSenderV3()
        with patch('core.wechat_sender.wechat_sender_v3.pyautogui') as gui, \
             patch.object(sender, 'initialize', return_value=True), \
             patch.object(sender, 'send_message', return_value=True), \
             patch.object(sender, 'cleanup', return_value=True):
            self.assertTrue(sender.send_text('text', 'A'))
        gui.hotkey.assert_any_call('win', 'd')

    def test_readiness_requires_active_default_desktop_and_responsive_window(self):
        sender = WeChatSenderV3()
        user32 = MagicMock()
        user32.OpenInputDesktop.return_value = 100
        user32.IsHungAppWindow.return_value = 0
        desktop = ['Default']
        def desktop_info(_handle, _kind, buffer, *_args):
            buffer.value = desktop[0]
            return 1
        user32.GetUserObjectInformationW.side_effect = desktop_info
        def windows(_callback, output):
            output.append({'pid': 10, 'class': 'WeChatMainWndForPC', 'title': 'WeChat', 'hwnd': 20})
        with patch('psutil.process_iter', return_value=[SimpleNamespace(info={'pid': 10, 'name': 'Weixin.exe'})]), patch.object(hook.win32gui, 'EnumWindows', side_effect=windows), patch.object(sender, '_check_session_active', return_value=True), patch.object(ctypes, 'WinDLL', return_value=user32):
            self.assertTrue(sender.readiness())
            user32.CloseDesktop.assert_called_with(100)
            desktop[0] = 'Winlogon'
            self.assertFalse(sender.readiness())
            desktop[0] = 'Default'
            user32.IsHungAppWindow.return_value = 1
            self.assertFalse(sender.readiness())
            user32.OpenInputDesktop.return_value = 0
            self.assertFalse(sender.readiness())
            with patch.object(sender, '_check_session_active', return_value=False):
                self.assertFalse(sender.readiness())
        sender.dry_run = True
        self.assertFalse(sender.readiness())

    def test_session_probe_fails_closed_on_missing_or_unreadable_session(self):
        sender = WeChatSenderV3()
        with patch('win32ts.WTSEnumerateSessions', return_value=[]):
            self.assertFalse(sender._check_session_active(strict=True))
        with patch('win32ts.WTSEnumerateSessions', side_effect=OSError('isolated failure')):
            self.assertFalse(sender._check_session_active(strict=True))


if __name__ == '__main__':
    unittest.main()
