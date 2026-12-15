import asyncio
import json
import sqlite3
import time
from dataclasses import replace
from pathlib import Path

import pytest

from src.claw.config import ClawConfig
from src.claw.contracts import ChatMessage, SessionIntent, AcceptanceCriterion, SocialIntent, TaskStatus, json_text
from src.claw.core.state_store import StateStore
from src.claw.core.task_service import TaskService
from src.claw.core.bus import EventBus
from src.claw.core.events import WakeSignal
from src.claw.l1.normalize import normalize_weflow, normalize_napcat
from src.claw.memory.memory_gateway import MemoryGateway, EmbeddingUnavailable, AMemorixBackend
from src.claw.style.maibot_renderer import MaiBotRenderer, GroundingError
from src.claw.workers.verifier import Verifier
from src.claw.simulation import OfflineModels, OfflineTransport, OfflineWorker, offline_config, simulate
from src.claw.runtime import ClawRuntime
from utils.message_identity import is_bot_echo

FIXTURE = json.loads((Path(__file__).parent/'incidents.json').read_text(encoding='utf-8'))

@pytest.fixture
def store(tmp_path):
    value = StateStore(tmp_path/'state.db')
    yield value
    value.close()


def intent(objective='生成两个频率的采样表', **kwargs):
    return SessionIntent(objective, 'restricted_python',
        (AcceptanceCriterion('file','projects/{task_id}/result.txt', 'pass'),), **kwargs)


def complete(tasks, task_id):
    for status in ('DISPATCHED','RUNNING','VERIFYING'):
        tasks.transition(task_id,status)
    tasks.transition(task_id,'COMPLETED',result={'artifacts':[]},verification={'passed':True,'evidence':[{'kind':'file'}]})


@pytest.mark.parametrize('example',FIXTURE['quotes'],ids=['39806','39751'])
def test_quotes_never_flattened(example):
    raw = {'rawid':example['id'], 'senderWxid':'wxid_self', 'sessionId':'ROOM',
           'content':f"<msg><appmsg><title>{example['self_text']}</title><refermsg><chatusr>MEMBER</chatusr><content>{example['quote_text']}</content><svrid>Q</svrid></refermsg></appmsg></msg>"}
    message = normalize_weflow(raw, {'wxid_self_ab12'})
    assert message.message_id == example['id']
    assert message.is_self_message
    assert message.processed_plain_text == example['self_text']
    assert message.context_item()['role']=='assistant'
    assert message.context_item()['quote']['author']=='MEMBER'
    assert example['quote_text'] not in json_text(message.memory_record())
    assert message.memory_record()['speaker']=='wxid_self'


def test_39478_absorption_has_no_mandatory_share(store):
    tasks=TaskService(store)
    tid=tasks.create(intent())
    complete(tasks,tid)
    assert tasks.absorb(tid)
    assert not tasks.absorb(tid)
    assert tasks.get(tid)['shared_at'] is None
    assert store.rows('SELECT * FROM sends')==[]
    assert {x['kind'] for x in store.rows('SELECT kind FROM outbox')}=={'task_outcome','task_memory','task_absorbed'}
    assert len(store.rows('SELECT * FROM absorptions'))==1


def test_7688_direction_id_cannot_consume_report(store):
    tasks=TaskService(store)
    with pytest.raises(KeyError):
        tasks.absorb(FIXTURE['invalid_report_ids'][0])
    assert not store.rows('SELECT * FROM absorptions')


def test_368_legacy_expression_disabled(store,tmp_path):
    source=tmp_path/'MaiBot.db'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE expressions(id,situation,style,checked)')
        example=FIXTURE['expression']
        db.execute('INSERT INTO expressions VALUES(?,?,?,?)',tuple(example[k] for k in ('id','situation','style','checked')))
        db.execute('INSERT INTO expressions VALUES(1,?,?,1)',('讨论拍频波形','起伏像慢镜头'))
        db.execute('INSERT INTO expressions VALUES(2,?,?,1)',('群聊接梗或复读该短语','legacy'))
    renderer=MaiBotRenderer(OfflineModels(),store,'性格')
    assert renderer.import_expressions(source)==1
    assert [x['source_id'] for x in store.rows('SELECT * FROM expressions')]==[1]


def test_cross_module_prompt_zero_pollution(store):
    renderer=MaiBotRenderer(OfflineModels(),store,'平静好奇')
    social=SocialIntent('wechat:R','好奇',('聊聊波形',),
       ({'role':'assistant','sender':'self','is_self':True,'text':'之前的话'},))
    prompt=json_text(renderer.build_messages(social))
    for forbidden in ('task_stack','pending_report','behavior_style','30%','before_request','RUNNING','待消费报告'):
        assert forbidden not in prompt
    with pytest.raises(TypeError):
        renderer.build_messages({'task_stack':['secret']})


def test_stale_wake_cancelled(store):
    bus=EventBus(store)
    bus.publish(WakeSignal('stale','idle_proactive_chat','s',{},10,20))
    assert bus.claim(21) is None
    assert store.rows('SELECT state FROM signals')[0]['state']=='EXPIRED'


def test_duplicate_goal_dedup_global_limit(store):
    tasks=TaskService(store)
    tid=tasks.create(intent())
    assert tasks.create(intent())==tid
    tasks.create(intent('生成实验B的采样表'))
    tasks.create(intent('生成实验C的采样表'))
    with pytest.raises(ValueError,match='capacity'):
        tasks.create(intent('生成实验D的采样表'))
    assert store.read_state().active_obsessions_count==3


def test_verifier_blocks_empty_completion(store,tmp_path):
    tasks=TaskService(store)
    tid=tasks.create(intent())
    for status in ('DISPATCHED','RUNNING','VERIFYING'):
        tasks.transition(tid,status)
    with pytest.raises(ValueError,match='verification'):
        tasks.transition(tid,'COMPLETED',result={'conclusion':'完成啦'})
    outcome=asyncio.run(Verifier(tmp_path).verify(intent(),{'conclusion':'完成啦'}))
    assert not outcome['passed']


@pytest.mark.parametrize('reply',['我已经完成了采样表','我去查一下，等我','I will check it'])
def test_replyer_no_contradictory_claims(store,reply):
    tasks=TaskService(store)
    tid=tasks.create(intent());complete(tasks,tid)
    models=OfflineModels(); models.render_override={'text':reply,'claim_refs':[tid]}
    renderer=MaiBotRenderer(models,store,'性格')
    # verified_result may state an evidenced completion, but may not promise to do it again.
    social=SocialIntent('s','平静',('结果',),verified_task_ids=(tid,),speech_act='verified_result')
    if reply.startswith('我已经'):
        assert asyncio.run(renderer.render(social))==reply
    else:
        with pytest.raises(GroundingError):
            asyncio.run(renderer.render(social))


def test_replyer_blocks_false_completion(store):
    models=OfflineModels();models.render_override={'text':'我查了资料，已经完成了','claim_refs':[]}
    renderer=MaiBotRenderer(models,store,'性格')
    with pytest.raises(GroundingError):
        asyncio.run(renderer.render(SocialIntent('s','平静',('计划',))))


def test_embedding_degradation_blocks_write(store):
    class Backend:
        puts=0
        def open(self,*args): pass
        def put(self,*args): self.puts+=1
    backend=Backend();models=OfflineModels()
    gateway=MemoryGateway(models,backend,store,1024)
    async def run():
        await gateway.start()
        models.fail_embedding=True
        with pytest.raises(EmbeddingUnavailable):
            await gateway.write_chat(ChatMessage('m','wechat','s','MEMBER','hello'))
    asyncio.run(run())
    assert backend.puts==0
    assert not gateway.healthy
    assert not store.rows('SELECT * FROM memory_writes')


def test_native_memorix_restart_identity_and_scope(tmp_path):
    backend=AMemorixBackend(tmp_path/'memory',1024)
    try:
        backend.open('test-fingerprint')
        vector=[1.0]+[0.0]*1023
        backend.put('m1',{'stream_id':'room-a','speaker':'self','is_self_message':True,'text':'hello','event_id':'m1'},vector)
        backend.put('m2',{'stream_id':'room-b','speaker':'MEMBER','is_self_message':False,'text':'hello','event_id':'m2'},vector)
        backend.put('dream',{'stream_id':'__private_dreams__','text':'private'},vector)
        backend.close();backend.open('test-fingerprint')
        rows=backend.search(vector,'room-a')
        assert len(rows)==1 and rows[0]['record']['is_self_message'] is True
        assert backend.search(vector,'unknown')==[]
    finally:
        backend.close()


def test_restart_reconciles_lost_task_and_uncertain_send(store):
    tasks=TaskService(store)
    tid=tasks.create(intent());tasks.transition(tid,'DISPATCHED');tasks.transition(tid,'RUNNING')
    with store.transaction() as db:
        db.execute("INSERT INTO sends VALUES('send','s','text','SENDING',0,0,NULL,'[]')")
    tasks.reconcile();tasks.reconcile()
    assert tasks.get(tid)['terminal_status']=='FAILED'
    assert store.rows('SELECT state FROM sends')[0]['state']=='UNCERTAIN'
    assert len(store.rows("SELECT * FROM outbox WHERE kind='task_outcome'"))==1


def test_identity_does_not_use_quote_or_mention_as_author():
    message=normalize_napcat({'group_id':1,'user_id':2,'message_id':3,'message':[
        {'type':'reply','data':{'id':'own'}},{'type':'at','data':{'qq':'100'}},
        {'type':'at','data':{'qq':'200'}},{'type':'text','data':{'text':'hi'}}]}, {'100'},
        lambda *_:ChatMessage('own','qq','qq:group:1','100','mine',True))
    assert not message.is_self_message and message.mentioned
    assert message.context_item()['role']=='user'
    assert message.quote_author=='100' and 'mine' not in message.processed_plain_text


def test_self_echo_multibubble_no_second_history_or_wake(tmp_path):
    cfg=offline_config(ClawConfig.load(),tmp_path)
    runtime=ClawRuntime(cfg,models=OfflineModels(),transport=OfflineTransport(),workers={})
    async def run():
        try:
            for i,text in enumerate(('第一气泡','第二气泡')):
                with runtime.store.transaction() as db:
                    now=time.time()
                    db.execute("INSERT INTO sends VALUES(?,?,?,'SENT',?,?,NULL,'[]')",(str(i),'wechat:R',text,now,now))
                assert not await runtime.on_message(ChatMessage('echo'+str(i),'wechat','wechat:R','wxid_self',text,True))
            assert not runtime.store.rows('SELECT * FROM signals')
            assert not runtime.store.rows('SELECT * FROM messages')
        finally:
            await runtime.close()
    asyncio.run(run())


@pytest.mark.parametrize('objective',['了解物理','学习音乐','总结今天'])
def test_vague_goals_schema_rejected(objective):
    with pytest.raises(ValueError,match='micro-experiment'):
        intent(objective).validate()


def test_weekly_audit_readonly_and_redacted(store):
    from scripts.claw_weekly_audit import audit_report
    message=ChatMessage('id','wechat','wechat:123456789','wxid_test','wxid_test 在群123456789说话')
    with store.transaction() as db:
        db.execute('INSERT INTO messages VALUES(?,?,?,?,?)',('id',message.stream_id,time.time(),0,json_text(message)))
    before=store.rows('SELECT * FROM state')
    text=audit_report(store.path)
    assert 'wxid_test' not in text and '123456789' not in text
    assert before==store.rows('SELECT * FROM state')


def test_full_offline_lifecycle(tmp_path):
    result=asyncio.run(simulate(ClawConfig.load(),tmp_path))
    assert result['live_messages_sent']==0
    assert result['simulated_sends']==1 and result['outbox_pending']==0
    assert result['dreaming_events']==1
