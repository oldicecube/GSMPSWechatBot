"""Read-only Claw SQLite audit. Does not import or start the runtime."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path


def audit_report(database, days=7):
    path = Path(database).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    since = time.time() - days*86400
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        messages = [dict(x) for x in db.execute('SELECT * FROM messages WHERE timestamp>=? ORDER BY timestamp', (since,))]
        tasks = [dict(x) for x in db.execute('SELECT * FROM tasks WHERE created_at>=?', (since,))]
        events = [dict(x) for x in db.execute("SELECT id,at,kind,CASE WHEN kind='llm_input' THEN json_remove(body,'$.prompt') ELSE body END AS body FROM audit WHERE at>=? ORDER BY at,id", (since,))]
        signals = [dict(x) for x in db.execute('SELECT state,count(*) AS n FROM signals WHERE created_at>=? GROUP BY state', (since,))]
        first_runtime = db.execute("SELECT min(at) FROM audit WHERE kind='runtime_start'").fetchone()[0]
        writes = [dict(x) for x in db.execute('SELECT state,count(*) AS n FROM memory_writes WHERE updated_at>=? GROUP BY state', (since,))]
    def alias(value, prefix='成员'):
        return prefix + '-' + hashlib.sha256((str(path) + str(value)).encode()).hexdigest()[:8]
    identities = {x['stream_id']: alias(x['stream_id'], '群') for x in messages}
    for row in messages:
        body = json.loads(row['body'])
        if body.get('sender') and body['sender'] != 'self':
            identities[body['sender']] = alias(body['sender'])
    def redact(text):
        text = str(text)
        for key in sorted(identities, key=len, reverse=True):
            text = text.replace(key, identities[key])
        text = re.sub(r'wxid_[A-Za-z0-9_]+|(?<![0-9])[0-9]{5,}(?![0-9])', '[标识已隐藏]', text)
        text = re.sub(r'https?://[^\s]+', '[链接]', text)
        text = text.replace('|', '／').replace('\n', ' ')
        return text[:160]
    own = sum(x['is_self'] for x in messages)
    inbound = len(messages)-own
    parsed = [(x, json.loads(x['body'])) for x in events]
    preflight_events = sum(v.get('origin') == 'preflight' for _, v in parsed)
    parsed = [(x, v) for x, v in parsed if v.get('origin') != 'preflight']
    unclassified = [(x, v) for x, v in parsed if not v.get('origin') and (first_runtime is None or x['at'] < first_runtime)]
    unclassified_ids = {x['id'] for x, _ in unclassified}
    parsed = [(x, v) for x, v in parsed if x['id'] not in unclassified_ids]
    decisions = [v for x,v in parsed if x['kind']=='decision']
    silence = sum(v.get('action')=='silence' for v in decisions)
    def ratio(n,d):
        return f'{n/d:.1%}' if d else '无样本'
    lines = ['# Claw 周度只读体检', '', f'生成时间为 {datetime.now():%Y-%m-%d %H:%M:%S}，统计最近 {days} 天。', '',
             '## 参与与沉默', '', '|指标|数值|', '|---|---|',
             f'|外部消息数|{inbound}|', f'|自身消息数|{own}|',
             f'|消息参与率，自身数 ÷ 全部消息数|{ratio(own,len(messages))}|',
             f'|决策沉默比，silence ÷ 已记录决策数|{ratio(silence,len(decisions))}|',
             '', '## 脱敏互动切片', '', '|时间|群|说话方|正文|', '|---|---|---|---|']
    if any(x['kind'] == 'simulation' and value.get('synthetic') for x, value in parsed):
        lines.insert(2, '> 离线合成演练样本。正文、互动与模型响应均为测试数据，不代表真实群聊行为。\n')
    for row in messages[-10:]:
        value = json.loads(row['body'])
        lines.append(f"|{datetime.fromtimestamp(row['timestamp']):%m-%d %H:%M:%S}|{identities[row['stream_id']]}|{'自己' if row['is_self'] else alias(value['sender'])}|{redact(value['self_text'])}|")
    if len(messages)<10:
        lines.append(f'\n当前只有 {len(messages)} 条互动样本，未补造十条记录。')
    lines += ['', '## 决策与执行时间线', '', f'已排除 {preflight_events} 条标记为 preflight 的自检事件。另有 {len(unclassified)} 条首次运行前、来源未标记的历史事件，单独保留原始证据，不计入运行效果。', '', '|时间|事件|来源或状态|群|任务或请求|', '|---|---|---|---|---|']
    labels = {'task_created':'任务创建', 'task_transition':'任务状态变化', 'task_absorbed':'结果吸收',
              'wake_published':'唤醒进入队列', 'wake_claimed':'唤醒被领取', 'wake_expired':'唤醒过期',
              'wake_finished':'唤醒处理结束', 'decision':'规划决策', 'social_intent':'社交意图',
              'social_sent':'发送回执', 'social_silence':'保持沉默', 'send_uncertain':'发送待核实',
              'llm_request':'模型调用', 'embedding_health':'Embedding 探针', 'dreaming':'夜间整理',
              'memory_written':'记忆写入', 'outbox_failure':'结果队列异常'}
    timeline = [(event, value) for event, value in parsed if event['kind'] in labels]
    for event, value in timeline[-60:]:
        source = value.get('source') or value.get('to') or value.get('state') or value.get('action') or value.get('reason') or value.get('layer') or '记录'
        stream = value.get('stream_id')
        group = identities.get(stream, alias(stream, '群')) if stream else '—'
        reference = value.get('task_id') or value.get('request_id') or value.get('signal_id') or value.get('send_id')
        reference = alias(reference, '事件') if reference else '—'
        lines.append(f"|{datetime.fromtimestamp(event['at']):%m-%d %H:%M:%S}|{labels[event['kind']]}|{redact(source)}|{group}|{reference}|")
    if not timeline:
        lines.append('|—|尚无决策或执行事件|—|—|—|')
    frequencies = {}
    for event, value in parsed:
        frequencies[event['kind']] = frequencies.get(event['kind'], 0) + 1
    lines += ['', '### 事件覆盖', '', '|事件类型|数量|', '|---|---|']
    lines += [f'|{redact(kind)}|{count}|' for kind, count in sorted(frequencies.items())]
    failures = sum(event['kind'] in {'outbox_failure', 'decision_error', 'scheduler_error', 'l1_disconnect', 'send_uncertain'} for event, _ in parsed)
    model_failures = sum(event['kind'] == 'llm_request' and not value.get('ok') for event, value in parsed)
    lines += ['', f'运行异常事件 {failures} 条，模型请求失败 {model_failures} 次。零样本时不能据此判断服务健康。']
    identity_events = [value for event, value in parsed if event['kind'] == 'l1_identity']
    own_direction = sum(value.get('identity_basis') == 'weflow_is_send' for value in identity_events)
    own_configured = sum(value.get('identity_basis') == 'configured_id' for value in identity_events)
    peer_senders = sum(value.get('identity_basis') == 'peer_sender' for value in identity_events)
    rejected = frequencies.get('l1_identity_rejected', 0)
    route_rejected = frequencies.get('l1_route_rejected', 0)
    route_checked = frequencies.get('l1_route_verified', 0)
    lines += ['', '## 微信身份与路由', '', '|指标|数量|', '|---|---|',
              f'|WeFlow 出站方向识别自身|{own_direction}|',
              f'|已配置其他自身账号匹配|{own_configured}|',
              f'|群友作者|{peer_senders}|', f'|身份或时间戳拒收|{rejected}|',
              f'|出站会话目录校验通过|{route_checked}|', f'|出站路由拒绝|{route_rejected}|',
              '', '这些计数记录分类依据，无法自动证明身份分类准确。会话目录唯一性校验不包含微信桌面最终窗口的群 ID 核验。']

    lines += ['', '## 任务与兴趣', '', '|终态或当前状态|数量|', '|---|---|']
    counts, domains = {}, {}
    for row in tasks:
        status = row['terminal_status'] or row['status']
        counts[status] = counts.get(status,0)+1
        domains[row['domain']] = domains.get(row['domain'],0)+1
    lines += [f'|{k}|{v}|' for k,v in sorted(counts.items())] or ['|无任务|0|']
    abandoned = sum(v.get('abandoned',0) for x,v in parsed if x['kind']=='dreaming')
    lines += ['', f'热情度放弃率为 {ratio(abandoned,len(tasks))}，分子为 Dreaming 的低热情取消数，分母为本期创建任务数。',
              '', '|兴趣领域|任务数|', '|---|---|']
    lines += [f'|{redact(k)}|{v}|' for k,v in sorted(domains.items())]
    health = [v for x,v in parsed if x['kind']=='embedding_health']
    unhealthy = sum(not v.get('healthy') for v in health)
    drift = [v for x,v in parsed if x['kind']=='personality_drift']
    lines += ['', '## 记忆健康与人格漂移', '',
              f'Embedding 探针共 {len(health)} 次，异常 {unhealthy} 次，异常率 {ratio(unhealthy,len(health))}。',
              f'人格漂移告警共 {len(drift)} 次。该项包含模型评估与 SELF 文件哈希变化检测。',
              '', '|记忆写入状态|数量|', '|---|---|']
    lines += [f"|{x['state']}|{x['n']}|" for x in writes]
    lines += ['', '## 唤醒队列', '', '|状态|数量|', '|---|---|']
    lines += [f"|{x['state']}|{x['n']}|" for x in signals]
    lines += ['', '本报告仅以 mode=ro 打开状态数据库。没有执行模型调用、群聊发送或业务数据写入。',
              '统计窗口中的取消可能涉及窗口前创建的任务，放弃率可能超过 100%。样本内容仍需在公开传播前人工复核。', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', default='data/claw_state.db')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--output')
    args = parser.parse_args()
    if not 1 <= args.days <= 365:
        parser.error('days must be between 1 and 365')
    text = audit_report(args.database,args.days)
    if args.output:
        target = Path(args.output)
        if target.resolve() == Path(args.database).resolve():
            raise ValueError('report cannot overwrite its source database')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text,encoding='utf-8')
    else:
        print(text)


if __name__=='__main__':
    main()
