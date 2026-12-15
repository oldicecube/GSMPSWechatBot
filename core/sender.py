import os
import random
import threading
import time
from contextlib import nullcontext

import requests
from mcrcon import MCRcon


SEND_DELAY_CONFIG = {
    "enabled": False,
    "min_seconds": 0.0,
    "max_seconds": 0.0
}

# Optional observers are kept outside the LLM layer so every successfully
# delivered Bot text (including plugin output) can be counted consistently.
_SEND_LISTENER_LOCK = threading.RLock()
_SEND_LISTENERS = {}

# 全局发送互斥锁：串行化所有发送（文本/文件/语音/RCON），
# 防止多个线程/发送路径同时操作微信窗口（切群、点击、键盘注入、语音 Shift 长按）造成冲突。
_SEND_LOCK = threading.RLock()


def register_send_listener(name, callback):
    """Register or replace a best-effort listener for successful sends."""
    key = str(name or "").strip()
    if not key:
        return False
    with _SEND_LISTENER_LOCK:
        if callable(callback):
            _SEND_LISTENERS[key] = callback
        else:
            _SEND_LISTENERS.pop(key, None)
    return True


def _notify_send_listeners(target, mode, content=None, file_path=None):
    from src.common.message_provenance import plugin_execution
    execution = plugin_execution.get() or {}
    if execution:
        execution['delivered'] = True
    callback = execution.get('on_delivery')
    if callable(callback):
        try:
            callback(execution, target=target, mode=mode, content=content, file_path=file_path)
        except Exception as exc:
            print(f'[PLUGIN DELIVERY RECORD ERROR] {type(exc).__name__}: {exc}')
    with _SEND_LISTENER_LOCK:
        listeners = list(_SEND_LISTENERS.values())
    for callback in listeners:
        try:
            callback(target=target, mode=mode, content=content, file_path=file_path)
        except Exception as exc:
            print(f"[SEND LISTENER ERROR] {exc}")


# =========================
# 🚫 内容合法性检查（核心）
# =========================
def _is_invalid_content(content):
    if content is None:
        return True

    if isinstance(content, str):
        c = content.strip().lower()

        # 拦截“伪空内容”
        if c in ("none", "null", "undefined", ""):
            return True

    return False


# =========================
# 🧠 文本处理
# =========================
def _normalize_content(content):
    if content is None:
        return ""

    content = str(content)

    # 再次兜底防止 "None" 漏网
    if content.strip().lower() in ("none", "null", "undefined"):
        return ""

    return content.replace("\r\n", "\n").replace("\r", "\n")


def configure(config=None):
    delay_cfg = (config or {}).get("send_delay", {}) or {}

    enabled = bool(delay_cfg.get("enabled", False))

    try:
        min_seconds = float(delay_cfg.get("min_seconds", 0))
    except Exception:
        min_seconds = 0.0

    try:
        max_seconds = float(delay_cfg.get("max_seconds", 0))
    except Exception:
        max_seconds = 0.0

    min_seconds = max(0.0, min_seconds)
    max_seconds = max(0.0, max_seconds)

    if max_seconds < min_seconds:
        min_seconds, max_seconds = max_seconds, min_seconds

    SEND_DELAY_CONFIG["enabled"] = enabled
    SEND_DELAY_CONFIG["min_seconds"] = min_seconds
    SEND_DELAY_CONFIG["max_seconds"] = max_seconds


def preview_delay_seconds(mode="wechat_text"):
    if mode not in ("wechat_text", "wechat_file", "wechat_voice"):
        return 0.0

    if not SEND_DELAY_CONFIG["enabled"]:
        return 0.0

    min_seconds = SEND_DELAY_CONFIG["min_seconds"]
    max_seconds = SEND_DELAY_CONFIG["max_seconds"]

    if max_seconds <= 0:
        return 0.0

    if min_seconds == max_seconds:
        return min_seconds

    return random.uniform(min_seconds, max_seconds)


def _apply_send_delay(mode, delay_seconds=None):
    actual_delay = delay_seconds
    if actual_delay is None:
        actual_delay = preview_delay_seconds(mode)

    try:
        actual_delay = float(actual_delay)
    except Exception:
        actual_delay = 0.0

    actual_delay = max(0.0, actual_delay)

    if actual_delay > 0:
        print(f"[SEND DELAY] mode={mode}, sleep={actual_delay:.3f}s")
        time.sleep(actual_delay)

    return actual_delay


# =========================
# 💬 统一发送入口
# =========================
def send(target, content=None, file_path=None, mode="wechat_text", rcon=None, delay_seconds=None, duration=None, voice_start=None, preserve_text=False, resolve_mentions=False, group_id=None, native_segments=None, source_platform=None, operations=None, request_id=None, account_id=None, recipient_id=None):
    """
    mode:
        wechat_text
        wechat_file
        wechat_voice
        rcon
    """

    from src.common.message_provenance import plugin_execution
    execution = plugin_execution.get() or {}
    if mode.startswith('wechat_'):
        platform = source_platform or execution.get('platform') or ('qq' if str(target).startswith('qq:') else 'wechat')
        if str(target).startswith('qq:') and platform != 'qq':
            return False, 'Explicit QQ destination cannot use another platform sender'
        if platform == 'qq':
            if mode == 'wechat_batch':
                return False, 'WeChat batches cannot be routed through QQ'
            from core.shell_platform_bridge import context_for_target, send_output_sync
            context = execution.get('context')
            if not context and str(target).startswith('qq:'):
                try:
                    context = context_for_target(target)
                except ValueError:
                    return False, 'Invalid explicit QQ target'
            if not context:
                return False, 'QQ shell output requires its original native context'
            return send_output_sync(context, target=target, content=content, file_path=file_path,
                                    mode=mode, native_segments=native_segments)
        if platform != 'wechat' or (execution.get('platform') and execution['platform'] != platform):
            return False, 'Source platform does not match shell sender'
        if str(target).endswith('@chatroom'):
            from src.platform_io.chat_features import context_override
            context = {**(execution.get('context') or {}), 'platform':'wechat',
                       'group_id':str(target), 'sessionId':str(target)}
            if context_override(context, 'plugins_enabled' if execution.get('plugin_id') else 'llm_enabled') is False:
                return False, 'Group feature is disabled in MaiBot WebUI'
    # wxSend's single UI worker owns serialization. Do not hold the caller
    # lock while waiting for HTTP: other requests must reach its live queue.
    with (nullcontext() if mode.startswith('wechat_') else _SEND_LOCK):
        try:
            if str(os.environ.get("MAIBOT_INTERCEPT_SEND", "")).strip().lower() in {"1", "true", "yes", "on"} and mode.startswith("wechat_"):
                print(f"[SEND INTERCEPT] target={target} mode={mode}", flush=True)
                return True, "intercepted by MAIBOT_INTERCEPT_SEND"

            # =========================
            # 🚨 全局拦截（修复版）
            # =========================
            if mode in ("wechat_text", "rcon") and _is_invalid_content(content):
                print("[SEND BLOCK] invalid content -> blocked")
                return False, "invalid content"

            # =========================
            # 💬 微信文本
            # =========================
            if mode == "wechat_text":
                content = str(content) if preserve_text else _normalize_content(content)

                if not content.strip():
                    print("[SEND BLOCK] empty content after normalize")
                    return False, "empty content"

                _apply_send_delay(mode, delay_seconds=delay_seconds)
                result = (
                    _send_wechat_text(target, content, preserve_text=True, resolve_mentions=resolve_mentions, group_id=group_id, native_segments=native_segments)
                    if preserve_text else _send_wechat_text(target, content)
                )
                if result and result[0]:
                    _notify_send_listeners(target, mode, content=content)
                return result

            if mode == 'wechat_batch':
                if not isinstance(operations, list) or not operations:
                    return False, 'batch operations are required'
                payloads = []
                for operation in operations:
                    op = dict(operation)
                    kind = op.pop('mode', None)
                    if kind == 'wechat_text':
                        text = op.pop('content', '')
                        if _is_invalid_content(text):
                            return False, 'invalid batch text'
                        op['content'] = str(text) if op.get('preserve_text') else _normalize_content(text)
                    elif kind in ('wechat_file', 'wechat_voice'):
                        path = op.pop('file_path', '')
                        if not path or not os.path.isfile(path):
                            return False, 'batch media file does not exist'
                        op['voice' if kind == 'wechat_voice' else 'file'] = path
                    else:
                        return False, 'unsupported batch operation'
                    op['target'] = target
                    payloads.append(op)
                import uuid
                payload = {'target': target, 'operations': payloads,
                           'request_id': request_id or str(uuid.uuid4())}
                if group_id:
                    payload['group_id'] = group_id
                if account_id:
                    payload['account_id'] = account_id
                if recipient_id:
                    payload['recipient_id'] = recipient_id
                response = requests.post('http://localhost:9999/wxSend/batch', json=payload, timeout=180)
                data = response.json()
                for operation, outcome in zip(operations, data.get('results', [])):
                    if outcome.get('ok'):
                        _notify_send_listeners(target, operation['mode'], content=operation.get('content'),
                                               file_path=operation.get('file_path'))
                return (True, None) if response.ok and data.get('ok') else (False, data.get('error') or 'batch failed')

            # =========================
            # 📁 微信文件
            # =========================
            if mode == "wechat_file":
                _apply_send_delay(mode, delay_seconds=delay_seconds)
                result = _send_wechat_file(target, file_path)
                if result and result[0]:
                    _notify_send_listeners(target, mode, file_path=file_path)
                return result

            # =========================
            # 🎙️ 微信语音（注入虚拟麦克风）
            # =========================
            if mode == "wechat_voice":
                if _is_invalid_content(file_path):
                    print("[SEND BLOCK] invalid voice file -> blocked")
                    return False, "invalid voice file"
                _apply_send_delay(mode, delay_seconds=delay_seconds)
                result = _send_wechat_voice(target, file_path, duration, voice_start)
                if result and result[0]:
                    _notify_send_listeners(target, mode, file_path=file_path)
                return result

            # =========================
            # 🟢 RCON
            # =========================
            if mode == "rcon":
                if _is_invalid_content(content):
                    return False, "invalid content"

                return _send_rcon(content, rcon)

            return False, "unknown mode"

        except Exception as e:
            return False, str(e)


    # =========================
    # 💬 微信文本
    # =========================
def _post_wechat_hook(data, timeout):
    """Send one request and preserve the Hook's real success/failure result."""
    response = requests.post(
        "http://localhost:9999/wxSend",
        json=data,
        timeout=timeout,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if response.status_code >= 400:
        detail = ""
        if isinstance(payload, dict):
            detail = str(payload.get("details") or payload.get("detail") or payload.get("error") or payload.get("message") or "").strip()
        if not detail:
            detail = str(getattr(response, "text", "") or "").strip()[:500]
        return False, f"HTTP {response.status_code}: {detail or 'wechat hook rejected the send'}"
    if isinstance(payload, dict) and payload.get("status") not in (None, "success"):
        return False, payload.get("message") or payload.get("error") or "wechat hook rejected the send"
    return True, None


def _send_wechat_text(target, content, preserve_text=False, resolve_mentions=False, group_id=None, native_segments=None):
    payload = {"target": target, "content": content}
    if preserve_text:
        payload["preserve_text"] = True
    if resolve_mentions:
        payload["resolve_mentions"] = True
        payload["group_id"] = group_id
        if native_segments is not None:
            payload["native_segments"] = native_segments
    return _post_wechat_hook(payload, timeout=120)


# =========================
# 📁 微信文件
# =========================
def _send_wechat_file(target, file_path):
    if not file_path:
        return False, "file_path is empty"

    file_path = str(file_path)

    if not os.path.exists(file_path):
        return False, "file not found"

    url = "http://localhost:9999/wxSend"

    data = {
        "target": target,
        "file": file_path
    }

    return _post_wechat_hook(data, timeout=120)


# =========================
# 🎙️ 微信语音
# =========================
def _send_wechat_voice(target, voice_path, duration=None, voice_start=None):
    if not voice_path:
        return False, "voice_path is empty"

    voice_path = str(voice_path)

    if not os.path.exists(voice_path):
        return False, "voice file not found"

    url = "http://localhost:9999/wxSend"

    data = {
        "target": target,
        "voice": voice_path
    }
    if duration is not None:
        try:
            # 支持双精度浮点秒（如 59.5），钳制到 0~60 秒
            # WeChatSenderV3 rejects recordings shorter than one second;
            # VirtualMicInjector pads shorter source audio with silence.
            data["duration"] = max(1.0, min(float(duration), 60.0))
        except (TypeError, ValueError):
            return False, "invalid duration"
    if voice_start is not None:
        try:
            # 起始秒（从音频第 N 秒开始注入），非负
            data["start"] = max(0.0, float(voice_start))
        except (TypeError, ValueError):
            return False, "invalid voice start"

    # 语音注入最长 60 秒 + 群聊切换耗时，超时放宽到 90 秒
    return _post_wechat_hook(data, timeout=120)


# =========================
# 🟢 RCON
# =========================
def _send_rcon(content, rcon):
    if not rcon:
        return False, "missing rcon config"

    host = rcon.get("host")
    port = rcon.get("port")
    password = rcon.get("password")

    if not all([host, port, password]):
        return False, "invalid rcon config"

    with MCRcon(host, password, port) as mcr:
        _send_multiline_rcon(mcr, content)

    return True, None


# =========================
# 🧠 RCON 多行
# =========================
def _send_multiline_rcon(mcr, msg: str):
    if not msg:
        return

    for line in msg.split("\n"):
        line = line.strip()
        if not line:
            continue

        line = line.replace("\\", "\\\\").replace('"', '\\"')

        cmd = f'tellraw @a {{"text":"{line}","color":"green"}}'
        mcr.command(cmd)
