"""Window-targeted Qt input without screenshots, OCR or target verification.

All callers hold the sender's process-wide UI mutex for a full transaction.
Window/process and input-interruption checks protect the input transport only.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import threading
import time
import logging


logger = logging.getLogger(__name__)


class _KeyboardInput(C.Structure):
    _fields_ = [('wVk', W.WORD), ('wScan', W.WORD), ('dwFlags', W.DWORD),
                ('time', W.DWORD), ('dwExtraInfo', C.c_size_t)]


class _MouseInput(C.Structure):
    _fields_ = [('dx', W.LONG), ('dy', W.LONG), ('mouseData', W.DWORD),
                ('dwFlags', W.DWORD), ('time', W.DWORD), ('dwExtraInfo', C.c_size_t)]


class _InputPayload(C.Union):
    _fields_ = [('ki', _KeyboardInput), ('mi', _MouseInput)]


class _Input(C.Structure):
    _anonymous_ = ('payload',)
    _fields_ = [('type', W.DWORD), ('payload', _InputPayload)]


class UIStateError(RuntimeError):
    pass


class BackgroundFocusChanged(UIStateError):
    """The desktop focus changed; never retry by adopting the new foreground."""


class DeliveryUncertain(UIStateError):
    """A submission may have happened. Never automatically repeat it."""


@contextmanager
def desktop_send_lock():
    """Serialize new sender instances across processes on this Windows session."""
    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
    kernel.CreateMutexW.restype = W.HANDLE
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    kernel.ReleaseMutex.argtypes = [W.HANDLE]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    handle = kernel.CreateMutexW(None, False, 'Local\\GSMPSWechatBackgroundSender')
    if not handle:
        raise UIStateError('Cannot create desktop sender lock')
    acquired = False
    try:
        acquired = kernel.WaitForSingleObject(handle, 180000) in (0, 0x80)
        if not acquired:
            raise UIStateError('Timed out waiting for desktop sender lock')
        yield
    finally:
        if acquired:
            kernel.ReleaseMutex(handle)
        kernel.CloseHandle(handle)


class NativeBackgroundInput:
    def __init__(self):
        self.u = C.WinDLL('user32', use_last_error=True)
        self.k = C.WinDLL('kernel32', use_last_error=True)
        self.u.GetForegroundWindow.restype = W.HWND
        self.u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
        self.u.GetWindowThreadProcessId.restype = W.DWORD
        self.u.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
        self.u.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
        self.u.IsWindow.argtypes = [W.HWND]
        self.u.IsIconic.argtypes = [W.HWND]
        self.u.IsWindowVisible.argtypes = [W.HWND]
        self.u.AttachThreadInput.argtypes = [W.DWORD, W.DWORD, W.BOOL]
        self.u.GetAsyncKeyState.argtypes = [C.c_int]
        self.u.GetAsyncKeyState.restype = C.c_short
        self.u.GetKeyboardState.argtypes = [C.POINTER(C.c_ubyte)]
        self.u.SetKeyboardState.argtypes = [C.POINTER(C.c_ubyte)]
        self.u.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM,
                                              W.UINT, W.UINT, C.POINTER(C.c_size_t)]
        self.u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        self.u.SetForegroundWindow.argtypes = [W.HWND]
        self.u.SendInput.argtypes = [W.UINT, C.POINTER(_Input), C.c_int]
        self.u.SendInput.restype = W.UINT
        self.enum_type = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        self.u.EnumWindows.argtypes = [self.enum_type, W.LPARAM]
        self.u.EnumChildWindows.argtypes = [W.HWND, self.enum_type, W.LPARAM]
        self.hwnd = None
        self.pid = None
        self.tid = None
        self._foreign_input = threading.Event()
        self.foreground = None
        self._was_foreground = None
        self._last_input_step = 'idle'

    def window_text(self, hwnd):
        value = C.create_unicode_buffer(2048)
        self.u.GetWindowTextW(hwnd, value, len(value))
        return value.value

    def window_class(self, hwnd):
        value = C.create_unicode_buffer(256)
        self.u.GetClassNameW(hwnd, value, len(value))
        return value.value

    def windows(self, parent=None):
        items = []

        @self.enum_type
        def visit(hwnd, _):
            if self.u.IsWindowVisible(hwnd):
                pid = W.DWORD()
                tid = self.u.GetWindowThreadProcessId(hwnd, C.byref(pid))
                items.append({'hwnd': hwnd, 'pid': pid.value, 'tid': tid,
                              'class': self.window_class(hwnd), 'title': self.window_text(hwnd)})
            return True

        if parent:
            self.u.EnumChildWindows(parent, visit, 0)
        else:
            self.u.EnumWindows(visit, 0)
        return items

    def bind(self):
        import psutil
        candidates = []
        for window in self.windows():
            if window['class'] != 'Qt51514QWindowIcon':
                continue
            try:
                if psutil.Process(window['pid']).name().lower() in {'weixin.exe', 'wechat.exe'}:
                    candidates.append(window)
            except psutil.Error:
                continue
        if len(candidates) != 1:
            raise UIStateError(f'Expected one supported WeChat window, found {len(candidates)}')
        selected = candidates[0]
        self.hwnd, self.pid, self.tid = selected['hwnd'], selected['pid'], selected['tid']
        if self.u.IsIconic(self.hwnd):
            raise UIStateError('WeChat is minimized; background sender will not activate it')
        return selected

    def guard(self):
        if not self.hwnd or not self.u.IsWindow(self.hwnd) or self.u.IsIconic(self.hwnd):
            raise UIStateError('WeChat window changed or became unavailable')
        self._observe_foreground()
        if self._foreign_input.is_set():
            raise BackgroundFocusChanged('WeChat took foreground during the transaction')

    def _observe_foreground(self):
        # Check at each input boundary too: a 10ms watcher alone can miss a
        # focus change immediately before a submit or transaction completion.
        previous = getattr(self, '_was_foreground', None)
        if previous is None:
            return
        foreground = self.u.GetForegroundWindow()
        pid = W.DWORD()
        self.u.GetWindowThreadProcessId(foreground, C.byref(pid))
        current = pid.value == self.pid
        if current and not previous and not self._foreign_input.is_set():
            self._foreign_input.set()
            logger.warning('Unexpected WeChat foreground transition: step=%s hwnd=%s initial_hwnd=%s',
                           self._last_input_step, foreground, self.foreground)
        self._was_foreground = current

    def _activate_foreground(self, hwnd):
        """Bounded focus request, reserved for the explicitly foreground voice path."""
        if self.u.GetForegroundWindow() == hwnd:
            return
        caller = self.k.GetCurrentThreadId()
        foreground = self.u.GetForegroundWindow()
        threads = {self.u.GetWindowThreadProcessId(window, None)
                   for window in (foreground, hwnd) if window}
        attached = []
        try:
            for tid in threads - {caller, 0}:
                if self.u.AttachThreadInput(caller, tid, True):
                    attached.append(tid)
            self.u.SetForegroundWindow(hwnd)
        finally:
            for tid in reversed(attached):
                self.u.AttachThreadInput(caller, tid, False)
        deadline = time.monotonic() + .5
        while self.u.GetForegroundWindow() != hwnd:
            if time.monotonic() >= deadline:
                raise UIStateError('Cannot activate window for voice recording')
            time.sleep(.01)

    @contextmanager
    def foreground_voice(self):
        """Temporarily activate only for voice; respect later user focus changes."""
        if not self.hwnd or not self.u.IsWindow(self.hwnd) or self.u.IsIconic(self.hwnd):
            raise UIStateError('WeChat window unavailable for voice recording')
        if any(self.u.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            raise UIStateError('Physical modifier is held; voice recording deferred')
        previous = self.u.GetForegroundWindow()
        stop = threading.Event()
        state = {'cancel_event': threading.Event(), 'foreground_restored': False}
        watcher = None

        def watch():
            while not stop.wait(.02):
                if self.u.GetForegroundWindow() != self.hwnd:
                    state['cancel_event'].set()
                    return

        try:
            logger.info('Voice foreground requested: previous_hwnd=%s wechat_hwnd=%s', previous, self.hwnd)
            self._activate_foreground(self.hwnd)
            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            yield state
        finally:
            stop.set()
            if watcher is not None:
                watcher.join(.5)
            # Do not steal focus back if the user has deliberately switched away.
            if (previous and previous != self.hwnd and self.u.IsWindow(previous)
                    and self.u.GetForegroundWindow() == self.hwnd):
                try:
                    self._activate_foreground(previous)
                    state['foreground_restored'] = True
                except UIStateError:
                    state['foreground_restored'] = False
            logger.info('Voice foreground finished: restored=%s cancelled=%s',
                        state['foreground_restored'], state['cancel_event'].is_set())

    def _right_alt_input(self, down):
        event = _Input()
        event.type = 1  # INPUT_KEYBOARD
        event.ki.wScan = 0x38
        event.ki.dwFlags = 0x0008 | 0x0001 | (0 if down else 0x0002)
        if self.u.SendInput(1, C.byref(event), C.sizeof(event)) != 1:
            raise UIStateError('Cannot inject right Alt voice key')

    @contextmanager
    def held_foreground_voice_key(self):
        if self.u.GetForegroundWindow() != self.hwnd:
            raise UIStateError('WeChat lost foreground before recording')
        try:
            self._right_alt_input(True)
            yield
        finally:
            # Key-up is mandatory even when playback fails or focus moves away.
            self._right_alt_input(False)
            time.sleep(.2)

    def send(self, message, value=0, lparam=0, hwnd=None):
        self.guard()
        return self._send_unchecked(message, value, lparam, hwnd)

    def _send_unchecked(self, message, value=0, lparam=0, hwnd=None):
        # Used only inside a guarded transaction / bounded character chunk.
        self._last_input_step = f'message:0x{message:04x}'
        result = C.c_size_t()
        if not self.u.SendMessageTimeoutW(hwnd or self.hwnd, message, value, lparam,
                                         0x22, 1500, C.byref(result)):
            raise UIStateError('Target window did not process input in time')
        return result.value

    @contextmanager
    def transaction(self):
        with desktop_send_lock():
            with self._transaction():
                yield self

    @contextmanager
    def _transaction(self):
        self.bind()
        self._foreign_input.clear()
        self.foreground = self.u.GetForegroundWindow()
        initial_pid = W.DWORD()
        self.u.GetWindowThreadProcessId(self.foreground, C.byref(initial_pid))
        initially_foreground = initial_pid.value == self.pid
        self._was_foreground = initially_foreground
        self._last_input_step = 'transaction_start'
        self.guard()
        stop = threading.Event()

        def watch():
            # An already-foreground WeChat is a valid target too. Merely being
            # visible/focused is not evidence of user input. Only a transition
            # from another application interrupts a background transaction.
            while not stop.wait(.01):
                self._observe_foreground()
                if self._foreign_input.is_set():
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            self.send(7)  # Qt focus notification, NOT WM_ACTIVATE.
            time.sleep(.1)
            yield self
            self.guard()
        finally:
            stop.set()
            watcher.join(1)
            if self.hwnd and self.u.IsWindow(self.hwnd) and self.u.GetForegroundWindow() != self.hwnd:
                result = C.c_size_t()
                self.u.SendMessageTimeoutW(self.hwnd, 8, 0, 0, 0x22, 500, C.byref(result))
            self._was_foreground = None

    def key(self, vk, down=True, hwnd=None, alt=False):
        scan = self.u.MapVirtualKeyW(vk, 0)
        # Window key messages identify right Ctrl/Alt with the extended bit,
        # while wParam uses the generic modifier. Keep the side in key state.
        extended = vk in (0xA3, 0xA5)
        message_vk = {0xA0: 0x10, 0xA1: 0x10, 0xA2: 0x11,
                      0xA3: 0x11, 0xA4: 0x12, 0xA5: 0x12}.get(vk, vk)
        lp = (1 | ((scan & 0xFF) << 16) | (int(extended) << 24)
              | ((1 << 29) if alt and message_vk != 0x12 else 0))
        if not down:
            lp |= 0xC0000000
        self.guard()
        self._last_input_step = f'key:{"down" if down else "up"}:0x{vk:02x}'
        # Qt shortcuts need queued key events; synchronous WM_KEYDOWN alone
        # does not consistently drive Qt's shortcut dispatch.
        if not self.u.PostMessageW(hwnd or self.hwnd, (0x104 if down else 0x105) if alt else (0x100 if down else 0x101), message_vk, lp):
            raise UIStateError('Cannot post key to target window')
        time.sleep(.03)
        self.guard()

    @contextmanager
    def held(self, modifier):
        """Associate input queues only for the lifetime of one key chord."""
        generic = {0xA0: 0x10, 0xA1: 0x10, 0xA2: 0x11,
                   0xA3: 0x11, 0xA4: 0x12, 0xA5: 0x12}.get(modifier, modifier)
        if generic not in (0x10, 0x11, 0x12):
            raise ValueError('Unsupported keyboard modifier')
        self.guard()
        if any(self.u.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            raise UIStateError('Physical modifier is held; retry after it is released')
        caller = self.k.GetCurrentThreadId()
        msg = W.MSG()
        self.u.PeekMessageW(C.byref(msg), None, 0, 0, 0)
        if not self.u.AttachThreadInput(self.tid, caller, True):
            raise UIStateError('Cannot attach the target input queue')
        old = (C.c_ubyte * 256)()
        if not self.u.GetKeyboardState(old):
            self.u.AttachThreadInput(self.tid, caller, False)
            raise UIStateError('Cannot read target input state')
        state = (C.c_ubyte * 256).from_buffer_copy(old)
        side = modifier if modifier != generic else {0x10: 0xA0, 0x11: 0xA2, 0x12: 0xA4}[generic]
        state[generic] |= 128
        state[side] |= 128
        try:
            if not self.u.SetKeyboardState(state):
                raise UIStateError('Cannot set target modifier state')
            self.key(modifier, True, alt=generic == 0x12)
            yield
        finally:
            # Always release our key, even if a guard failed. Never send a submit key here.
            result = C.c_size_t()
            scan = self.u.MapVirtualKeyW(modifier, 0) & 0xFF
            self.u.PostMessageW(self.hwnd, 0x105 if generic == 0x12 else 0x101,
                                generic, 1 | (scan << 16) | 0xC0000000
                                | (int(modifier in (0xA3, 0xA5)) << 24))
            time.sleep(.03)
            self.u.SetKeyboardState(old)
            self.u.AttachThreadInput(self.tid, caller, False)

    def chord(self, modifier, vk):
        with self.held(modifier):
            self.key(vk, alt=modifier == 0x12)
            self.key(vk, False, alt=modifier == 0x12)
        time.sleep(.035)

    def press(self, vk, hwnd=None):
        self.key(vk, True, hwnd)
        self.key(vk, False, hwnd)
        time.sleep(.035)

    def text(self, value, hwnd=None):
        """Direct UTF-16 entry, including long text and emoji; no clipboard writes."""
        value = str(value).replace('\r\n', '\n').replace('\r', '\n')
        if '\0' in value:
            raise ValueError('NUL is not supported in a message')
        for index, part in enumerate(value.split('\n')):
            if index:
                self.chord(0x10, 0x0D)
            encoded = part.encode('utf-16-le')
            for offset in range(0, len(encoded), 2):
                # Synchronous delivery preserves ordering before Alt+S; avoid
                # querying window state for every character of a long message.
                if offset % 128 == 0:
                    self.guard()
                self._send_unchecked(0x102, int.from_bytes(encoded[offset:offset + 2], 'little'), hwnd=hwnd)
        self.guard()

    def popups(self):
        return [w for w in self.windows() if w['pid'] == self.pid
                and w['hwnd'] != self.hwnd and w['class'] in
                {'Qt51514QWindowToolSaveBits', '#32770', 'Qt51514QWindowTool'}]

