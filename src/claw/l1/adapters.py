from __future__ import annotations

import asyncio
import copy
import json
import logging
import threading
import time
import tomllib
from dataclasses import asdict
from urllib.parse import urlencode

import aiohttp

from .normalize import normalize_napcat, normalize_weflow, protocol_bool
from ..contracts import Attachment, ChatMessage, json_text, stable_id

logger = logging.getLogger(__name__)


def message_from_body(body):
    value = json.loads(body) if isinstance(body, str) else dict(body)
    value['attachments'] = tuple(Attachment(**x) for x in value.get('attachments', []))
    return ChatMessage(**value)


def resolve_wechat_route(body, stream_id, targets):
    """Resolve only an unambiguous current session. No desktop actions."""
    sessions = body.get('sessions', [])
    if body.get('success') is not True or not isinstance(sessions, list):
        raise ValueError('WeFlow session catalog unavailable')
    if len(sessions) >= 10000 or body.get('count', len(sessions)) >= 10000:
        raise ValueError('WeFlow session catalog may be truncated')
    session_id = stream_id.removeprefix('wechat:')
    matches = [x for x in sessions if x.get('username') == session_id]
    if len(matches) != 1:
        raise ValueError('WeChat destination session is missing or ambiguous')
    target = str(matches[0].get('displayName') or '').strip()
    if not target or sum(str(x.get('displayName') or '').strip() == target for x in sessions) != 1:
        raise ValueError('WeChat destination display name is missing or ambiguous')
    if target not in targets and session_id not in targets:
        raise ValueError('WeChat destination no longer allowed')
    return target, session_id


def validate_wechat_allowlist(body, targets):
    """Check active routes. Historical names without a session cannot authorize a send."""
    if body.get('success') is not True or not isinstance(body.get('sessions'), list):
        raise ValueError('WeFlow session catalog unavailable')
    if len(body['sessions']) >= 10000 or body.get('count', len(body['sessions'])) >= 10000:
        raise ValueError('WeFlow session catalog may be truncated')
    resolved, inactive = set(), 0
    for configured in targets:
        matches = [x for x in body['sessions']
                   if configured in {x.get('username'), x.get('displayName')}]
        if not matches:
            inactive += 1
            continue
        if len(matches) != 1:
            raise ValueError('Configured WeChat destination is ambiguous')
        _, session_id = resolve_wechat_route(body, 'wechat:' + matches[0]['username'], targets)
        resolved.add(session_id)
    if not resolved:
        raise ValueError('No configured WeChat destination has an active session')
    return {'destinations': len(resolved), 'inactive_entries': inactive}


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
        if platform not in {'wechat', 'qq'} or not self.config.section('l1').get(platform + '_enabled'):
            self.store.audit('l1_platform_disabled', {'platform': platform, 'direction': 'inbound'})
            return
        if platform == 'wechat':
            if raw.get('event', 'message.new') != 'message.new':
                self.store.audit('l1_event_ignored', {'platform': 'wechat', 'event': str(raw.get('event'))[:40]})
                return
            if not (raw.get('sessionId') or raw.get('groupId')):
                self.store.audit('l1_identity_rejected', {'reason': 'missing_session'})
                return
            try:
                message = normalize_weflow(raw, self.self_ids)
            except (ValueError, TypeError):
                self.store.audit('l1_identity_rejected', {'reason': 'invalid_payload'})
                return
            target = str(raw.get('groupName') or raw.get('sessionId') or raw.get('groupId') or '')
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
            self.store.audit('l1_identity_rejected', {'reason': 'missing_author', 'platform': platform})
            return
        if platform == 'wechat':
            self.store.audit('l1_identity', {'stream_id': message.stream_id, 'message_id': message.message_id,
                'is_self': message.is_self_message, 'direction_explicit': protocol_bool(raw.get('isSend')) is not None,
                'direction': protocol_bool(raw.get('isSend')),
                'identity_basis': ('weflow_is_send' if protocol_bool(raw.get('isSend')) is True
                                   else 'configured_id' if message.is_self_message else 'peer_sender'),
                'has_quote': bool(message.quote_message_id or message.quote_text)})
        if message.timestamp > time.time() + 60:
            self.store.audit('l1_identity_rejected', {'reason': 'future_timestamp', 'platform': platform})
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
            # Preserve sender settings and their historical nested/root precedence.
            # The server owns idle restoration on the serialized UI queue.
            sender_config = copy.deepcopy(self.config.local)
            self.hook_thread = threading.Thread(target=run_server, kwargs={
                'host': settings['send_host'], 'port': settings['send_port'], 'config': sender_config,
                'ready_event': ready, 'startup_state': startup}, name='claw.send-queue', daemon=True)
            self.hook_thread.start()
            if not await asyncio.to_thread(ready.wait, 10) or not startup.get('bound'):
                raise RuntimeError('Claw could not exclusively bind the L1 sender port')
            self.jobs.append(asyncio.create_task(self._wechat(), name='claw.weflow'))
        if settings.get('qq_enabled'):
            self.jobs.append(asyncio.create_task(self._qq(), name='claw.napcat'))

    async def wechat_route(self, stream_id):
        """Bind a WCDB session ID to a unique current UI search name before sending."""
        settings = self.config.section('l1')
        token = self.config.local.get('weflow', {}).get('apiToken') or self.config.local.get('token', '')
        url = settings['weflow_base'].rstrip('/') + '/api/v1/sessions'
        async with self.session.get(url, params={'limit': 10000},
                headers={'Authorization': 'Bearer ' + token},
                timeout=aiohttp.ClientTimeout(total=10)) as response:
            response.raise_for_status()
            body = await response.json()
        return resolve_wechat_route(body, stream_id, self.targets)

    async def send(self, stream_id, text, send_id):
        if self.session is None:
            raise RuntimeError('L1 adapter not started')
        rows = self.store.rows('SELECT * FROM routes WHERE stream_id=?', (stream_id,))
        if not rows:
            raise ValueError('no verified inbound route for social destination')
        route = rows[0]
        platform = route['platform']
        if platform not in {'wechat', 'qq'} or not self.config.section('l1').get(platform + '_enabled'):
            self.store.audit('l1_platform_disabled', {'platform': platform, 'direction': 'outbound'})
            raise ValueError('social destination platform is disabled')
        if platform == 'wechat':
            settings = self.config.section('l1')
            url = f"http://{settings['send_host']}:{settings['send_port']}/wxSend"
            try:
                target, recipient = await self.wechat_route(stream_id)
            except Exception as exc:
                self.store.audit('l1_route_rejected', {'stream_id': stream_id, 'error_type': type(exc).__name__})
                raise
            payload = {'target': target, 'group_id': recipient, 'recipient_id': recipient,
                       'content': text, 'request_id': send_id, 'preserve_text': True}
            self.store.audit('l1_route_verified', {'stream_id': stream_id, 'unique_session_name': True,
                                                  'desktop_target_verified': False})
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
