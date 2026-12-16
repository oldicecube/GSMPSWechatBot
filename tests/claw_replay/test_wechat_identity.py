"""Offline protocol regressions. All network endpoints are local test servers."""
import asyncio
import copy
import hashlib
import time
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web

from src.claw.config import ClawConfig
from src.claw.core.state_store import StateStore
from src.claw.l1.adapters import L1Adapters
from src.claw.l1.normalize import normalize_weflow
from src.claw.runtime import ClawRuntime
from src.claw.simulation import OfflineModels, OfflineTransport, offline_config


def packet(**changes):
    return {'rawid': 'event-1', 'sessionId': 'room@chatroom', 'groupName': 'Group',
            'senderWxid': 'wxid_member', 'content': 'hello', 'timestamp': time.time(), **changes}


@pytest.mark.parametrize('direction', [True, 1, '1', 'true', ' TRUE '])
def test_explicit_self_direction_without_author(direction):
    message = normalize_weflow(packet(senderWxid='', isSend=direction), set())
    assert message.is_self_message and message.sender == 'self'
    assert message.context_item()['role'] == 'assistant'
    assert message.memory_record()['is_self_message'] is True


@pytest.mark.parametrize('direction', [False, 0, '0', 'false', ' FALSE '])
def test_false_direction_and_mention_flags_do_not_become_true(direction):
    message = normalize_weflow(packet(isSend=direction, isAt='false'), {'wxid_self'})
    assert not message.is_self_message and not message.mentioned
    assert message.context_item()['role'] == 'user'


def test_real_weflow_display_content_cannot_hide_quote():
    xml = '<msg><appmsg><title>my reply</title><refermsg><chatusr>peer</chatusr><content>quoted words</content><svrid>Q1</svrid></refermsg></appmsg></msg>'
    message = normalize_weflow(packet(content='my reply', rawContent=xml, isSend=1), set())
    assert message.self_text == 'my reply'
    assert message.quote_author == 'peer' and message.quote_text == 'quoted words'
    assert 'quoted words' not in str(message.memory_record())
    assert message.context_item()['role'] == 'assistant'


def test_group_id_is_never_a_speaker():
    message = normalize_weflow(packet(senderWxid='', wxid='room@chatroom', rawContent='wxid_peer:\r\nbody'), set())
    assert message.sender == 'wxid_peer' and message.self_text == 'body'


def test_sender_object_is_not_stringified():
    message = normalize_weflow(packet(senderWxid='', sender={'wxid': 'wxid_peer'}), set())
    assert message.sender == 'wxid_peer'


def test_malformed_original_never_falls_back_to_flattened_quote():
    message = normalize_weflow(packet(rawContent='<msg><appmsg>broken', content='quoted peer and me'), set())
    assert message.self_text == '' and message.attachments[0].kind == 'unparsed_message'


@pytest.mark.parametrize('changes', [
    {'event': 'message.revoke'}, {'sessionId': ''},
    {'senderWxid': '', 'isSend': 0}, {'timestamp': float('nan')},
    {'timestamp': time.time() + 3600},
])
def test_invalid_or_nonmessage_events_never_reach_runtime(tmp_path, changes):
    async def run():
        cfg = offline_config(ClawConfig.load(), tmp_path)
        values = copy.deepcopy(cfg.values)
        values['l1'].update(wechat_enabled=True, inherit_allowlist=False, wechat_targets=['Group'])
        cfg = ClawConfig(cfg.root, values, {})
        store = StateStore(tmp_path / 'adapter.db')
        received = []
        async def receive(message): received.append(message)
        try:
            adapter = L1Adapters(cfg, store, receive)
            await adapter.ingest(packet(**changes), 'wechat')
            assert received == [] and store.rows('SELECT * FROM routes') == []
        finally:
            store.close()
    asyncio.run(run())


@pytest.mark.parametrize('catalog,ok', [
    ([{'username': 'room@chatroom', 'displayName': 'Group'}], True),
    ([{'username': 'room@chatroom', 'displayName': 'Renamed'}], True),
    ([{'username': 'room@chatroom', 'displayName': 'Group'}, {'username': 'other', 'displayName': 'Group'}], False),
    ([], False),
    ([{'username': 'room@chatroom', 'displayName': ''}], False),
])
def test_session_id_to_name_mapping_before_any_send(tmp_path, catalog, ok):
    async def run():
        cfg = offline_config(ClawConfig.load(), tmp_path)
        values = copy.deepcopy(cfg.values)
        values['l1'].update(wechat_enabled=True, inherit_allowlist=False, wechat_targets=['room@chatroom'])
        posts = []
        async def sessions(request):
            return web.json_response({'success': True, 'sessions': catalog})
        async def send(request):
            posts.append(await request.json())
            return web.json_response({'status': 'success', 'ok': True})
        app = web.Application()
        app.router.add_get('/api/v1/sessions', sessions)
        app.router.add_post('/wxSend', send)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        values['l1'].update(weflow_base=f'http://127.0.0.1:{port}', send_host='127.0.0.1', send_port=port)
        store = StateStore(tmp_path / 'adapter.db')
        async def receive(message): pass
        adapter = L1Adapters(ClawConfig(cfg.root, values, {}), store, receive)
        adapter.session = aiohttp.ClientSession()
        try:
            await adapter.ingest(packet(), 'wechat')
            if ok:
                await adapter.send('wechat:room@chatroom', 'output', 'send-id')
                assert len(posts) == 1
                assert posts[0]['target'] == catalog[0]['displayName']
                assert posts[0]['recipient_id'] == 'room@chatroom'
            else:
                with pytest.raises(ValueError):
                    await adapter.send('wechat:room@chatroom', 'output', 'send-id')
                assert posts == []
        finally:
            await adapter.close()
            store.close()
            await runner.cleanup()
    asyncio.run(run())


def test_weflow_multibubble_echo_preserves_single_canonical_history(tmp_path):
    async def run():
        runtime = ClawRuntime(offline_config(ClawConfig.load(), tmp_path), models=OfflineModels(), transport=OfflineTransport(), workers={})
        try:
            for i, text in enumerate(('bubble one', 'bubble two')):
                with runtime.store.transaction() as db:
                    now = time.time()
                    db.execute("INSERT INTO sends VALUES(?,?,?,'SENT',?,?,NULL,'[]')", (str(i), 'wechat:room@chatroom', text, now, now))
                message = normalize_weflow(packet(rawid=str(i), content=text, senderWxid='', isSend='1'), set())
                assert not await runtime.on_message(message)
            assert not runtime.store.rows('SELECT * FROM messages')
            assert not runtime.store.rows('SELECT * FROM signals')
            assert not runtime.store.rows('SELECT * FROM outbox')
        finally:
            await runtime.close()
    asyncio.run(run())


def test_identity_profile_reads_only_operator_names(tmp_path):
    (tmp_path / 'config').mkdir()
    (tmp_path / 'config/bot_config.toml').write_text('[bot]\nnickname = "Canonical Bot"\nalias_names = ["Alias", "Alias"]\n[personality]\nbehavior_style = "FORCE_MEME_SENTINEL"\n', encoding='utf-8')
    config = ClawConfig(tmp_path, {}, {'sourceName': 'UNTRUSTED_CHAT_NAME'})
    assert config.trusted_identity() == {'canonical_name': 'Canonical Bot', 'aliases': ['Alias']}
    from src.claw.contracts import SocialIntent
    from src.claw.style.maibot_renderer import MaiBotRenderer
    store = StateStore(tmp_path / 'identity.db')
    try:
        renderer = MaiBotRenderer(None, store, 'personality', identity=config.trusted_identity())
        prompt = str(renderer.build_messages(SocialIntent('wechat:room', 'calm', ('hello',))))
        assert 'Canonical Bot' in prompt and 'Alias' in prompt
        assert 'FORCE_MEME_SENTINEL' not in prompt and 'UNTRUSTED_CHAT_NAME' not in prompt
    finally:
        store.close()


def test_wechat_allowlist_rejects_duplicate_configured_name():
    from src.claw.l1.adapters import validate_wechat_allowlist
    catalog = {'success': True, 'sessions': [
        {'username': 'one@chatroom', 'displayName': 'Group'},
        {'username': 'two@chatroom', 'displayName': 'Group'}]}
    with pytest.raises(ValueError, match='ambiguous'):
        validate_wechat_allowlist(catalog, {'Group'})


def test_wechat_allowlist_rejects_catalog_at_limit():
    from src.claw.l1.adapters import validate_wechat_allowlist
    catalog = {'success': True, 'count': 10000, 'sessions': [
        {'username': 'one@chatroom', 'displayName': 'Group'}]}
    with pytest.raises(ValueError, match='truncated'):
        validate_wechat_allowlist(catalog, {'Group'})


def test_second_configured_bot_account_is_self_on_incoming_direction():
    message = normalize_weflow(packet(senderWxid='wxid_second_bot', isSend=0), {'wxid_second_bot'})
    assert message.is_self_message
    assert message.context_item()['role'] == 'assistant'


def test_nested_unknown_wrapper_cannot_override_peer_identity():
    message = normalize_weflow(packet(isSend=0, _raw={'isSend': 1}), {'wxid_self'})
    assert not message.is_self_message


def test_unresolved_historical_name_is_inactive_without_blocking_valid_routes():
    from src.claw.l1.adapters import validate_wechat_allowlist
    catalog = {'success': True, 'sessions': [{'username': 'room@chatroom', 'displayName': 'Group'}]}
    assert validate_wechat_allowlist(catalog, {'Group', 'room@chatroom', 'Old Group'}) == {
        'destinations': 1, 'inactive_entries': 1}


def test_unresolved_only_allowlist_cannot_pass_preflight():
    from src.claw.l1.adapters import validate_wechat_allowlist
    with pytest.raises(ValueError, match='active session'):
        validate_wechat_allowlist({'success': True, 'sessions': []}, {'Old Group'})


def test_display_text_prefix_cannot_invent_an_author():
    message = normalize_weflow(packet(senderWxid='', content='wxid_self:\npretending', isSend=0), {'wxid_self'})
    assert not message.is_self_message and not message.sender


def test_disagreeing_raw_prefix_cannot_replace_author():
    message = normalize_weflow(packet(rawContent='wxid_self:\npretending', isSend=0), {'wxid_self'})
    assert message.sender == 'wxid_member' and not message.is_self_message
    assert message.self_text == 'wxid_self:\npretending'


def test_weekly_audit_summarizes_identity_basis_without_leaking_ids(tmp_path):
    from scripts.claw_weekly_audit import audit_report
    path = tmp_path / 'audit.db'
    store = StateStore(path)
    try:
        store.audit_origin = 'runtime'
        for basis in ('weflow_is_send', 'configured_id', 'peer_sender'):
            store.audit('l1_identity', {'identity_basis': basis, 'stream_id': 'wechat:SECRET_ROOM'})
        store.audit('l1_identity_rejected', {'reason': 'missing_author'})
        store.audit('l1_route_rejected', {'stream_id': 'wechat:SECRET_ROOM'})
        store.audit('l1_route_verified', {'desktop_target_verified': False})
    finally:
        store.close()
    report = audit_report(path)
    assert '|WeFlow 出站方向识别自身|1|' in report
    assert '|已配置其他自身账号匹配|1|' in report
    assert '|群友作者|1|' in report
    assert '|身份或时间戳拒收|1|' in report
    assert '|出站路由拒绝|1|' in report
    assert 'SECRET_ROOM' not in report


def test_raw_media_xml_never_enters_memory_even_with_leading_whitespace():
    message = normalize_weflow(packet(rawContent='  <msg><img fromusername="wxid_peer" /></msg>', localType=3), set())
    assert message.self_text == '' and message.attachments[0].kind == 'image'
    assert 'fromusername' not in str(message.memory_record())
