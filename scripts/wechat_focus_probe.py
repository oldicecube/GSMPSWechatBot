"""Passive foreground/focus/send-log correlation. Never injects input or reads titles.

No screenshots, OCR, keystrokes, message bodies, clipboard or app activation.
Run separately from the bot; no restart or changes to the running sender needed.
"""
from __future__ import annotations

import argparse
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=float, default=300)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    import psutil

    user = C.WinDLL('user32', use_last_error=True)
    user.GetForegroundWindow.restype = W.HWND
    user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
    user.GetWindowThreadProcessId.restype = W.DWORD
    user.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
    user.GetAsyncKeyState.argtypes = [C.c_int]
    user.GetAsyncKeyState.restype = C.c_short
    user.GetAncestor.argtypes = [W.HWND, W.UINT]
    user.GetAncestor.restype = W.HWND
    user.GetWindowLongW.argtypes = [W.HWND, C.c_int]
    user.GetWindowLongW.restype = C.c_long
    user.GetWindow.argtypes = [W.HWND, W.UINT]
    user.GetWindow.restype = W.HWND
    user.IsWindowVisible.argtypes = [W.HWND]

    class LastInput(C.Structure):
        _fields_ = [('cbSize', W.UINT), ('dwTime', W.DWORD)]

    class GUIThreadInfo(C.Structure):
        _fields_ = [('cbSize', W.DWORD), ('flags', W.DWORD),
                    ('active', W.HWND), ('focus', W.HWND), ('capture', W.HWND),
                    ('menu', W.HWND), ('move_size', W.HWND), ('caret', W.HWND),
                    ('caret_rect', W.RECT)]
    user.GetGUIThreadInfo.argtypes = [W.DWORD, C.POINTER(GUIThreadInfo)]

    callback_type = C.WINFUNCTYPE(None, W.HANDLE, W.DWORD, W.HWND,
                                 C.c_long, C.c_long, W.DWORD, W.DWORD)
    user.SetWinEventHook.argtypes = [W.DWORD, W.DWORD, W.HMODULE, callback_type,
                                   W.DWORD, W.DWORD, W.DWORD]
    user.SetWinEventHook.restype = W.HANDLE
    user.UnhookWinEvent.argtypes = [W.HANDLE]
    root = Path(__file__).resolve().parents[1]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    names = {}
    observed = {'foreground_changes': 0, 'wechat_foreground_entries': 0, 'send_events': 0}
    log_positions = {}
    initial_logs = set((root / 'logs').glob('app_*.jsonl'))
    for path in initial_logs:
        log_positions[path] = path.stat().st_size

    with args.output.open('w', encoding='utf-8', buffering=1) as output:
        def emit(kind, **data):
            output.write(json.dumps({'time': datetime.now().astimezone().isoformat(timespec='milliseconds'),
                                     'monotonic': time.monotonic(), 'kind': kind, **data},
                                    ensure_ascii=False) + '\n')

        def window(hwnd):
            pid = W.DWORD()
            tid = user.GetWindowThreadProcessId(hwnd, C.byref(pid))
            if pid.value not in names:
                try:
                    names[pid.value] = psutil.Process(pid.value).name()
                except psutil.Error:
                    names[pid.value] = 'unknown'
            value = C.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, value, len(value))
            gui = GUIThreadInfo()
            gui.cbSize = C.sizeof(gui)
            has_gui = user.GetGUIThreadInfo(tid, C.byref(gui)) if tid else False
            extended = user.GetWindowLongW(hwnd, -20)
            return {'hwnd': int(hwnd or 0), 'pid': pid.value, 'tid': tid,
                    'process': names[pid.value], 'class': value.value,
                    'topmost': bool(extended & 0x8),
                    'no_activate': bool(extended & 0x08000000),
                    'owner': int(user.GetWindow(hwnd, 4) or 0),
                    'thread_active': int(gui.active or 0) if has_gui else None,
                    'thread_focus': int(gui.focus or 0) if has_gui else None,
                    'thread_capture': int(gui.capture or 0) if has_gui else None}

        def inputs():
            last = LastInput(C.sizeof(LastInput), 0)
            user.GetLastInputInfo(C.byref(last))
            return {'last_input_tick': last.dwTime,
                    'held_controls': [name for vk, name in
                        [(1, 'mouse_left'), (2, 'mouse_right'), (0x10, 'shift'),
                         (0x11, 'ctrl'), (0x12, 'alt')]
                        if user.GetAsyncKeyState(vk) & 0x8000]}

        @callback_type
        def event_hook(hook, event, hwnd, object_id, child_id, thread_id, event_tick):
            try:
                info = window(hwnd)
                if event != 3 and info['process'].lower() not in ('weixin.exe', 'wechat.exe'):
                    return
                if event == 3:
                    observed['foreground_changes'] += 1
                    if info['process'].lower() in ('weixin.exe', 'wechat.exe'):
                        observed['wechat_foreground_entries'] += 1
                emit('win_event', event={3:'foreground', 0x8005:'focus', 0x8002:'show'}.get(event, event),
                     window=info, object_id=object_id, child_id=child_id,
                     generating_tid=thread_id, event_tick=event_tick,
                     foreground=window(user.GetForegroundWindow()), **inputs())
            except Exception as exc:
                emit('probe_error', error=type(exc).__name__)

        hooks = [user.SetWinEventHook(event, event, None, event_hook, 0, 0, 0)
                 for event in (3, 0x8005, 0x8002)]
        if not all(hooks):
            raise C.WinError(C.get_last_error())
        started = time.monotonic()
        emit('started', seconds=args.seconds, foreground=window(user.GetForegroundWindow()),
             bot_pids=[p.info['pid'] for p in psutil.process_iter(['pid','name','cmdline'])
                       if p.info['name'].lower() == 'python.exe' and 'main.py' in (p.info['cmdline'] or [])])
        print(f'LISTENING {args.output}', flush=True)
        last_logs = 0
        msg = W.MSG()
        try:
            while time.monotonic() - started < args.seconds:
                while user.PeekMessageW(C.byref(msg), None, 0, 0, 1):
                    user.TranslateMessage(C.byref(msg))
                    user.DispatchMessageW(C.byref(msg))
                if time.monotonic() - last_logs >= .25:
                    last_logs = time.monotonic()
                    for path in (root / 'logs').glob('app_*.jsonl'):
                        position = log_positions.get(path, 0)
                        if path.stat().st_size <= position:
                            continue
                        with path.open('rb') as stream:
                            stream.seek(position)
                            while True:
                                line = stream.readline()
                                if not line or not line.endswith(b'\n'):
                                    break
                                log_positions[path] = stream.tell()
                                try:
                                    record = json.loads(line)
                                except (ValueError, UnicodeError):
                                    continue
                                name = record.get('logger_name', record.get('logger', ''))
                                if name.startswith('core.wechat_sender'):
                                    observed['send_events'] += 1
                                    emit('send_log', logger=name, event=record.get('event', '')[:1000],
                                         original_time=record.get('timestamp'), file=path.name)
                time.sleep(.01)
        finally:
            for hook in hooks:
                user.UnhookWinEvent(hook)
            emit('finished', elapsed=time.monotonic() - started, **observed)
            print(json.dumps(observed), flush=True)


if __name__ == '__main__':
    main()
