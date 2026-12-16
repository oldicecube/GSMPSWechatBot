"""One-click Claw launcher. Importing this module has no startup side effects."""
from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.claw.config import ClawConfig
from src.claw.runtime_support import old_runtime_processes, port_available


def check_exclusion(config):
    conflicts = old_runtime_processes(config.root)
    if conflicts:
        raise RuntimeError('Another bot runtime is still active. Stop its terminal first. ' + str(conflicts))
    l1 = config.section('l1')
    if l1.get('wechat_enabled') and not port_available(l1['send_host'], l1['send_port']):
        raise RuntimeError('The WeChat sender port is occupied. No adapters were started.')


def listening(url):
    parsed = urlparse(url)
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    try:
        with socket.create_connection((parsed.hostname, port), timeout=1):
            return True
    except OSError:
        return False


def prepare_adapters(config):
    """Called only on an explicit production start. Reuse running L1 services."""
    from core.weflow_headless import WeFlowCore
    startup, l1 = config.section('startup'), config.section('l1')
    owned_weflow = None
    try:
        if l1.get('wechat_enabled') and not listening(l1['weflow_base']):
            if not startup.get('weflow_autostart', False):
                raise RuntimeError('WeFlow is offline and startup.weflow_autostart is disabled.')
            owned_weflow = WeFlowCore(str(config.root))
            owned_weflow.config = str(config.path(config.values.get('local_config', 'config.json')))
            if not owned_weflow.start(timeout=30):
                raise RuntimeError('WeFlow could not start. Existing build and installed dependencies are required.')
        if l1.get('qq_enabled') and not listening(l1['napcat_http']):
            if not startup.get('napcat_autostart', False):
                raise RuntimeError('NapCat is offline and startup.napcat_autostart is disabled.')
            if os.name != 'nt':
                raise RuntimeError('NapCat one-click startup requires Windows.')
            subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                            str(config.root / 'scripts/start_napcat.ps1'), '-Background', '-NoWatch'],
                           cwd=config.root, check=True)
            print('[LOGIN] Waiting for NapCat. Complete QQ login in its existing login interface if needed.', flush=True)
            deadline = time.monotonic() + startup.get('adapter_wait_seconds', 120)
            while not listening(l1['napcat_http']):
                if time.monotonic() >= deadline:
                    raise RuntimeError('NapCat did not expose its API before the login timeout. Claw was not started.')
                time.sleep(1)
        return owned_weflow
    except BaseException:
        if owned_weflow:
            owned_weflow.stop()
        raise


def main():
    os.chdir(ROOT)
    config = ClawConfig.load()
    from src.claw.observability import configure_logging
    configure_logging(config, filename="launcher.log")
    from src.A_memorix.core.runtime.runtime_writer_lock import RuntimeWriterLock
    lock = RuntimeWriterLock(config.path('data/claw/launcher.lock'))
    weflow = None
    child = None
    locked = False
    try:
        lock.acquire()
        locked = True
        check_exclusion(config)
        import shutil
        if shutil.disk_usage(config.path(config.values['state_db']).parent).free < config.section('audit').get('minimum_free_bytes', 64*1024*1024):
            raise RuntimeError('State database drive has insufficient free space. Review the cleanup inventory first.')
        l1 = config.section('l1')
        print('[L1] WeChat=' + ('enabled' if l1.get('wechat_enabled') else 'disabled')
              + ' QQ/NapCat=' + ('enabled' if l1.get('qq_enabled') else 'disabled'), flush=True)
        weflow = prepare_adapters(config)
        print('[START] Claw will run its full preflight before opening any sender. Ctrl+C stops the runtime.', flush=True)
        child = subprocess.Popen([sys.executable, '-u', str(ROOT / 'claw_main.py')], cwd=ROOT)
        try:
            return child.wait()
        except KeyboardInterrupt:
            # Console Ctrl+C is delivered to the child too. Allow its cleanup to finish.
            try:
                return child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                print('[WARN] Runtime cleanup is still active. Review its terminal and process before restarting.', flush=True)
                return 130
    except Exception as exc:
        import logging
        logging.error('Claw launch blocked %s', exc)
        return 2
    finally:
        # A still-running runtime keeps its adapter. Never kill externally owned services.
        if weflow and (child is None or child.poll() is not None):
            weflow.stop()
        if locked:
            lock.release()


if __name__ == '__main__':
    raise SystemExit(main())
