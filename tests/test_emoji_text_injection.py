"""Offline contracts for /emoji source-preserving injection and repair."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module():
    spec = importlib.util.spec_from_file_location("emoji_plugin_contract_test", ROOT / "plugins" / "emoji.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


module = load_module()
SOURCE = "\u8fd9\u671f\u592a\u79bb\u8c31\u4e86\uff0c\u6211\u6839\u672c\u6ca1\u770b\u61c2\uff01\n\u4f46\u4f60\u5c45\u7136\u8fd8\u5728\u7ee7\u7eed\u53d1\uff1f\uff1f"
VALID = "\u8fd9\u671f\U0001f62d\u592a\u79bb\u8c31\U0001f92f\u4e86\uff0c\U0001f974\u6211\u6839\u672c\u6ca1\u770b\u61c2\U0001f644\uff01\U0001f631\n\u4f46\U0001f62d\u4f60\u5c45\u7136\u8fd8\u5728\u7ee7\u7eed\u53d1\uff1f\uff1f"


def test_validator_rejects_single_emoji_and_missing_original():
    valid, reason = module._validate_injection(SOURCE, "\U0001f62d")
    assert valid is False
    assert "source" in reason


def test_validator_rejects_unchanged_source_as_too_sparse():
    valid, reason = module._validate_injection(SOURCE, SOURCE)
    assert valid is False
    assert "too few" in reason


def test_validator_accepts_multiple_insertions_with_exact_source():
    valid, reason = module._validate_injection(SOURCE, VALID)
    assert valid is True, reason
    assert module._emoji_count(VALID) >= module._minimum_added_emojis(SOURCE)


def test_fallback_keeps_source_and_distributes_multiple_emoji():
    required = module._minimum_added_emojis(SOURCE)
    repaired = module._fallback_inject(SOURCE, ["\U0001f62d"], required)
    valid, reason = module._validate_injection(SOURCE, repaired)
    assert valid is True, reason
    assert module._strip_emojis(repaired) == module._strip_emojis(SOURCE)
    assert module._emoji_count(repaired) >= required
    assert required >= 3


def test_handle_retries_then_uses_safe_fallback_instead_of_sending_one_emoji(monkeypatch):
    calls = []

    def fake_model(source, *, previous=None, required=None):
        calls.append({"source": source, "previous": previous, "required": required})
        return "\U0001f62d"

    monkeypatch.setattr(module, "get_llm_config", lambda: {"enabled": True})
    monkeypatch.setattr(module, "_call_model", fake_model)
    reply = module.handle(SOURCE, {"group": "test-group"})
    assert isinstance(reply, dict)
    assert len(calls) == 2
    assert calls[0]["previous"] is None
    assert calls[1]["previous"] == "\U0001f62d"
    assert module._validate_injection(SOURCE, reply["content"])[0] is True
    assert reply["preserve_text"] is True


def test_handle_uses_local_fallback_when_entire_model_pool_fails(monkeypatch):
    def model_raises(*args, **kwargs):
        raise RuntimeError('429 rate limit')

    monkeypatch.setattr(module, 'get_llm_config', lambda: {'enabled': True})
    monkeypatch.setattr(module, '_call_model', model_raises)
    reply = module.handle(SOURCE, {'group': 'test-group'})
    assert isinstance(reply, dict)
    assert module._validate_injection(SOURCE, reply['content'])[0] is True
    assert '429' not in reply['content']
