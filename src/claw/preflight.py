from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import shutil
import socket
import tempfile
from urllib.parse import urlparse

import httpx

from .config import ClawConfig
from .core.state_store import StateStore
from .llm import ModelGateway
from .memory.memory_gateway import MemoryGateway, AMemorixBackend
from .l1.adapters import L1Adapters, validate_wechat_allowlist
from .runtime_support import old_runtime_processes, port_available
from .workers.workspace import prepare_workspace


async def probe_qq_websocket(url, token):
    """Validate the configured receive channel without consuming message frames."""
    import aiohttp
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    async with asyncio.timeout(8):
        async with aiohttp.ClientSession(trust_env=False) as client:
            async with client.ws_connect(url, headers=headers) as websocket:
                return not websocket.closed


async def preflight(config):
    checks = []
    def add(name, ok, detail='', blocked=False):
        checks.append({'check': name, 'status': 'PASS' if ok else ('BLOCKED' if blocked else 'FAIL'), 'detail': detail})
    store = models = memory = None
    try:
        config.validate()
        add('configuration', True, 'Claw v2 independent configuration loaded')
        text = config.path(config.values['self_file']).read_text(encoding='utf-8')
        add('SELF.md', bool(text.strip()), 'personality file readable')
        state_path = config.path(config.values['state_db'])
        state_path.parent.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(state_path.parent).free
        minimum = config.section('audit').get('minimum_free_bytes', 64*1024*1024)
        add('state_disk_space', free >= minimum, f'{free // (1024*1024)} MiB free, minimum {minimum // (1024*1024)} MiB')
        if free < minimum:
            return {'ready': False, 'checks': checks, 'safety': 'No L1 sender started. Insufficient database disk space.'}
        if free < config.section('audit').get('warning_free_bytes', 512*1024*1024):
            import logging
            logging.warning('State database drive has limited free space, %s MiB. Review the cleanup inventory.', free // (1024*1024))
        store = StateStore(state_path)
        store.audit_origin = 'preflight'
        add('SQLite', store.rows('PRAGMA integrity_check')[0]['integrity_check'] == 'ok', 'independent schema v2')
        prepare_workspace(config.workspace)
        for directory in ('chrome-profile', 'notes', 'projects', 'jobs', 'evidence'):
            target = config.workspace / directory
            with tempfile.TemporaryFile(dir=target) as file:
                file.write(b'claw permission probe')
        add('persistent_workspace', True, str(config.workspace))
        chrome = config.path(config.section('computer')['chrome_executable'])
        add('Chrome', chrome.is_file(), 'dedicated profile, browser is not launched')
        add('Playwright', importlib.util.find_spec('playwright') is not None)
        settings = config.section('codex')
        command = shutil.which(settings['command'])
        paths = [config.path(x) for x in settings.get('args', []) if x.endswith(('.js', '.mjs', '.cjs', '.exe'))]
        add('ACP_adapter', bool(command and paths and all(x.is_file() for x in paths)), 'installed executable and entrypoint')
        from .workers.acp_environment import provider_settings, acp_environment
        _, auth = provider_settings()
        add('ACP_auth', auth, 'credential presence from local selected provider, no engineering turn')
        if command and paths and all(x.is_file() for x in paths):
            from src.agent.acp import ACPConnection
            async def ignore_update(value):
                pass
            connection = ACPConnection(ignore_update)
            try:
                await connection.start(command, [str(config.path(x)) if x.endswith('.js') else x for x in settings['args']],
                                       str(config.workspace), acp_environment(config))
                hello = await connection.request('initialize', {'protocolVersion':1,
                    'clientInfo':{'name':'claw-preflight','version':'2'}, 'clientCapabilities':{}}, 25)
                add('ACP_handshake', hello.get('protocolVersion') == 1, 'ACP initialize')
                session = await connection.request('session/new', {'cwd':str(config.workspace/'projects'), 'mcpServers':[]}, 30)
                add('ACP_session', bool(session.get('sessionId')), 'empty engineering session, no prompt or job executed')
            except Exception as exc:
                add('ACP_handshake', False, type(exc).__name__)
            finally:
                await connection.close(5)
        models = ModelGateway(config, store.audit)
        memory = MemoryGateway(models, AMemorixBackend(config.path(config.section('memory')['backend_dir']),
            config.section('memory')['embedding_dimension']), store, config.section('memory')['embedding_dimension'])
        try:
            await memory.start()
            add('Embedding_A_memorix', True, 'real API probe and native dedicated vector store')
        except Exception as exc:
            add('Embedding_A_memorix', False, type(exc).__name__ + ' memory writes are blocked')
        from .core.arbiter import ARBITER_RULES
        from .style.maibot_renderer import MaiBotRenderer
        from .contracts import SocialIntent, json_text
        try:
            result = await models.complete('decision', [{'role':'system','content':ARBITER_RULES},
                {'role':'user','content':json_text({'source':'preflight', 'stimulus':{},
                 'recent_chat':[], 'verified_tasks':[], 'active_tasks':[],
                 'instruction':'This is a synthetic health probe. No tools or messages will run. Choose silence.'})}],
                json_mode=True, max_tokens=1024)
            add('LLM_decision', isinstance(result, dict) and result.get('action') in
                {'silence','speak','experiment','rest','refuse'}, 'real Arbiter JSON contract, synthetic input')
        except Exception as exc:
            add('LLM_decision', False, type(exc).__name__)
        try:
            renderer = MaiBotRenderer(models, store, config.path(config.values['self_file']).read_text(encoding='utf-8'),
                                      config.section('style').get('max_optional_expressions', 2), identity=config.trusted_identity())
            text = await renderer.render(SocialIntent('offline:preflight', '平静', ('对一个日常小现象保持好奇',)))
            add('LLM_renderer', isinstance(text, str), 'real renderer JSON and grounding checks, output never sent')
        except Exception as exc:
            add('LLM_renderer', False, type(exc).__name__)
        expression_source = config.path(config.section('style')['expressions_source'])
        legacy_paths = {config.path('data/MaiBot.db'), config.path('data/llm_learning.sqlite3')}
        memory_root = config.path(config.section('memory')['backend_dir'])
        isolated = expression_source not in legacy_paths and memory_root == config.path('data/a-memorix/claw-v2')
        add('legacy_data_isolation', isolated, 'dedicated memory namespace and expression source')
        adapters = L1Adapters(config, store, None)
        add('self_identity', bool(adapters.self_ids), 'configured bot identities present')
        async with httpx.AsyncClient(timeout=8, trust_env=False, follow_redirects=False) as client:
            for platform, enabled, url, allowlist in (
                ('wechat', config.section('l1')['wechat_enabled'], config.section('l1')['weflow_base'], adapters.targets),
                ('qq', config.section('l1')['qq_enabled'], config.section('l1')['napcat_http'], adapters.qq_groups)):
                if not enabled:
                    add('L1_' + platform, True, 'disabled by configuration')
                    continue
                add('L1_allowlist_' + platform, bool(allowlist), 'allowlist checked, identifiers redacted')
                try:
                    if platform == 'qq':
                        headers = {'Authorization':'Bearer ' + adapters.qq_token} if adapters.qq_token else {}
                        response = await client.post(url.rstrip('/') + '/get_status', headers=headers, json={})
                        response.raise_for_status()
                        body = response.json()
                        ok = body.get('status') == 'ok' and body.get('data',{}).get('online', False)
                    else:
                        token = config.local.get('weflow', {}).get('apiToken') or config.local.get('token', '')
                        async with client.stream('GET', url.rstrip('/') + '/api/v1/push/messages',
                                headers={'Authorization':'Bearer ' + token, 'Accept':'text/event-stream'}) as response:
                            response.raise_for_status()
                            ok = 'text/event-stream' in response.headers.get('content-type', '')
                            # Validate authenticated headers only. Do not consume incoming messages.
                        response = await client.get(url.rstrip('/') + '/api/v1/sessions', params={'limit': 10000},
                            headers={'Authorization': 'Bearer ' + token})
                        response.raise_for_status()
                        try:
                            routes = validate_wechat_allowlist(response.json(), adapters.targets)
                            add('L1_wechat_routes', True,
                                f"{routes['destinations']} active destinations uniquely mapped, "
                                f"{routes['inactive_entries']} historical allowlist entries without a session, "
                                'each send requires fresh validation, no desktop action')
                        except ValueError as exc:
                            add('L1_wechat_routes', False, str(exc))
                    add('L1_' + platform, ok, 'read-only status probe' if platform == 'qq' else 'authenticated SSE headers, no messages consumed')
                except Exception as exc:
                    add('L1_' + platform, False, type(exc).__name__)
        if config.section('l1').get('qq_enabled'):
            try:
                ok = await probe_qq_websocket(config.section('l1')['napcat_ws'], adapters.qq_token)
                add('L1_qq_websocket', ok, 'authenticated WebSocket handshake, no messages consumed')
            except Exception as exc:
                add('L1_qq_websocket', False, type(exc).__name__)
        conflicts = old_runtime_processes(config.root)
        add('runtime_exclusion', not conflicts, json.dumps(conflicts), blocked=True)
        l1 = config.section('l1')
        add('sender_port', not l1['wechat_enabled'] or port_available(l1['send_host'], l1['send_port']),
            'sender bind availability, no sender started', blocked=True)
        add('CDP_port', port_available('127.0.0.1', config.section('computer')['cdp_port']), 'dedicated Chrome CDP port')
    except Exception as exc:
        add('preflight_internal', False, type(exc).__name__ + ' ' + str(exc)[:160])
    finally:
        if memory:
            memory.close()
        if models:
            await models.close()
        if store:
            store.close()
    return {'ready': all(x['status'] == 'PASS' for x in checks), 'checks': checks,
            'safety': 'No chat messages, desktop operations, browser launches, or coding jobs performed.'}
