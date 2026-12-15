"""Background keyboard transactions without visual/content verification."""
from contextlib import contextmanager, nullcontext
import logging
from pathlib import Path
import threading
import time

from .background_input import BackgroundFocusChanged, NativeBackgroundInput, UIStateError, desktop_send_lock
from .clipboard_lease import ClipboardLease
from .virtual_mic import VirtualMicInjector

logger = logging.getLogger(__name__)


class BackgroundSenderMixin:
    _background_mutex = threading.RLock()

    def __init__(self, config=None):
        super().__init__(config)
        self.native = None
        self._cached_target = None
        self._cached_at = 0.0
        self._batch_depth = 0
        self.last_error = None
        self.last_receipt = {}
        self._ui_lock = self._background_mutex

    def initialize(self):
        if self.dry_run:
            self.is_initialized = True
            return True
        if self.native is None:
            self.native = NativeBackgroundInput()
        old_hwnd = self.native.hwnd
        window = self.native.bind()
        if old_hwnd != window['hwnd']:
            self._cached_target = None
        self.main_window_hwnd, self.wechat_pid = window['hwnd'], window['pid']
        self.wechat_pids = [window['pid']]
        self.is_initialized = True
        return True

    def activate_application(self):
        """Compatibility entry point; never activates the window."""
        return self.initialize()

    _activate_once = activate_application

    @contextmanager
    def batch_transaction(self):
        with self._ui_lock, (nullcontext() if self.dry_run else desktop_send_lock()):
            self._batch_depth += 1
            try:
                yield
            finally:
                self._batch_depth -= 1

    def _ensure_chat(self, target, attempts=3):
        # This cache is an optimization, never evidence of recipient identity.
        if self._cached_target == target and (self._batch_depth or time.monotonic() - self._cached_at < 3):
            return
        self._cached_target = None
        for attempt in range(attempts):
            try:
                self.native.chord(0x11, 0x46)
                self.native.chord(0x11, 0x41)
                self.native.text(target)
                time.sleep(.35)
                self.native.press(0x0D)
                time.sleep(.2)
                self._cached_target, self._cached_at = target, time.monotonic()
                return
            except BackgroundFocusChanged:
                raise
            except UIStateError:
                # Retry only pre-composition transport failures.
                if attempt == attempts - 1 or self.native._foreign_input.is_set():
                    raise
                self.native.press(0x1B)
                time.sleep(.2 * (attempt + 1))

    def _execute(self, target, compose):
        self.last_error = None
        self.last_receipt = {'status': 'preparing', 'submitted': False,
                             'target_verified': False, 'recipient_delivery_confirmed': False}
        if self.dry_run:
            self.last_receipt['status'] = 'dry_run'
            return True
        with self._ui_lock:
            for attempt in range(3):
                composing = False
                self.last_receipt['attempts'] = attempt + 1
                try:
                    self.initialize()
                    with self.native.transaction():
                        # If WeChat already has focus, the user may have changed
                        # chats since the previous send. Never reuse that cache.
                        if self.native.foreground == self.native.hwnd:
                            self._cached_target = None
                        self._ensure_chat(target, attempts=1)
                        composing = True
                        compose(self.native)
                    self._cached_at = time.monotonic()
                    return True
                except Exception as exc:
                    self._cached_target = None
                    if (isinstance(exc, UIStateError) and not isinstance(exc, BackgroundFocusChanged)
                            and not composing and attempt < 2):
                        # Safe to retry only before touching a message draft.
                        time.sleep(.25 * (attempt + 1))
                        continue
                    self.last_error = str(exc)
                    self.last_receipt.update(status='uncertain' if self.last_receipt['submitted'] else 'failed',
                                             error=str(exc), focus_interrupted=isinstance(exc, BackgroundFocusChanged))
                    # Never replay a partial draft, mention or submission.
                    logger.warning('Background send %s target=%r: %s', self.last_receipt['status'], target, exc)
                    return False

    def _submit_draft(self, native):
        self.last_receipt['submitted'] = True
        native.chord(0x12, 0x53)
        time.sleep(.3)
        self.last_receipt.update(status='submitted_unverified', confirmation='none')

    def search_group(self, group_name):
        with self._ui_lock:
            if self.dry_run:
                return True
            try:
                self.initialize()
                self._cached_target = None
                with self.native.transaction():
                    self._ensure_chat(group_name)
                return True
            except Exception as exc:
                self.last_error, self._cached_target = str(exc), None
                return False

    smart_search_group = search_group
    switch_chat = search_group

    def send_text(self, text, target_group):
        def compose(native):
            native.text(text)
            self._submit_draft(native)
        return self._execute(target_group, compose)

    def send_message(self, message, target_group=None):
        if not target_group:
            self.last_error = 'An explicit destination is required'
            return False
        return self.send_text(message, target_group)

    def send_message_to_current_chat(self, message):
        return self.send_message(message, self._cached_target)

    def send_text_with_mentions(self, segments, target_group):
        if not isinstance(segments, list) or not segments:
            return False
        for item in segments:
            if not isinstance(item, dict) or item.get('type') not in {'text', 'mention'}:
                return False
            if item['type'] == 'text' and not isinstance(item.get('text'), str):
                return False
            if item['type'] == 'mention' and (not item.get('wxid') or not isinstance(item.get('nickname'), str) or not item['nickname'].strip()):
                return False

        def compose(native):
            for item in segments:
                if item['type'] == 'text':
                    native.text(item['text'])
                else:
                    native.chord(0x10, 0x32)
                    time.sleep(.2)
                    native.text(item['nickname'])
                    time.sleep(.5)
                    # Without a candidate, Enter may send text; never retry it.
                    self.last_receipt['submitted'] = True
                    native.press(0x0D)
                    time.sleep(.15)
            self._submit_draft(native)
        return self._execute(target_group, compose)

    def send_file(self, file_path, target_group):
        path = Path(file_path).resolve()
        if not path.is_file():
            self.last_error = 'File does not exist'
            return False

        def compose(native):
            with ClipboardLease().files([path]):
                native.chord(0x11, 0x56)
                time.sleep(.4)
            time.sleep(.8)
            self._submit_draft(native)
        return self._execute(target_group, compose)

    def send_voice(self, voice_path, target_group, duration=None, start=None):
        self.last_error = None
        self.last_receipt = {'status': 'preparing', 'submitted': False,
                             'target_verified': False, 'recipient_delivery_confirmed': False,
                             'input_mode': 'foreground-right-alt'}
        if self.dry_run:
            self.last_receipt['status'] = 'dry_run'
            return True
        voice_state = None
        with self._ui_lock:
            try:
                # Fail invalid audio before switching chat or borrowing foreground.
                injector = VirtualMicInjector(self.voice_playback_device, self.voice_capture_device)
                prepared = injector.prepare(voice_path, duration, start)
                with desktop_send_lock():
                    self.initialize()
                    with self.native.transaction():
                        self._ensure_chat(target_group)
                    # The background watcher has exited; only recording takes foreground.
                    with self.native.foreground_voice() as voice_state:
                        # Releasing the key may submit even a partial recording. Any
                        # subsequent error must be uncertain, never automatically retried.
                        self.last_receipt['submitted'] = True
                        with self.native.held_foreground_voice_key():
                            if voice_state['cancel_event'].wait(.5):
                                raise UIStateError('Voice recording lost foreground')
                            played = injector.play_prepared(prepared, voice_state['cancel_event'])
                            if voice_state['cancel_event'].wait(.15):
                                raise UIStateError('Voice recording lost foreground')
                        if voice_state['cancel_event'].is_set():
                            raise UIStateError('Voice submission interrupted')
                    self.last_receipt.update(status='submitted_unverified', confirmation='none',
                                             played_seconds=played)
                    self._cached_at = time.monotonic()
                return True
            except Exception as exc:
                self._cached_target = None
                self.last_error = str(exc)
                self.last_receipt.update(status='uncertain' if self.last_receipt['submitted'] else 'failed',
                                         error=str(exc))
                logger.warning('Voice send %s target=%r: %s',
                               self.last_receipt['status'], target_group, exc)
                return False
            finally:
                if voice_state is not None:
                    self.last_receipt['foreground_restored'] = voice_state['foreground_restored']

    def _press_voice_key(self):
        raise UIStateError('Standalone global voice keys are disabled; use send_voice')

    _release_voice_key = _press_voice_key

    def cleanup(self):
        self._cached_target = None
        self.is_initialized = False
        return True

    def get_debug_info(self):
        return {'backend': 'win32-background', 'ocr': False, 'screenshots': False,
                'target_verification': False, 'clipboard': 'temporary-preserved-for-all-text-and-files',
                'native_voice': True, 'voice_input_mode': 'foreground-right-alt',
                'last_error': self.last_error, 'last_receipt': self.last_receipt}
