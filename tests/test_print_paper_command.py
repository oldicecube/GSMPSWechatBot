"""Paper refill is handled by PrintServer, with no competing chat response."""
import importlib.util
import sys
import types
from pathlib import Path


def test_print_refill_command_stays_silent_before_other_dispatch(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    package = types.ModuleType('core')
    package.__path__ = [str(root / 'core')]
    monkeypatch.setitem(sys.modules, 'core', package)
    activity = types.ModuleType('core.plugin_activity')
    activity.legacy_plugin_scope = None
    activity.tag_plugin_result = None
    monkeypatch.setitem(sys.modules, 'core.plugin_activity', activity)
    spec = importlib.util.spec_from_file_location('paper_command_dispatcher', root / 'core/dispatcher.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dispatcher = module.Dispatcher()
    for group in ['43980018580@chatroom', '奶龙之家']:
        for sender in ['wxid_0x1whr7w1tmv22', 'ordinary_user']:
            assert dispatcher.dispatch('/reset', '', {'platform': 'wechat', 'content': '/reset',
                'group': group, 'senderUsername': sender}) is None
