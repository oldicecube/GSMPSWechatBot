from __future__ import annotations

import html
import json
import math
import re
import time
import xml.etree.ElementTree as ET

from utils.message_identity import is_bot_echo
from ..contracts import Attachment, ChatMessage, stable_id


def protocol_bool(value):
    """Decode protocol booleans without treating the string 'false' as true."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in {'0', '1', 'false', 'true'}:
        return value.strip().lower() in {'1', 'true'}
    return None


def normalize_weflow(raw, self_ids):
    # WeFlow content is display-only for type 49. rawContent retains refermsg.
    room = str(raw.get('sessionId') or raw.get('groupId') or '').strip()
    sender_value = raw.get('senderWxid') or raw.get('sender') or raw.get('wxid') or ''
    if isinstance(sender_value, dict):
        sender_value = sender_value.get('wxid') or sender_value.get('user_id') or ''
    sender = str(sender_value).strip()
    if sender == room or sender.endswith('@chatroom'):
        sender = ''
    text = str(raw.get('rawContent') or raw.get('text') or raw.get('content') or '')
    match = re.match(r'^([a-zA-Z0-9_@-]+):\r?\n', text)
    if match and raw.get('rawContent') and room.endswith('@chatroom') and (not sender or sender == match[1]):
        sender = sender or match[1]
        text = text[match.end():]
    direction = protocol_bool(raw.get('isSend'))
    # isSend=1 proves the currently observed account sent this event.
    # Other explicitly configured bot accounts remain self even when isSend=0.
    identity_flags = {key: raw.get(key) for key in ('is_bot', 'is_self_message', 'isSelf')}
    is_self = direction is True or is_bot_echo(identity_flags, sender, self_ids)
    if is_self and not sender:
        sender = 'self'
    quote_author = quote_text = quote_id = ''
    attachments = []
    if '<appmsg' in text or '<msg>' in text:
        try:
            node = ET.fromstring(text)
            app = node if node.tag == 'appmsg' else node.find('.//appmsg')
            if app is not None and app.find('refermsg') is not None:
                quote = app.find('refermsg')
                quote_author = quote.findtext('chatusr') or quote.findtext('fromusr') or ''
                quote_text = quote.findtext('content') or ''
                quote_id = quote.findtext('svrid') or ''
                text = app.findtext('title') or ''
            elif app is not None:
                text = app.findtext('title') or ''
                url = app.findtext('url') or ''
                if url:
                    attachments.append(Attachment('link', url, text))
        except ET.ParseError:
            # Malformed XML is never promoted as the speaker's prose.
            attachments.append(Attachment('unparsed_message', '', 'XML parse failed'))
            text = ''
    local_type = str(int(raw.get('localType') or raw.get('local_type') or 0) % 4294967296)
    media_kind = {'3':'image','34':'audio','43':'video','47':'sticker','62':'video'}.get(local_type)
    if media_kind:
        reference = str(raw.get('filePath') or raw.get('path') or raw.get('url') or raw.get('rawid') or '')
        attachments.append(Attachment(media_kind, reference, 'WeFlow media reference'))
        if text.lstrip().startswith('<'):
            text = ''
    for a in raw.get('attachments', []):
        attachments.append(Attachment(str(a.get('kind', 'file')), str(a.get('reference', '')), str(a.get('description', ''))))
    timestamp = raw.get('timestamp') or time.time()
    try:
        timestamp = float(timestamp)
        if timestamp > 1e12:
            timestamp /= 1000
    except (ValueError, TypeError):
        timestamp = time.time()
    if not math.isfinite(timestamp):
        raise ValueError('invalid WeFlow timestamp')
    mid = str(raw.get('serverId') or raw.get('svrid') or raw.get('rawid') or raw.get('messageKey') or raw.get('localId') or stable_id(room, sender, str(timestamp), text))
    return ChatMessage(mid, 'wechat', 'wechat:' + room, sender, html.unescape(text),
                       is_self, quote_author, quote_text, quote_id,
                       tuple(attachments), timestamp,
                       any(protocol_bool(raw.get(key)) is True for key in
                           ('isAt', 'is_at', 'atBot', 'is_mentioned', 'isMentioned', 'isMention')))


def normalize_napcat(raw, self_ids, quote_lookup=None):
    sender = str(raw.get('user_id') or raw.get('sender', {}).get('user_id') or '')
    scope = 'group' if raw.get('group_id') else 'private'
    room = str(raw.get('group_id') or sender)
    stream = 'qq:' + scope + ':' + room
    parts, attachments = [], []
    qa = qt = qid = ''
    mentioned = False
    components = raw.get('message') or []
    if isinstance(components, str):
        # A string CQ message requires structural parsing as well.
        split = re.split(r'(\[CQ:[^\]]+\])', components)
        components = []
        for item in split:
            if item.startswith('[CQ:'):
                fields = item[4:-1].split(',')
                components.append({'type': fields[0], 'data': dict(x.split('=', 1) for x in fields[1:] if '=' in x)})
            elif item:
                components.append({'type': 'text', 'data': {'text': item}})
    for component in components:
        kind, data = component.get('type'), component.get('data', {})
        if kind == 'text':
            parts.append(html.unescape(str(data.get('text', ''))))
        elif kind == 'reply':
            qid = str(data.get('id', ''))
            quoted = quote_lookup(qid, stream) if quote_lookup else None
            if quoted:
                qa, qt = quoted.sender, quoted.self_text
        elif kind == 'at':
            target = str(data.get('qq', ''))
            mentioned = mentioned or target in self_ids
            parts.append('@' + target)
        elif kind in {'image', 'video', 'record', 'file', 'json', 'forward'}:
            attachments.append(Attachment(kind, str(data.get('url') or data.get('file') or data.get('data') or data.get('id') or '')))
    return ChatMessage(str(raw.get('message_id') or stable_id(json.dumps(raw, sort_keys=True))),
                       'qq', stream, sender, ''.join(parts), is_bot_echo(raw, sender, self_ids),
                       qa, qt, qid, tuple(attachments), float(raw.get('time') or time.time()), mentioned)
