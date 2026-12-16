"""Independent Claw production entrypoint. Legacy main.py remains a cold backup."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path

from src.claw.config import ClawConfig
from src.claw.runtime_support import old_runtime_processes, port_available

ROOT = Path(__file__).resolve().parent


async def execute(args):
    config = ClawConfig.load(args.config, ROOT)
    from src.claw.observability import configure_logging, save_preflight
    configure_logging(config)
    if args.preflight:
        from src.claw.preflight import preflight
        result = await preflight(config)
        save_preflight(config, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result['ready'] else 2
    if args.simulate:
        from src.claw.simulation import simulate
        result = await simulate(config)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    conflicts = old_runtime_processes(ROOT)
    if conflicts:
        raise RuntimeError('Another bot runtime owns this repository ' + json.dumps(conflicts))
    settings = config.section('l1')
    if settings['wechat_enabled'] and not port_available(settings['send_host'], settings['send_port']):
        raise RuntimeError('WeChat sender port is occupied')
    from src.claw.preflight import preflight
    health = await preflight(config)
    save_preflight(config, health)
    if not health['ready']:
        print(json.dumps(health, ensure_ascii=False, indent=2))
        raise RuntimeError('Production preflight failed. No L1 sender was started.')
    logging.info('Production preflight passed. Starting the independent Claw runtime.')
    from src.A_memorix.core.runtime.runtime_writer_lock import RuntimeWriterLock
    lock = RuntimeWriterLock(config.path('data/claw/runtime.lock'))
    lock.acquire()
    try:
        from src.claw.runtime import ClawRuntime
        runtime = ClawRuntime(config)
        await runtime.run()
    finally:
        lock.release()
    return 0


def main():
    parser = argparse.ArgumentParser(description='Claw v2 independent runtime')
    parser.add_argument('--config', default='config/claw_config.toml')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--preflight', action='store_true', help='connectivity and isolated storage probes, no L1 send')
    modes.add_argument('--simulate', action='store_true', help='offline isolated replay, no live transport')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    try:
        return asyncio.run(execute(args))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        logging.error('Claw startup blocked %s', exc)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
