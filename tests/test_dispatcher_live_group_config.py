"""Group route switches refresh without requiring a bot restart."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_dispatcher(monkeypatch):
    package = types.ModuleType('core')
    package.__path__ = [str(ROOT / 'core')]
    monkeypatch.setitem(sys.modules, 'core', package)
    spec = importlib.util.spec_from_file_location('dispatcher_live_reload_test', ROOT / 'core' / 'dispatcher.py')
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Dispatcher


def write_config(path, plugins_enabled, allowlist):
    path.write_text(json.dumps({
        'group_features': {
            '26果园T&M动漫社': {
                'plugins_enabled': plugins_enabled,
                'auto_plugins_enabled': True,
                'llm_enabled': False,
                'plugin_allowlist': allowlist,
            }
        }
    }, ensure_ascii=False), encoding='utf-8')


def test_group_allowlist_refreshes_when_config_file_changes(tmp_path, monkeypatch):
    Dispatcher = load_dispatcher(monkeypatch)
    path = tmp_path / 'config.json'
    write_config(path, False, ['sleep'])
    dispatcher = Dispatcher()
    dispatcher._group_config_path = str(path)
    dispatcher._group_config_mtime_ns = None
    dispatcher.config = {'group_features': {'26果园T&M动漫社': {
        'plugins_enabled': False, 'auto_plugins_enabled': True, 'plugin_allowlist': ['sleep']}}}

    assert dispatcher._group_plugin_allowlist('26果园T&M动漫社') == {'sleep'}
    assert dispatcher._group_feature_enabled('26果园T&M动漫社', 'plugins_enabled') is False

    write_config(path, True, ['sleep', 'christ', 'anima_media'])
    current = os.stat(path).st_mtime_ns
    os.utime(path, ns=(current + 1_000_000_000, current + 1_000_000_000))

    assert dispatcher._group_plugin_allowlist('26果园T&M动漫社') == {'sleep', 'christ', 'anima_media'}
    assert dispatcher._group_feature_enabled('26果园T&M动漫社', 'plugins_enabled') is True


def test_invalid_live_config_keeps_last_good_group_routes(tmp_path, monkeypatch):
    Dispatcher = load_dispatcher(monkeypatch)
    path = tmp_path / 'config.json'
    write_config(path, True, ['christ'])
    dispatcher = Dispatcher()
    dispatcher._group_config_path = str(path)
    dispatcher._group_config_mtime_ns = None
    dispatcher.config = {}
    assert dispatcher._group_plugin_allowlist('26果园T&M动漫社') == {'christ'}

    path.write_text('{broken', encoding='utf-8')
    current = os.stat(path).st_mtime_ns
    os.utime(path, ns=(current + 1_000_000_000, current + 1_000_000_000))
    assert dispatcher._group_plugin_allowlist('26果园T&M动漫社') == {'christ'}
