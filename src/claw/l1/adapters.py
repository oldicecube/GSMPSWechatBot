from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import tomllib
from dataclasses import asdict
from urllib.parse import urlencode

import aiohttp

from .normalize import normalize_napcat, normalize_weflow
from ..contracts import Attachment, ChatMessage, json_text, stable_id

logger = logging.getLogger(__name__)


def message_from_body(body):
    value = json.loads(body) if isinstance(body, str) else dict(body)
    value['attachments'] = tuple(Attachment(**x) for x in value.get('attachments', []))
    return ChatMessage(**value)


class L1Adapters:
    def __init__(self, config, store, on_message):
        self.config, self.store, self.on_message = config, store, on_message
        self.self_ids = config.identities()
        self.session = None
        self.jobs = []
        self.hook_thread = None
        self.weflow = None
        self.targets = set(config.section('l1').get('wechat_targets', []))
        self.qq_groups = set(str(x) for x in config.section('l1').get('qq_groups', []))
        self.qq_token = ''
        if config.section('l1').get('inherit_allowlist'):
            self.targets.update(config.local.get('target_group', []))
            policy = config.root / 'config/adapter_policy.toml'
            if policy.exists():
                for adapter in tomllib.loads(policy.read_text(encoding='utf-8')).get('adapters', []):
                    if adapter.get('platform') == 'qq':
                        self.qq_groups.update(str(x) for x in adapter.get('group', {}).get('allow_ids', []))
        adapter_cfg = config.root / 'plugins/MaiBot-SnowLuma-Adapter/config.toml'
        if adapter_cfg.exists():
            self.qq_token = tomllib.loads(adapter_cfg.read_text(encoding='utf-8')).get('client', {}).get('token', '')
        with store.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS routes(stream_id TEXT PRIMARY KEY,target TEXT NOT NULL,platform TEXT NOT NULL)')

    def quote_lookup(self, message_id, stream_id):
        rows = self.store.rows('SELECT body FROM messages WHERE stream_id=?', (stream_id,))
        for row in reversed(rows):
            message = message_from_body(row['body'])
            if message.message_id == message_id:
                return message
        return None

    async def ingest(self, raw, platform):
        if platform == 'wechat':
            message = normalize_weflow(raw, self.self_ids)
            target = str(raw.get('groupName') or raw.get('sessionId') or '')
            if target not in self.targets and message.stream_id.removeprefix('wechat:') not in self.targets:
                return
            try:
                if int(raw.get('localType') or 0) in {10000, 10002}:
                    return
            except (ValueError, TypeError):
                return
        else:
            if str(raw.get('group_id', '')) not in self.qq_groups:
                return
            message = normalize_napcat(raw, self.self_ids, self.quote_lookup)
            target = str(raw['group_id'])
        if not message.sender or not message.stream_id:
            return
        if time.time() - message.timestamp > self.config.section('l1').get('max_event_age_seconds', 180):
            self.store.audit('stale_inbound', {'stream_id': message.stream_id})
            return
        with self.store.transaction() as db:
            db.execute('INSERT OR REPLACE INTO routes VALUES(?,?,?)', (message.stream_id, target, platform))
        await self.on_message(message)

    async def _wechat(self):
        base = self.config.section('l1')['weflow_base'].rstrip('/')
        token = self.config.local.get('weflow', {}).get('apiToken') or self.config.local.get('token', '')
        while True:
            try:
                async with self.session.get(base + '/api/v1/push/messages', headers={'Authorization': 'Bearer ' + token, 'Accept': 'text/event-stream'},
                                            timeout=aiohttp.ClientTimeout(total=None, sock_read=90)) as response:
                    response.raise_for_status()
                    async for raw in response.content:
                        line = raw.decode('utf-8', errors='replace').strip()
                        if line.startswith('data:'):
                            value = json.loads(line[5:])
                            if isinstance(value, dict):
                                await self.ingest(value, 'wechat')
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.store.audit('l1_disconnect', {'platform': 'wechat', 'error_type': type(exc).__name__})
                await asyncio.sleep(5)

    async def _qq(self):
        headers = {'Authorization': 'Bearer ' + self.qq_token} if self.qq_token else {}
        while True:
            try:
                async with self.session.ws_connect(self.config.section('l1')['napcat_ws'], headers=headers,
                                                   heartbeat=30) as websocket:
                    async for item in websocket:
                        if item.type != aiohttp.WSMsgType.TEXT:
                            continue
                        value = json.loads(item.data)
                        if value.get('post_type') == 'message':
                            await self.ingest(value, 'qq')
                        elif value.get('post_type') == 'meta_event' and value.get('self_id'):
                            self.self_ids.add(str(value['self_id']))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.store.audit('l1_disconnect', {'platform': 'qq', 'error_type': type(exc).__name__})
                await asyncio.sleep(5)

    async def start(self):
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120))
        settings = self.config.section('l1')
        if settings.get('wechat_enabled'):
            from core.wechat_sender.wechat_hook_server import run_server
            ready, startup = threading.Event(), {}
            sender_config = {**self.config.local, 'auto_restore_idle': False,
                             'wechat_sender': {'auto_restore_idle': False}}
            self.hook_thread = threading.Thread(target=run_server, kwargs={
                'host': settings['send_host'], 'port': settings['send_port'], 'config': sender_config,
                'ready_event': ready, 'startup_state': startup}, name='claw.send-queue', daemon=True)
            self.hook_thread.start()
            if not await asyncio.to_thread(ready.wait, 10) or not startup.get('bound'):
                raise RuntimeError('Claw could not exclusively bind the L1 sender port')
            self.jobs.append(asyncio.create_task(self._wechat(), name='claw.weflow'))
        if settings.get('qq_enabled'):
            self.jobs.append(asyncio.create_task(self._qq(), name='claw.napcat'))

    async def send(self, stream_id, text, send_id):
        if self.session is None:
            raise RuntimeError('L1 adapter not started')
        rows = self.store.rows('SELECT * FROM routes WHERE stream_id=?', (stream_id,))
        if not rows:
            raise ValueError('no verified inbound route for social destination')
        route = rows[0]
        if route['platform'] == 'wechat':
            settings = self.config.section('l1')
            url = f"http://{settings['send_host']}:{settings['send_port']}/wxSend"
            payload = {'target': route['target'], 'content': text, 'request_id': send_id,
                       'preserve_text': True}
            async with self.session.post(url, json=payload) as response:
                response.raise_for_status()
                result = await response.json()
                if result.get('status') not in (None, 'success') or result.get('ok') is False:
                    raise RuntimeError('WeChat send rejected')
                return result
        headers = {'Authorization': 'Bearer ' + self.qq_token} if self.qq_token else {}
        async with self.session.post(self.config.section('l1')['napcat_http'] + '/send_group_msg',
            headers=headers, json={'group_id': int(route['target']), 'message': [{'type': 'text', 'data': {'text': text}}]}) as response:
            response.raise_for_status()
            result = await response.json()
            if result.get('status') != 'ok' or result.get('retcode') != 0:
                raise RuntimeError('NapCat send rejected')
            return result

    async def close(self):
        for job in self.jobs:
            job.cancel()
        await asyncio.gather(*self.jobs, return_exceptions=True)
        if self.session:
            await self.session.close()
        if self.hook_thread:
            from core.wechat_sender.wechat_hook_server import shutdown_server
            await asyncio.to_thread(shutdown_server)
            await asyncio.to_thread(self.hook_thread.join, 5)
