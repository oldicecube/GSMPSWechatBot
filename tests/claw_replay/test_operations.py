"""Offline operations regressions. Never start a live transport or adapter."""
import asyncio
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import time

import httpx
import pytest

from src.claw.config import ClawConfig
from src.claw.contracts import ChatMessage, json_text
from src.claw.core.state_store import StateStore
from src.claw.llm import ModelGateway
from src.claw.style.maibot_renderer import MaiBotRenderer

ROOT = Path(__file__).resolve().parents[2]


def test_launcher_conflict_cannot_start_adapters(tmp_path, monkeypatch):
    from scripts import claw_launch
    config = ClawConfig.load(root=ROOT)
    values = copy.deepcopy(config.values)
    values['state_db'] = str(tmp_path / 'state.db')
    config = ClawConfig(tmp_path, values, {})
    monkeypatch.setattr(claw_launch.ClawConfig, 'load', lambda: config)
    monkeypatch.setattr(claw_launch, 'old_runtime_processes', lambda root: [{'pid': 123, 'entrypoint': 'main.py'}])
    monkeypatch.setattr('src.claw.observability.configure_logging', lambda config, **kwargs: None)
    monkeypatch.setattr(claw_launch.os, 'chdir', lambda path: None)
    def forbidden(*args, **kwargs):
        pytest.fail('conflicting launch must not prepare adapters or launch subprocesses')
    monkeypatch.setattr(claw_launch, 'prepare_adapters', forbidden)
    monkeypatch.setattr(claw_launch.subprocess, 'Popen', forbidden)
    assert claw_launch.main() == 2


def test_launcher_reuses_online_adapters(monkeypatch):
    from scripts import claw_launch
    monkeypatch.setattr(claw_launch, 'listening', lambda url: True)
    monkeypatch.setattr(claw_launch.subprocess, 'run', lambda *a, **k: pytest.fail('online NapCat must be reused'))
    assert claw_launch.prepare_adapters(ClawConfig.load(root=ROOT)) is None


def test_disabled_platforms_cannot_ingest_or_send(tmp_path):
    async def run():
        values = copy.deepcopy(ClawConfig.load(root=ROOT).values)
        values['state_db'] = str(tmp_path / 'state.db')
        values['l1'].update(wechat_enabled=False, qq_enabled=False)
        config = ClawConfig(ROOT, values, {})
        store = StateStore(config.path(values['state_db']))
        async def forbidden(message):
            pytest.fail('disabled platform must not deliver an inbound event')
        from src.claw.l1.adapters import L1Adapters
        adapter = L1Adapters(config, store, forbidden)
        with store.transaction() as db:
            db.executemany('INSERT INTO routes VALUES(?,?,?)', [
                ('wechat:fixture', 'Fixture', 'wechat'), ('qq:group:12345', '12345', 'qq')])
        adapter.session = object()
        try:
            await adapter.ingest({'sessionId':'Fixture','groupName':'Fixture','senderWxid':'peer',
                                  'content':'synthetic'}, 'wechat')
            await adapter.ingest({'group_id':12345}, 'qq')
            for stream in ('wechat:fixture', 'qq:group:12345'):
                with pytest.raises(ValueError, match='platform is disabled'):
                    await adapter.send(stream, 'synthetic', 'synthetic-send')
            assert len(store.rows("SELECT * FROM audit WHERE kind='l1_platform_disabled'")) == 4
        finally:
            adapter.session = None
            await adapter.close()
            store.close()
    asyncio.run(run())


def test_wechat_only_launcher_never_starts_napcat(monkeypatch):
    from scripts import claw_launch
    config = ClawConfig.load(root=ROOT)
    assert config.section('l1')['wechat_enabled'] is True
    assert config.section('l1')['qq_enabled'] is False
    assert config.section('startup')['napcat_autostart'] is False
    checked = []
    def listening(url):
        checked.append(url)
        return True
    monkeypatch.setattr(claw_launch, 'listening', listening)
    monkeypatch.setattr(claw_launch.subprocess, 'run',
                        lambda *args, **kwargs: pytest.fail('disabled NapCat must not start'))
    assert claw_launch.prepare_adapters(config) is None
    assert checked == [config.section('l1')['weflow_base']]


def test_missing_expression_source_purges_cached_legacy(tmp_path):
    store = StateStore(tmp_path / 'state.db')
    try:
        with store.transaction() as db:
            db.execute("INSERT INTO expressions VALUES(1,'old condition','old phrase')")
        renderer = MaiBotRenderer(None, store, '')
        assert renderer.import_expressions(tmp_path / 'absent.sqlite3') == 0
        assert not store.rows('SELECT * FROM expressions')
        source = tmp_path / 'expressions.sqlite3'
        with sqlite3.connect(source) as db:
            db.execute('CREATE TABLE expressions(id,situation,style,checked)')
            db.executemany('INSERT INTO expressions VALUES(?,?,?,?)', [
                (1,'群聊接梗或复读该短语','hard phrase',1),
                (2,'具体波形讨论','legacy',1),
                (3,'具体波形讨论','unchecked',0),
                (4,'看到意外的波形结果','有点意思',1),
                (5,None,'missing condition',1)])
        assert renderer.import_expressions(source) == 1
        assert store.rows('SELECT * FROM expressions')[0]['source_id'] == 4
    finally:
        store.close()


def test_prompt_capture_correlation_truncation_and_optout():
    async def run(capture):
        config = ClawConfig.load(root=ROOT)
        values = copy.deepcopy(config.values)
        values['audit'].update(capture_prompts=capture, max_capture_chars=1024)
        events = []
        gateway = ModelGateway(ClawConfig(config.root, values, {}), lambda k,b: events.append((k,b)))
        await gateway.client.aclose()
        gateway.client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200,json={'choices':[{'message':{'content':'{"ok":true}'}}]})))
        messages = [{'role':'user','content':'private-' * 500}]
        try:
            await gateway.complete('decision', messages, json_mode=True)
        finally:
            await gateway.close()
        first = events[0][1]
        assert events[0][0] == 'llm_input'
        assert first['request_id'] == events[-1][1]['request_id']
        assert first['sha256'] == hashlib.sha256(json_text(messages).encode()).hexdigest()
        if capture:
            assert len(first['prompt']) == 1024 and first['truncated']
        else:
            assert 'prompt' not in first
    asyncio.run(run(True))
    asyncio.run(run(False))


def test_weekly_report_excludes_preflight_and_private_prompt(tmp_path):
    from scripts.claw_weekly_audit import audit_report
    store = StateStore(tmp_path / 'state.db')
    try:
        store.audit_origin = 'preflight'
        store.audit('decision', {'action':'silence'})
        store.audit_origin = 'runtime'
        store.audit('decision', {'action':'speak', 'stream_id':'wechat:123456789', 'signal_id':'private-id'})
        store.audit('llm_input', {'prompt':'NEVER PRINT PRIVATE PROMPT'})
        with store.transaction() as db:
            db.execute('INSERT INTO audit(at,kind,body) VALUES(?,?,?)', (time.time()-20, 'llm_request', '{"ok":false}'))
        text = audit_report(store.path)
        assert 'NEVER PRINT PRIVATE PROMPT' not in text
        assert '123456789' not in text
        assert 'private-id' not in text
        assert '0.0%' in text
        assert '已排除 1 条' in text
        assert '另有 1 条' in text
        assert '模型请求失败 0 次' in text
    finally:
        store.close()


def test_memory_write_audit_is_idempotent(tmp_path):
    from src.claw.memory.memory_gateway import MemoryGateway
    class Models:
        async def embed(self, text):
            return [1.0,0.0]
    class Backend:
        calls = 0
        def put(self, *args):
            self.calls += 1
            return 'digest'
    async def run():
        store = StateStore(tmp_path / 'state.db')
        backend = Backend()
        memory = MemoryGateway(Models(), backend, store, 2)
        record = {'source_type':'chat_event','is_self_message':True,'text':'synthetic',
                  'stream_id':'wechat:fixture','evidence_ids':['message-id']}
        try:
            assert await memory.write(record, 'fixture-write') == 'digest'
            assert await memory.write(record, 'fixture-write') == 'digest'
            assert backend.calls == 1
            events = store.rows("SELECT * FROM audit WHERE kind='memory_written'")
            assert len(events) == 1
            assert json.loads(events[0]['body'])['stream_id'] == 'wechat:fixture'
        finally:
            store.close()
    asyncio.run(run())


def test_one_click_always_selects_claw_even_with_legacy_environment(tmp_path, monkeypatch):
    from scripts import claw_launch
    values = copy.deepcopy(ClawConfig.load(root=ROOT).values)
    values['state_db'] = str(tmp_path / 'state.db')
    config = ClawConfig(tmp_path, values, {})
    monkeypatch.setattr(claw_launch.ClawConfig, 'load', lambda: config)
    monkeypatch.setattr(claw_launch, 'old_runtime_processes', lambda root: [])
    monkeypatch.setattr(claw_launch, 'port_available', lambda *args: True)
    monkeypatch.setattr('src.claw.observability.configure_logging', lambda config, **kwargs: None)
    monkeypatch.setattr(claw_launch.os, 'chdir', lambda path: None)
    monkeypatch.setenv('WECHATBOT_RUNTIME', 'legacy')
    prepared = []
    monkeypatch.setattr(claw_launch, 'prepare_adapters', lambda config: prepared.append(True))
    commands = []
    class Child:
        def wait(self, **kwargs):
            return 0
        def poll(self):
            return 0
    def launch(command, **kwargs):
        commands.append(command)
        return Child()
    monkeypatch.setattr(claw_launch.subprocess, 'Popen', launch)
    assert claw_launch.main() == 0
    assert prepared == [True]
    # A completed invocation must release the writer lock for the next start.
    assert claw_launch.main() == 0
    assert prepared == [True, True]
    assert len(commands) == 2
    assert Path(commands[0][-1]).name == 'claw_main.py'
    bat = (ROOT / 'start.bat').read_text(encoding='utf-8')
    assert 'python -u scripts\\claw_launch.py' in bat
    assert 'python -u main.py' not in bat


def test_qq_preflight_websocket_only_checks_handshake():
    from aiohttp import web
    from src.claw.preflight import probe_qq_websocket
    async def run():
        authenticated = []
        async def socket_handler(request):
            authenticated.append(request.headers.get('Authorization'))
            websocket = web.WebSocketResponse()
            await websocket.prepare(request)
            async for frame in websocket:
                pytest.fail('preflight must not send application frames')
            return websocket
        app = web.Application()
        app.router.add_get('/onebot', socket_handler)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        try:
            port = site._server.sockets[0].getsockname()[1]
            assert await probe_qq_websocket(f'ws://127.0.0.1:{port}/onebot', 'synthetic-token')
            assert authenticated == ['Bearer synthetic-token']
        finally:
            await runner.cleanup()
    asyncio.run(run())


def test_launcher_and_runtime_have_separate_log_files(tmp_path):
    import logging
    from logging.handlers import RotatingFileHandler
    from src.claw.observability import configure_logging
    config = ClawConfig(tmp_path, {"audit": {"log_max_bytes": 256, "log_backups": 1}}, {})
    root_logger = logging.getLogger()
    existing = list(root_logger.handlers)
    previous_level = root_logger.level
    try:
        configure_logging(config, filename="launcher.log")
        configure_logging(config)
        owned = [handler for handler in root_logger.handlers if handler not in existing]
        paths = {Path(handler.baseFilename).name for handler in owned if isinstance(handler, RotatingFileHandler)}
        assert paths == {"launcher.log", "runtime.log"}
        logging.getLogger(__name__).info("synthetic rotation probe %s", "x" * 512)
        assert (tmp_path / "logs/claw/runtime.log").exists()
        assert (tmp_path / "logs/claw/launcher.log").exists()
    finally:
        for handler in list(root_logger.handlers):
            if handler not in existing:
                root_logger.removeHandler(handler)
                handler.close()
        root_logger.setLevel(previous_level)

@pytest.mark.parametrize('exit_code', [0, 7])
@pytest.mark.skipif(__import__('os').name != 'nt', reason='Windows batch entrypoint')
def test_start_bat_executes_in_isolated_directory(tmp_path, exit_code):
    import os
    import shutil
    import subprocess
    import sys
    root = tmp_path / 'isolated folder with spaces'
    (root / 'scripts').mkdir(parents=True)
    (root / 'data/claw').mkdir(parents=True)
    shutil.copy2(ROOT / 'start.bat', root / 'start.bat')
    (root / 'scripts/claw_launch.py').write_text(
        'from pathlib import Path\nimport os\n'
        'Path("launched.txt").write_text(str(Path.cwd()) + "\\n" + os.environ["PYTHONUTF8"], encoding="utf-8")\n'
        f'raise SystemExit({exit_code})\n', encoding='utf-8')
    (root / 'scripts/claw_weekly_audit.py').write_text(
        'from pathlib import Path\nPath("audited.txt").write_text("synthetic", encoding="utf-8")\n', encoding='utf-8')
    (root / 'data/claw_state.db').touch()
    environment = os.environ.copy()
    environment.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    environment['PATH'] = str(Path(sys.executable).parent) + os.pathsep + environment['PATH']
    result = subprocess.run(['cmd.exe', '/d', '/c', str(root / 'start.bat')], cwd=tmp_path,
                            env=environment, input='\n', text=True, capture_output=True, timeout=30)
    assert result.returncode == exit_code, result.stdout + result.stderr
    assert (root / 'launched.txt').read_text(encoding='utf-8').splitlines() == [str(root), '1']
    assert (root / 'audited.txt').read_text(encoding='utf-8') == 'synthetic'
    assert f'Runtime exited with code {exit_code}' in result.stdout


def test_wechat_only_cold_adapter_preparation(monkeypatch):
    from scripts import claw_launch
    from core.weflow_headless import WeFlowCore
    config = ClawConfig.load(root=ROOT)
    checked, started = [], []
    def listening(url):
        checked.append(url)
        return False
    monkeypatch.setattr(claw_launch, 'listening', listening)
    monkeypatch.setattr(claw_launch.subprocess, 'run', lambda *a, **k: pytest.fail('NapCat must stay disabled'))
    monkeypatch.setattr(WeFlowCore, 'start', lambda self, **kwargs: started.append(self) or True)
    owned = claw_launch.prepare_adapters(config)
    assert checked == [config.section('l1')['weflow_base']]
    assert started == [owned]


@pytest.mark.parametrize('sender_settings', [
    {'current_wechat': 'idle-test', 'auto_restore_idle': True},
    {'current_wechat': 'idle-test', 'auto_restore_idle': False},
    {'current_wechat': 'idle-test', 'auto_restore_idle': False,
     'wechat_sender': {'auto_restore_idle': True, 'custom_setting': ['keep']}},
    {'current_wechat': 'idle-test', 'auto_restore_idle': True,
     'wechat_sender': {'auto_restore_idle': False, 'custom_setting': ['keep']}},
    {'wechat_sender': {'current_wx_account': 'idle-test', 'restore_idle_account': True}},
])
def test_adapter_starts_only_wechat_listener(tmp_path, monkeypatch, sender_settings):
    from core.wechat_sender import wechat_hook_server
    from src.claw.l1.adapters import L1Adapters
    async def run():
        store = StateStore(tmp_path / 'state.db')
        base = ClawConfig.load(root=ROOT)
        config = ClawConfig(base.root, base.values, copy.deepcopy(sender_settings))
        adapters = L1Adapters(config, store, None)
        started = asyncio.Event()
        received = []
        def fake_server(**kwargs):
            received.append(kwargs['config'])
            kwargs['startup_state']['bound'] = True
            kwargs['ready_event'].set()
        async def listener():
            started.set()
            await asyncio.Event().wait()
        async def forbidden():
            pytest.fail('QQ listener must never start')
        monkeypatch.setattr(wechat_hook_server, 'run_server', fake_server)
        monkeypatch.setattr(wechat_hook_server, 'shutdown_server', lambda: None)
        monkeypatch.setattr(adapters, '_wechat', listener)
        monkeypatch.setattr(adapters, '_qq', forbidden)
        try:
            await adapters.start()
            await asyncio.wait_for(started.wait(), 2)
            assert [job.get_name() for job in adapters.jobs] == ['claw.weflow']
            assert received == [sender_settings]
            assert received[0] is not config.local
            if 'wechat_sender' in config.local:
                assert received[0]['wechat_sender'] is not config.local['wechat_sender']
                received[0]['wechat_sender']['server_mutation'] = True
            assert config.local == sender_settings
        finally:
            await adapters.close()
            store.close()
    asyncio.run(run())


@pytest.mark.parametrize('embedding_available', [True, False])
def test_runtime_start_stop_and_embedding_startup_gate(tmp_path, monkeypatch, embedding_available):
    from src.claw.runtime import ClawRuntime
    from src.claw.simulation import OfflineModels, OfflineTransport, offline_config
    from src.claw.memory.memory_gateway import EmbeddingUnavailable
    async def run():
        config = offline_config(ClawConfig.load(root=ROOT), tmp_path)
        models = OfflineModels()
        models.fail_embedding = not embedding_available
        entered, scheduled = asyncio.Event(), asyncio.Event()
        closed = []
        class Transport(OfflineTransport):
            async def start(self):
                entered.set()
            async def close(self):
                closed.append(True)
        runtime = ClawRuntime(config, models=models, transport=Transport(), workers={})
        async def collect(interests):
            return []
        async def dreaming():
            scheduled.set()
        monkeypatch.setattr(runtime.grazer, 'collect', collect)
        monkeypatch.setattr(runtime.dreamer, 'run', dreaming)
        if embedding_available:
            task = asyncio.create_task(runtime.run())
            try:
                await asyncio.wait_for(entered.wait(), 10)
                await asyncio.wait_for(scheduled.wait(), 10)
                assert {job.get_coro().__name__ for job in runtime.background} == {'_decisions', '_outbox', '_schedule'}
            finally:
                runtime.stopping.set()
                await asyncio.wait_for(task, 10)
            assert all(job.done() for job in runtime.background)
        else:
            with pytest.raises(EmbeddingUnavailable):
                await runtime.run()
            assert not entered.is_set()
            assert not runtime.background
        assert closed == [True]
    asyncio.run(run())