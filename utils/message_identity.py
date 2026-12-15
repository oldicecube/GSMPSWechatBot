"""Shared L1 echo classification. Safe to import without starting any services."""
import re


def canonical_bot_id(value):
    value = str(value or '').strip()
    for prefix in ('qq:', 'wechat:', 'weflow:'):
        value = value.removeprefix(prefix)
    # Adapter IDs use account::connection or account@adapter, never group @chatroom.
    value = value.split('::', 1)[0]
    value = re.sub(r'@(wechat|weflow|napcat|qq)(?:[-_:].*)?$', '', value, flags=re.I)
    return value


def is_bot_echo(message, sender, self_ids=()):
    raw = message.get('_raw') or message.get('raw') or {}
    if not isinstance(raw, dict):
        raw = {}
    explicit = any(x is True or x == 1 or str(x).lower() == 'true' for x in
                   [message.get('is_bot'), message.get('is_self_message'), message.get('isSelf'),
                    message.get('isSend'), raw.get('is_bot'), raw.get('isSelf'), raw.get('isSend')])
    own = {canonical_bot_id(x) for x in self_ids if x}
    for account in list(own):
        match = re.fullmatch(r'(wxid_[^_]+)_[A-Za-z0-9]{4}', account)
        if match:
            own.add(match.group(1))
    return explicit or canonical_bot_id(sender) in own
