"""Offline end-to-end rehearsal using native persistence and deterministic providers."""
from __future__ import annotations

import asyncio
import copy
import json
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from .config import ClawConfig
from .contracts import ChatMessage, SessionIntent, AcceptanceCriterion, SocialIntent
from .core.events import WakeSignal
from .memory.memory_gateway import AMemorixBackend
from .runtime import ClawRuntime


class OfflineModels:
    embedding_fingerprint = 'offline-deterministic-1024'
    def __init__(self):
        self.calls = []
        self.fail_embedding = False
        self.render_override = None
    async def embed(self, text):
        if self.fail_embedding:
            raise ConnectionError('injected embedding outage')
        return [1.0] + [0.0]*1023
    async def complete(self, layer, messages, **kwargs):
        self.calls.append((layer, messages))
        system = messages[0]['content']
        data = json.loads(messages[-1]['content'])
        if layer == 'renderer':
            if self.render_override is not None:
                return self.render_override
            refs = data.get('allowed_claim_refs', [])
            return {'text': '两个节奏叠起来会出现一段很慢的起伏，这个还挺有意思。', 'claim_refs': refs}
        if '发散阶段' in system:
            return {'candidates':[{'collision':'音乐节拍与波的叠加','experiment':'生成双频拍频样本并检查峰值',
                                  'evidence':'beat.csv','domain':'music_physics'}]}
        if '独立的收敛评审' in system:
            return {'objective':'生成双频拍频采样表并校验幅值', 'executor':'restricted_python',
                    'acceptance_criteria':[{'kind':'file','path':'projects/{task_id}/beat.csv','expected':'amplitude'}],
                    'payload':{'code':'offline fixture'}, 'enthusiasm':0.8,'domain':'music_physics'}
        if '夜间经历整理器' in system:
            refs = [x['id'] for x in data['experiences'][:1]]
            return {'reflection':'节奏与波形可以通过数值采样相互解释。', 'evidence_ids':refs,
                    'drift_score':0.01, 'boundaries':[]}
        source = data.get('signal', {}).get('source')
        if source == 'grazer':
            return {'action':'experiment','reason':'两个可检验概念产生了联系'}
        if source == 'task_outcome':
            verified = data.get('verified_tasks', [])
            return {'action':'speak','emotion':'好奇','points':['双频的慢起伏'], 'relevance':0.9,
                    'speech_act':'verified_result','verified_task_ids':[x['id'] for x in verified]}
        return {'action':'silence','reason':'先听群友讨论'}
    async def close(self):
        pass


class OfflineTransport:
    def __init__(self):
        self.sent = []
    async def send(self, stream_id, text, send_id):
        self.sent.append((stream_id,text,send_id))
        return {'offline':True, 'message_id':'mock-'+send_id}
    async def close(self):
        pass


class OfflineWorker:
    def __init__(self, workspace):
        self.workspace = workspace
    async def execute(self, task_id, intent):
        # Only this executor is simulated. Independent Verifier reads a real file.
        target = self.workspace/'projects'/task_id/'beat.csv'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('time,amplitude\n0,0\n1,0.42\n',encoding='utf-8')
        return {'artifacts':[str(target.relative_to(self.workspace))], 'simulated_executor':True}


def offline_config(config, root):
    values = copy.deepcopy(config.values)
    values['state_db'] = str(root/'claw_state.db')
    values['computer']['workspace'] = str(root/'workspace')
    values['memory']['backend_dir'] = str(root/'memorix')
    values['planning'].update(quiet_start_hour=0, quiet_end_hour=0, leisure_start_hour=25,
                              minimum_social_gap_seconds=0)
    values['l1'].update(wechat_enabled=False, qq_enabled=False)
    return ClawConfig(config.root, values, {})


async def simulate(config, output_root=None):
    from scripts.claw_weekly_audit import audit_report
    root = Path(output_root) if output_root else config.path('output/claw/simulation-' + str(int(time.time())))
    root.mkdir(parents=True, exist_ok=True)
    cfg = offline_config(config,root.resolve())
    models, transport = OfflineModels(), OfflineTransport()
    runtime = ClawRuntime(cfg, models=models, transport=transport,
                          workers={'restricted_python':OfflineWorker(cfg.workspace)})
    try:
        await runtime.initialize()
        runtime.store.audit('simulation', {'synthetic': True, 'live_messages_sent': 0})
        # Explicitly synthetic interaction slices for the weekly report rehearsal.
        for index, text in enumerate(('这段鼓点有点特别', '像是慢慢靠近又分开', '两个频率会互相影响吗',
                                      '先看具体波形吧', '我想到植物的昼夜节律', '不同尺度也有相似的节奏',
                                      '做个小例子可能更直观', '有图或者数据会好理解', '我想看看采样结果')):
            await runtime.on_message(ChatMessage('synthetic-slice-' + str(index), 'wechat',
                'wechat:REDACTED', 'MEMBER-' + str(index % 3), text))
        stimulus = ChatMessage('offline-member-1','wechat','wechat:REDACTED','MEMBER-A',
                               '不同节拍叠在一起为什么忽快忽慢？', mentioned=True)
        await runtime.on_message(stimulus)
        await runtime.decision_once()
        material = runtime.grazer.choose([
            {'title':'声波的拍频','domain':'physics'}, {'title':'鼓点中的复节奏','domain':'music'},
            {'title':'植物的昼夜节律','domain':'biology'}], ['节拍'], 3)
        now = time.time()
        runtime.bus.publish(WakeSignal('offline-graze','grazer',stimulus.stream_id,{'material':material},now,now+120))
        await runtime.decision_once()
        if runtime.router.running:
            await asyncio.gather(*list(runtime.router.running.values()))
        for _ in range(4):
            await runtime.drain_outbox()
        await runtime.decision_once()
        for _ in range(2):
            await runtime.drain_outbox()
        await runtime.dreamer.run(force=True)
        report = audit_report(cfg.path(cfg.values['state_db']))
        report_path = root/'weekly-audit.md'
        report_path.write_text(report,encoding='utf-8')
        tasks = runtime.store.rows('SELECT id,status,terminal_status,absorbed_at,shared_at FROM tasks')
        result = {'offline':True,'live_messages_sent':0, 'simulated_sends':len(transport.sent),
                  'tasks':tasks, 'outbox_pending':runtime.store.rows('SELECT count(*) AS n FROM outbox WHERE consumed_at IS NULL')[0]['n'],
                  'dreaming_events':len(runtime.store.rows("SELECT id FROM audit WHERE kind='dreaming'")),
                  'model_calls':len(models.calls), 'report':str(report_path), 'state_db':str(cfg.path(cfg.values['state_db']))}
        if not tasks or tasks[0]['terminal_status']!='COMPLETED' or tasks[0]['status']!='ABSORBED' or not transport.sent:
            raise AssertionError('offline lifecycle incomplete')
        (root/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        return result
    finally:
        await runtime.close()
