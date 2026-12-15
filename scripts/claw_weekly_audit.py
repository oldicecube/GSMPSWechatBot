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
        events = [dict(x) for x in db.execute('SELECT * FROM audit WHERE at>=?', (since,))]
        signals = [dict(x) for x in db.execute('SELECT state,count(*) AS n FROM signals WHERE created_at>=? GROUP BY state', (since,))]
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
