"""Offline production-component integration. All HTTP endpoints bind an ephemeral loopback port."""
import asyncio
import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp import web
import pytest

from src.claw.config import ClawConfig
from src.claw.contracts import AcceptanceCriterion, ChatMessage, SessionIntent, SocialIntent, json_text
from src.claw.core.state_store import StateStore
from src.claw.core.task_service import TaskService
from src.claw.l1.adapters import L1Adapters
from src.claw.simulation import OfflineModels, OfflineTransport, offline_config
from src.claw.runtime import ClawRuntime
from src.claw.style.maibot_renderer import GroundingError, MaiBotRenderer
from src.claw.workers.router import WorkerRouter
from src.claw.workers.verifier import Verifier


def make_intent(**kwargs):
    return SessionIntent('生成可验收的采样文件', 'restricted_python',
        (AcceptanceCriterion('file','projects/result.txt','pass'),), **kwargs)


def test_verifying_restart_only_rechecks_artifact(tmp_path):
    async def run():
        store=StateStore(tmp_path/'state.db')
        tasks=TaskService(store)
        tid=tasks.create(make_intent())
        for status in ('DISPATCHED','RUNNING','VERIFYING'):
            tasks.transition(tid,status,result={'artifacts':['projects/result.txt']})
        target=tmp_path/'projects/result.txt'
        target.parent.mkdir()
        target.write_text('pass',encoding='utf-8')
        class ForbiddenWorker:
            async def execute(self,*args):
                raise AssertionError('recovery executed a completed worker again')
        router=WorkerRouter(tasks,{'restricted_python':ForbiddenWorker()},Verifier(tmp_path))
        try:
            assert tasks.reconcile()==[tid]
            await router.recover(tid)
            assert tasks.get(tid)['status']=='COMPLETED'
            assert tasks.absorb(tid) and not tasks.absorb(tid)
            assert not store.rows('SELECT * FROM jobs')
        finally:
            await router.close()
            store.close()
    asyncio.run(run())


def test_running_acp_is_recoverable_only_with_session(tmp_path):
    store=StateStore(tmp_path/'state.db')
    try:
        tasks=TaskService(store)
        intent=SessionIntent('生成工程验收文件','codex_async',(AcceptanceCriterion('file','projects/r.txt'),))
        tid=tasks.create(intent)
        tasks.transition(tid,'DISPATCHED')
        tasks.transition(tid,'RUNNING')
        with store.transaction() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?)',(tid,'codex_async',json_text({'session_id':'saved'}),time.time()))
        assert tasks.reconcile()==[tid]
        with store.transaction() as db:
            db.execute('UPDATE jobs SET body=? WHERE task_id=?',('{}',tid))
        assert tasks.reconcile()==[]
        assert tasks.get(tid)['status']=='FAILED'
    finally:
        store.close()


def test_acp_orphan_pid_reuse_never_terminates_process(tmp_path):
    from src.claw.workers.codex_async import CodexAsyncWorker
    config=offline_config(ClawConfig.load(),tmp_path)
    class OtherProcess:
        def create_time(self): return 200.0
        def terminate(self): raise AssertionError('must never kill a reused PID')
    worker=CodexAsyncWorker(config,None)
    with patch('psutil.Process',return_value=OtherProcess()):
        with pytest.raises(RuntimeError,match='ownership'):
            worker.stop_orphan({'pid':1,'process_birth':100.0},'task-id')


def test_acp_recovery_loads_saved_session_without_creating_new(tmp_path):
    from src.claw.workers.codex_async import CodexAsyncWorker
    config=offline_config(ClawConfig.load(),tmp_path)
    store=StateStore(tmp_path/'state.db')
    calls=[]
    class FakeConnection:
        def __init__(self,*args):
            self.process=type('Process',(),{'pid':os.getpid()})()
        async def start(self,*args): pass
        async def request(self,method,params,timeout):
            calls.append(method)
            if method=='initialize': return {'protocolVersion':1,'agentCapabilities':{'loadSession':True}}
            if method=='session/load':
                assert params['sessionId']=='existing-session'
                return {}
            if method=='session/prompt': return {'stopReason':'end_turn'}
            raise AssertionError(method)
        async def close(self,*args): pass
    async def run():
        with store.transaction() as db:
            db.execute('INSERT INTO jobs VALUES(?,?,?,?)',('task-id','codex_async',json_text({'session_id':'existing-session'}),time.time()))
        worker=CodexAsyncWorker(config,store)
        with patch('src.agent.acp.ACPConnection',FakeConnection):
            result=await worker.execute('task-id',make_intent())
        assert result['session_id']=='existing-session'
        assert calls==['initialize','session/load','session/prompt']
    try: asyncio.run(run())
    finally: store.close()


def test_embedding_failure_does_not_block_task_absorption(tmp_path):
    async def run():
        config=offline_config(ClawConfig.load(),tmp_path)
        models=OfflineModels()
        runtime=ClawRuntime(config,models=models,transport=OfflineTransport(),workers={})
        try:
            await runtime.initialize()
            await runtime.on_message(ChatMessage('m1','wechat','wechat:R','member','hello'))
            tid=runtime.tasks.create(make_intent())
            runtime.tasks.transition(tid,'FAILED',result={'error':'deliberate fixture'})
            models.fail_embedding=True
            await runtime.drain_outbox()
            assert runtime.tasks.get(tid)['status']=='ABSORBED'
            event=runtime.store.rows("SELECT * FROM outbox WHERE kind='chat_memory'")[0]
            assert event['consumed_at'] is None and event['attempts']==1
            assert event['next_attempt_at']>time.time()
            await runtime.drain_outbox()
            assert runtime.store.rows('SELECT attempts FROM outbox WHERE id=?',(event['id'],))[0]['attempts']==1
            assert not runtime.store.rows('SELECT * FROM sends')
        finally: await runtime.close()
    asyncio.run(run())


@pytest.mark.parametrize('platform',['wechat','qq'])
def test_real_l1_send_contract_on_local_fake_backend(tmp_path,platform):
    async def run():
        config=offline_config(ClawConfig.load(),tmp_path)
        values=copy.deepcopy(config.values)
        values['l1']['inherit_allowlist']=False
        values['l1'].update(wechat_targets=['R'],qq_groups=['12345'],self_ids=['bot'])
        values['l1'][platform + '_enabled'] = True  # All transport endpoints below are local fakes.
        config=ClawConfig(config.root,values,{})
        store=StateStore(tmp_path/'l1.db')
        received=[]
        calls=[]
        async def callback(message): received.append(message)
        async def endpoint(request):
            calls.append((request.path,await request.json(),request.headers.get('Authorization')))
            return web.json_response({'status':'success','ok':True} if platform=='wechat' else {'status':'ok','retcode':0,'data':{'message_id':1}})
        app=web.Application()
        async def sessions(request):
            return web.json_response({'success': True, 'sessions': [{'username': 'R', 'displayName': 'R'}]})
        app.router.add_get('/api/v1/sessions', sessions)
        app.router.add_post('/wxSend',endpoint)
        app.router.add_post('/send_group_msg',endpoint)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        port=site._server.sockets[0].getsockname()[1]
        values['l1'].update(send_host='127.0.0.1',send_port=port,napcat_http=f'http://127.0.0.1:{port}',weflow_base=f'http://127.0.0.1:{port}')
        adapter=L1Adapters(config,store,callback)
        adapter.qq_token='fixture-token'
        adapter.session=aiohttp.ClientSession()
        try:
            if platform=='wechat':
                await adapter.ingest({'rawid':'1','senderWxid':'member','sessionId':'R','groupName':'R','content':'hello'},platform)
                await adapter.ingest({'rawid':'2','senderWxid':'member','sessionId':'denied','content':'no'},platform)
            else:
                await adapter.ingest({'message_id':1,'user_id':777,'group_id':12345,'message':[{'type':'text','data':{'text':'hello'}}]},platform)
                await adapter.ingest({'message_id':2,'user_id':777,'group_id':98765,'message':'no'},platform)
            assert len(received)==1
            await adapter.send(received[0].stream_id,'fixture output','send-fixture')
            assert len(calls)==1
            path,payload,authorization=calls[0]
            if platform=='wechat':
                assert path=='/wxSend' and payload['target']=='R'
                assert payload['request_id']=='send-fixture' and payload['preserve_text'] is True
            else:
                assert path=='/send_group_msg' and payload['group_id']==12345
                assert authorization=='Bearer fixture-token'
            with pytest.raises(ValueError,match='verified inbound route'):
                await adapter.send('unknown','blocked','send-x')
        finally:
            await adapter.close()
            await runner.cleanup()
            store.close()
    asyncio.run(run())


def test_sse_uses_bearer_and_structured_quote(tmp_path):
    async def run():
        config=offline_config(ClawConfig.load(),tmp_path)
        values=copy.deepcopy(config.values)
        values['l1'].update(wechat_enabled=True,inherit_allowlist=False,wechat_targets=['R'],self_ids=['bot'])
        config=ClawConfig(config.root,values,{'weflow':{'apiToken':'fixture-token'}})
        store=StateStore(tmp_path/'sse.db')
        delivered=asyncio.Event()
        messages=[]
        async def callback(message):
            messages.append(message)
            delivered.set()
        async def endpoint(request):
            assert request.headers['Authorization']=='Bearer fixture-token'
            assert 'access_token' not in request.query
            response=web.StreamResponse(headers={'Content-Type':'text/event-stream'})
            await response.prepare(request)
            raw={'rawid':'q','senderWxid':'member','sessionId':'R','content':'<msg><appmsg><title>own words</title><refermsg><chatusr>bot</chatusr><content>quoted words</content></refermsg></appmsg></msg>'}
            await response.write(('data: '+json.dumps(raw)+'\n\n').encode())
            await delivered.wait()
            return response
        app=web.Application()
        app.router.add_get('/api/v1/push/messages',endpoint)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        values['l1']['weflow_base']='http://127.0.0.1:'+str(site._server.sockets[0].getsockname()[1])
        adapter=L1Adapters(config,store,callback)
        adapter.session=aiohttp.ClientSession()
        job=asyncio.create_task(adapter._wechat())
        try:
            await asyncio.wait_for(delivered.wait(),3)
            assert messages[0].self_text=='own words'
            assert messages[0].quote_text=='quoted words'
            assert not messages[0].is_self_message
        finally:
            job.cancel()
            await asyncio.gather(job,return_exceptions=True)
            await adapter.close()
            await runner.cleanup()
            store.close()
    asyncio.run(run())


def test_storage_import_does_not_load_old_runtime():
    code="import sys; from src.claw.runtime import ClawRuntime; from src.A_memorix.core.storage import MetadataStore,VectorStore; print([x for x in sys.modules if any(t in x for t in ('native_runtime','fun_system','sdk_kernel','global_config'))])"
    result=subprocess.run([sys.executable,'-B','-c',code],cwd=Path(__file__).resolve().parents[2],capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,result.stderr
    assert result.stdout.strip().endswith('[]'),result.stdout


@pytest.mark.parametrize('text',['文件生成了，直接用吧','脚本跑通了','测试通过了'])
def test_impersonal_completion_without_evidence_is_blocked(tmp_path,text):
    models=OfflineModels()
    models.render_override={'text':text,'claim_refs':[]}
    store=StateStore(tmp_path/'style.db')
    try:
        with pytest.raises(GroundingError):
            asyncio.run(MaiBotRenderer(models,store,'personality').render(SocialIntent('wechat:R','calm',('hello',))))
    finally: store.close()


def test_renderer_rejects_cross_stream_verified_claim(tmp_path):
    store=StateStore(tmp_path/'style.db')
    try:
        tasks=TaskService(store)
        tid=tasks.create(make_intent(stream_id='wechat:private-room'))
        for status in ('DISPATCHED','RUNNING','VERIFYING'):
            tasks.transition(tid,status)
        tasks.transition(tid,'COMPLETED',verification={'passed':True})
        renderer=MaiBotRenderer(OfflineModels(),store,'personality')
        with pytest.raises(GroundingError,match='cross-stream'):
            renderer.build_messages(SocialIntent('wechat:other','calm',('result',),verified_task_ids=(tid,),speech_act='verified_result'))
    finally: store.close()


def test_ui_destination_name_is_not_a_self_account():
    config=ClawConfig.load()
    custom=ClawConfig(config.root,config.values,{'current_wechat':'a display nickname','current_wx_account':'another UI destination'})
    assert 'a display nickname' not in custom.identities()
    assert 'another UI destination' not in custom.identities()


def test_rss_atom_and_video_evidence_extraction(monkeypatch):
    from src.claw import sources
    async def fake(url,as_json=False):
        if url.endswith('rss'):
            return '<rss><channel><item><title>A</title><link>https://example.com/a</link><description>excerpt</description></item></channel></rss>'
        if url.endswith('atom'):
            return '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>B</title><link href="https://example.com/b"/><summary>atom excerpt</summary></entry></feed>'
        if '/view?' in url: return {'code':0,'data':{'title':'video','aid':1,'cid':2}}
        if '/player/' in url: return {'data':{'subtitle':{'subtitles':[{'subtitle_url':'//example.com/captions'}]}}}
        if url.endswith('captions'): return {'body':[{'content':'caption'}]}
        if '/reply?' in url: return {'data':{'replies':[{'content':{'message':'hot comment'}}]}}
        raise AssertionError(url)
    monkeypatch.setattr(sources,'fetch_public',fake)
    async def run():
        assert (await sources.rss_items('https://example.com/rss'))[0]['title']=='A'
        assert (await sources.rss_items('https://example.com/atom'))[0]['url']=='https://example.com/b'
        result=await sources.bilibili_material('https://www.bilibili.com/video/BV1234567890')
        assert result['subtitles']==['caption'] and result['hot_comments']==['hot comment']
        assert result['unavailable']==[]
    asyncio.run(run())


def test_source_private_address_rejected():
    from src.claw.sources import validate_public_url
    for value in ('http://127.0.0.1/','http://169.254.169.254/','file:///C:/secret','https://user:password@example.com'):
        with pytest.raises(ValueError): validate_public_url(value)


def test_grazer_reserves_cross_domain_quota_using_domain_labels(tmp_path):
    import random
    from src.claw.core.grazer import Grazer
    store = StateStore(tmp_path / 'grazing.db')
    try:
        grazer = Grazer(ClawConfig.load(), store, random.Random(9))
        material = [{'title': f'preferred-{i}', 'domain': 'science'} for i in range(12)]
        material += [{'title': f'other-{i}', 'domain': 'music'} for i in range(5)]
        chosen = grazer.choose(material, ['science'], limit=10)
        assert len(chosen) == 10
        assert sum(x['domain'] == 'music' for x in chosen) == 2
    finally:
        store.close()


def test_config_rejects_negative_energy_cost():
    config = ClawConfig.load()
    values = copy.deepcopy(config.values)
    values['planning']['decision_energy_cost'] = -0.1
    with pytest.raises(ValueError, match='decision_energy_cost'):
        ClawConfig(config.root, values, {}).validate()


def test_gateway_preserves_reasoning_controls_and_reports_http_status(tmp_path):
    import httpx
    from src.claw.llm import ModelGateway
    async def run():
        source = tmp_path / 'models.toml'
        source.write_text('''[[api_providers]]
name = "fixture"
base_url = "https://offline.invalid/v1"
auth_type = "none"
[[models]]
name = "fixture"
api_provider = "fixture"
model_identifier = "fixture"
[models.extra_params.reasoning]
enabled = false
''', encoding='utf-8')
        config = ClawConfig.load()
        values = copy.deepcopy(config.values)
        values['models'].update(source=str(source), decision='fixture')
        records, events = [], []
        def handler(request):
            records.append(json.loads(request.content))
            return httpx.Response(200, json={'choices':[{'message':{'content':'{"ok":true}'}}]})
        gateway = ModelGateway(ClawConfig(config.root, values, {}), lambda kind,body: events.append((kind,body)))
        await gateway.client.aclose()
        gateway.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            assert await gateway.complete('decision',[{'role':'user','content':'fixture'}],json_mode=True) == {'ok':True}
            assert records[0]['reasoning'] == {'enabled':False}
            def failed(request):
                return httpx.Response(429, json={'error':'private response must not be logged'})
            await gateway.client.aclose()
            gateway.client = httpx.AsyncClient(transport=httpx.MockTransport(failed))
            with pytest.raises(RuntimeError):
                await gateway.complete('decision',[],json_mode=True)
            assert events[-1][1]['status_code'] == 429
            assert 'private response' not in json.dumps(events)
        finally:
            await gateway.close()
    asyncio.run(run())


def test_slow_renderer_cannot_send_after_wake_expires(tmp_path):
    from src.claw.core.social_service import SocialService
    async def run():
        config = offline_config(ClawConfig.load(), tmp_path)
        store = StateStore(tmp_path / 'expiry.db')
        transport = OfflineTransport()
        class SlowRenderer:
            async def render(self, intent):
                await asyncio.sleep(0.03)
                return '这段节奏挺有意思'
        try:
            social = SocialService(config, store, SlowRenderer(), transport)
            result = await social.emit(SocialIntent('offline:room','calm',('rhythm',)),
                                       'expires-during-render', expires_at=time.time()+0.01)
            assert not result
            assert transport.sent == []
            assert store.rows('SELECT * FROM sends') == []
        finally:
            store.close()
    asyncio.run(run())


def test_task_and_wake_state_changes_are_audited(tmp_path):
    store = StateStore(tmp_path / 'audit.db')
    from src.claw.core.bus import EventBus
    from src.claw.core.events import WakeSignal
    tasks = TaskService(store)
    tid = tasks.create(make_intent())
    tasks.transition(tid, 'DISPATCHED')
    bus = EventBus(store)
    now = time.time()
    bus.publish(WakeSignal('wake-test', 'idle_proactive_chat', 'room', {}, now, now + 60))
    assert bus.claim(now) is not None
    bus.finish('wake-test', 'REJECTED')
    tasks.transition(tid, 'FAILED')
    tasks.absorb(tid)
    kinds = [x['kind'] for x in store.rows('SELECT kind FROM audit ORDER BY id')]
    assert kinds.count('task_created') == 1
    assert kinds.count('task_transition') == 2
    assert kinds.count('task_absorbed') == 1
    assert {'wake_published', 'wake_claimed', 'wake_finished'} <= set(kinds)
