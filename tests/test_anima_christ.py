"""Offline contracts for /christ image validation, prompt, billing and follow-up."""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

from anima.commands import CHRIST_MODE, GPT_IMAGE_MODES, IMAGE_MODES, Request

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = {'wxid': 'wxid_test', 'user': '测试用户', 'group': '26果园T&M动漫社', 'sessionId': 's1'}


def _load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _root_core_shim(monkeypatch):
    package = types.ModuleType('core')
    package.__path__ = [str(ROOT / 'core')]
    monkeypatch.setitem(sys.modules, 'core', package)


class FakeService:
    def __init__(self, cache):
        self.output_cache = cache
        self.anima_config = {}
        self.deleted = []
        self.done = False

    def configure_connection(self, url, generation_timeout=None):
        pass

    def can_start_generate(self, uid):
        return True, ''

    def mark_generating(self, uid):
        return True

    def mark_done(self):
        self.done = True

    def delete_image(self, path):
        self.deleted.append(path)

    def check_connection(self):
        raise AssertionError('christ must not touch ComfyUI')


class FakeClient:
    def __init__(self, target, model='gpt-image-2.6', size='1024x1024'):
        self.target = target
        self.model = model
        self.size = size
        self.calls = []

    def check(self):
        return True, ''

    def generate(self, prompt, reference_png=None):
        self.calls.append((prompt, reference_png))
        self.target.parent.mkdir(parents=True, exist_ok=True)
        self.target.write_bytes(b'image')
        return self.target


@pytest.fixture
def anima_plugin(monkeypatch, tmp_path):
    _root_core_shim(monkeypatch)
    module = _load_file('anima_christ_under_test', ROOT / 'plugins' / 'anima.py')
    service = FakeService(tmp_path / 'cache')
    import utils.account_identity as identity
    import utils.points_manager as points
    monkeypatch.setattr(points, 'binding_required', lambda context: None)
    monkeypatch.setattr(identity, 'canonical_user', lambda uid: uid)
    monkeypatch.setattr(module, '_anima_service', service)
    monkeypatch.setattr(module, 'get_points', lambda uid: 500.0)
    monkeypatch.setattr(module, 'try_spend_points', lambda uid, cost: (True, 500.0 - cost))
    monkeypatch.setattr(module, 'try_spend_command_points',
                        lambda uid, command, first, repeat: (True, 490.0, first, 1))
    monkeypatch.setattr(module, 'get_command_cost',
                        lambda uid, command, first, repeat: (first, 0))
    monkeypatch.setitem(sys.modules, 'plugins.anima', module)
    return module, service, tmp_path / 'cache' / 'christ.png'


def test_christ_is_a_gpt_image_reference_mode():
    assert CHRIST_MODE in GPT_IMAGE_MODES
    assert CHRIST_MODE in IMAGE_MODES
    request = Request('', mode=CHRIST_MODE, options={})
    restored = Request.from_payload(request.payload())
    assert restored.mode == CHRIST_MODE
    assert restored.prompt == ''


def test_any_static_aspect_ratio_is_accepted(anima_plugin):
    module, _, _ = anima_plugin
    assert module.validate_christ_reference(
        {'png': b'x', 'original_size': (512, 512), 'animated': False})
    assert module.validate_christ_reference(
        {'png': b'x', 'original_size': (1600, 900), 'animated': False})
    assert module.validate_christ_reference(
        {'png': b'x', 'original_size': (900, 1600), 'animated': False})
    with pytest.raises(ValueError, match='动画'):
        module.validate_christ_reference(
            {'png': b'x', 'original_size': (512, 512), 'animated': True})


def test_christ_output_canvas_follows_reference_orientation(anima_plugin):
    module, _, _ = anima_plugin
    assert module.christ_output_size({'original_size': (1600, 900)}) == '1536x1024'
    assert module.christ_output_size({'original_size': (900, 1600)}) == '1024x1536'
    assert module.christ_output_size({'original_size': (1000, 950)}) == '1024x1024'


def test_christ_prompt_keeps_hard_constraints_above_user_reference(anima_plugin):
    module, _, _ = anima_plugin
    prompt = module.build_christ_prompt('帽子偏红，背景不要太满，保持原姿势')
    assert '圣诞帽' in prompt and '构图' in prompt and '画风' in prompt
    assert '没有人物主体' in prompt and '宽高比例' in prompt and '1:1参考图' not in prompt
    assert 'USER_PREFERENCE' in prompt and '帽子偏红' in prompt
    assert '不得覆盖' in prompt


def test_christ_execution_forces_model_size_and_dynamic_billing(anima_plugin, monkeypatch):
    module, service, target = anima_plugin
    built = {}

    def build_client(current, *, model_override=None, size_override=None):
        built['model'] = model_override
        built['size'] = size_override
        return FakeClient(target, model_override, size_override)

    delivered = []
    billed = []
    monkeypatch.setattr(module, 'build_gpt_image_client', build_client)
    monkeypatch.setattr(module, 'send', lambda group, *args, **kwargs: (
        delivered.append((group, args, kwargs)), (True, 'sent'))[1])
    monkeypatch.setattr(module, 'try_spend_command_points',
                        lambda *args: (billed.append(args) or (True, 490.0, 10, 1)))
    reference = {'png': b'reference', 'original_size': (1024, 768), 'animated': False}
    reply = module.execute_request(
        '帽子稍微歪一点', CONTEXT, spec=Request('帽子稍微歪一点', CHRIST_MODE, {}),
        reference=reference)
    assert built == {'model': 'gpt-image-2.6', 'size': '1536x1024'}
    assert delivered[-1][2]['file_path'] == target
    assert billed[0][0] == 'wxid_test' and billed[0][1] == '/christ'
    assert 'GPT Image gpt-image-2.6' in reply and '-10' in reply
    assert service.deleted == [target]


def test_christ_command_registers_square_image_wait(anima_plugin, monkeypatch):
    module, _, target = anima_plugin
    _root_core_shim(monkeypatch)
    import core.followup as followup
    import utils.account_identity as identity
    import utils.points_manager as points

    registered = {}
    monkeypatch.setattr(followup, 'register', lambda *args, **kwargs: registered.update(
        {'args': args, **kwargs}))
    monkeypatch.setattr(followup, 'clear', lambda *args, **kwargs: None)
    monkeypatch.setattr(points, 'binding_required', lambda context: None)
    monkeypatch.setattr(points, 'get_command_cost', lambda *args: (10.0, 0))
    monkeypatch.setattr(points, 'get_points', lambda uid: 100.0)
    monkeypatch.setattr(identity, 'canonical_user', lambda uid: uid)
    monkeypatch.setattr(module, 'configure_service', lambda current: None)
    monkeypatch.setattr(module, 'build_gpt_image_client',
                        lambda current, **kwargs: FakeClient(target))

    import core.shell_plugin_config as shell_config
    monkeypatch.setattr(shell_config, 'settings', lambda plugin_id: {
        'reference_wait_seconds': 120, 'gi2_api_base': 'https://gw.example/v1',
        'gi2_api_key': 'test', 'gi2_timeout': 30,
    })
    christ = _load_file('christ_plugin_under_test', ROOT / 'plugins' / 'christ.py')
    reply = christ.handle('背景简洁一点', CONTEXT)
    assert '静态图片' in reply and '10 积分' in reply and '1:1静态图片' not in reply
    assert registered['args'][1] == 'anima_media'
    assert registered['payload']['request']['mode'] == CHRIST_MODE
    assert registered['payload']['request']['prompt'] == '背景简洁一点'


def test_first_and_repeat_command_price_are_atomic(monkeypatch, tmp_path):
    from utils import account_identity, sqlite_store

    monkeypatch.setattr(sqlite_store, 'BASE_DIR', str(tmp_path))
    monkeypatch.setattr(sqlite_store, 'DATA_DIR', str(tmp_path / 'data'))
    monkeypatch.setattr(sqlite_store, 'DB_PATH', str(tmp_path / 'data' / 'bot.sqlite3'))
    monkeypatch.setattr(account_identity, 'bound_user', lambda uid: uid)
    assert sqlite_store.user_points_add('wxid_atomic', 70) == 70

    first = sqlite_store.user_points_try_spend_for_command('wxid_atomic', '/christ', 10, 50)
    second = sqlite_store.user_points_try_spend_for_command('wxid_atomic', '/christ', 10, 50)
    third = sqlite_store.user_points_try_spend_for_command('wxid_atomic', '/christ', 10, 50)
    assert first == (True, 60.0, 10.0, 1)
    assert second == (True, 10.0, 50.0, 2)
    assert third == (False, 10.0, 50.0, 2)
    assert sqlite_store.command_usage_get_count('wxid_atomic', '/christ') == 2


def test_christ_is_enabled_for_anime_names_and_stable_orchard_id():
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    for group in ('26T&M动漫社招新咨询群', '26果园T&M动漫社', '47799335844@chatroom'):
        features = config['group_features'][group]
        assert features['plugins_enabled'] is True
        assert 'christ' in features['plugin_allowlist']
        assert 'anima_media' in features['plugin_allowlist']
