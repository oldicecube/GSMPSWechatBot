import re
import os
import socket
from pathlib import Path


def discomfort_rule(text):
    if re.search(r'(?:别|不要|不想|不喜欢).{0,10}(?:主动|汇报|发这些|刷屏|打扰)', text):
        return 'no_proactive'
    if re.search(r'(?:别|不要|不舒服|反感|不喜欢).{0,10}(?:玩梗|这么说|开玩笑|叫我|称呼)', text):
        return 'respect_discomfort'
    return None


def old_runtime_processes(root):
    import psutil
    found = []
    root = Path(root).resolve()
    for process in psutil.process_iter(['pid', 'name', 'cmdline', 'cwd']):
        try:
            if process.pid == os.getpid():
                continue
            if not str(process.info['name']).lower().startswith(('python', 'pythonw')):
                continue
            for arg in (process.info['cmdline'] or [])[1:]:
                if str(arg).replace('\\','/').split('/')[-1].lower() not in {'main.py', 'claw_main.py', 'launcher.py'}:
                    continue
                cwd = Path(process.info['cwd'] or root)
                script = Path(arg)
                script = script.resolve() if script.is_absolute() else (cwd / script).resolve()
                if script.parent == root:
                    found.append({'pid': process.pid, 'entrypoint': script.name})
        except (psutil.Error, OSError):
            continue
    return found


def port_available(host, port):
    with socket.socket() as sock:
        if os.name == 'nt':
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False
