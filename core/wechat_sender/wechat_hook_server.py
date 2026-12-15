# -*- coding: utf-8 -*-
"""
微信消息 HTTP Hook 接口
版本：v1.0.0
创建日期：2026-03-08
功能：提供 HTTP 接口接收 POST 请求来发送微信消息
"""

import json
import logging
from contextlib import nullcontext
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from time import sleep
from urllib.parse import urlparse, parse_qs
from typing import Dict, Any, Optional
import threading
import hashlib
import uuid

import win32gui  # retained for existing health-probe integrations

from core.wechat_sender.wechat_sender_v3 import WeChatSenderV3
from core.wechat_sender.send_queue import PrioritySendQueue, SendQueueClosed
from core.wechat_sender.mention_markup import MentionMarkupError

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Process-wide listener state. The bot starts this once and senders reuse it.
_httpd_lock = threading.RLock()
_httpd = None
_send_queue = None
_send_queue_lock = threading.RLock()


class PersistentHTTPServer(ThreadingMixIn, HTTPServer):
    """Concurrent HTTP front-end backed by one serialized UI worker."""

    allow_reuse_address = True
    daemon_threads = True
    block_on_close = True


class WeChatHookHandler(BaseHTTPRequestHandler):
    """微信 Hook HTTP 请求处理器"""
    
    # 类级别的发送器实例（延迟初始化）
    _sender = None
    _sender_lock = threading.Lock()
    _sender_config = {}
    _last_send_ok = None
    
    def log_message(self, format, *args):
        """重写日志记录方法，不记录请求日志"""
        pass

    @classmethod
    def _get_sender(cls) -> WeChatSenderV3:
        """Return the process-wide sender shared by HTTP handlers and idle hooks."""
        if cls._sender is None:
            with cls._sender_lock:
                if cls._sender is None:
                    cls._sender = WeChatSenderV3(cls._sender_config)
        return cls._sender

    def _submit_send(self, operation, data, kind):
        """Run one UI operation through the process-wide priority queue."""
        with _send_queue_lock:
            queue = _send_queue
        if queue is None:
            raise RuntimeError("send queue is not running")

        source = str(data.get("source") or data.get("origin") or "bot").strip().lower()
        if str(data.get("kind") or kind).strip().lower() == "bulk-image":
            source = PrioritySendQueue.BULK_SOURCE
        # The Print Server marks task/payment-result notifications explicitly.
        # Keep a compatibility fallback for older callers that only provided kind.
        is_print = source in {"print", "printing", "print-server", "print_server"}
        if not is_print:
            is_print = str(data.get("kind") or kind).strip().lower() in {"task", "payment-result", "payment_result", "print"}
        if source == PrioritySendQueue.BULK_SOURCE:
            priority = PrioritySendQueue.BULK_PRIORITY
        elif is_print:
            priority = PrioritySendQueue.PRINT_PRIORITY
        else:
            try:
                priority = max(PrioritySendQueue.NORMAL_PRIORITY, int(data.get("priority", PrioritySendQueue.NORMAL_PRIORITY)))
            except (TypeError, ValueError):
                priority = PrioritySendQueue.NORMAL_PRIORITY
        logger.info("queue %s source=%s priority=%s pending=%s", kind, source, priority, queue.pending)
        try:
            def tracked_operation():
                try:
                    result = operation()
                    type(self)._last_send_ok = bool(result.get('ok')) if isinstance(result, dict) else bool(result)
                    return result
                except BaseException:
                    type(self)._last_send_ok = False
                    raise
            account = str(data.get('account_id') or 'default')
            recipient = data.get('recipient_id') or data.get('group_id')
            target_key = ('wechat', account, 'id' if recipient else 'name', str(recipient or data.get('target')))
            fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
            return queue.submit(tracked_operation, priority=priority, source=source,
                                target=target_key, request_id=data.get('request_id'), fingerprint=fingerprint)
        except SendQueueClosed:
            raise RuntimeError("send queue is closed")
    
    def _send_cors_headers(self):
        """发送 CORS 跨域头"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
    
    def do_OPTIONS(self):
        """处理 OPTIONS 预检请求"""
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()
    
    def do_POST(self):
        from core.wechat_sender.http_jobs import prepare_send
        prepared = []
        try:
            route = urlparse(self.path).path.strip('/')
            if route not in {'wxSend', 'wxSend/batch', 'queue/cancel'}:
                self._send_error_response('Unknown endpoint', status_code=404)
                return
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 4 * 1024 * 1024:
                raise ValueError('Request body is empty or exceeds 4 MiB')
            data = json.loads(self.rfile.read(length).decode('utf-8'))
            if not isinstance(data, dict):
                raise ValueError('JSON body must be an object')
            if route == 'queue/cancel':
                with _send_queue_lock:
                    queue = _send_queue
                ok = bool(queue and queue.cancel(str(data.get('request_id') or '')))
                self._send_success_response({'status': 'success' if ok else 'not_pending', 'cancelled': ok})
                return
            data.setdefault('request_id', str(uuid.uuid4()))
            if not isinstance(data['request_id'], str) or len(data['request_id']) > 200:
                raise ValueError('Invalid request_id')
            operations = data.get('operations') if route == 'wxSend/batch' else [data]
            if not isinstance(operations, list) or not 1 <= len(operations) <= 100:
                raise ValueError('Batch must contain between 1 and 100 operations')
            defaults = {k: v for k, v in data.items() if k != 'operations'}
            for op in operations:
                if not isinstance(op, dict):
                    raise ValueError('Each operation must be an object')
                for key in ('target', 'account_id', 'recipient_id'):
                    if key in op and key in defaults and str(op[key]) != str(defaults[key]):
                        raise ValueError('Batch routing metadata must be consistent')
                prepared.append(prepare_send({**defaults, **op}))
            # One batch is one non-interleavable UI transaction, one target.
            if len({job.target for job in prepared}) != 1:
                raise ValueError('One batch must address exactly one conversation')
            data['target'] = prepared[0].target
            sender = self._get_sender()
            batch_transaction = getattr(sender, 'batch_transaction', None)
            def execute():
                results = []
                # The legacy Win+D sender has no transaction context. The HTTP
                # queue remains the serialization boundary; callers that do
                # expose one can still group additional preflight work.
                transaction = batch_transaction() if callable(batch_transaction) else nullcontext()
                with transaction:
                    for job in prepared:
                        result = job.execute(sender)
                        results.append(result)
                        if not result['ok']:
                            break
                return {'ok': len(results) == len(prepared) and all(r['ok'] for r in results),
                        'results': results}

            result = self._submit_send(execute, data, prepared[0].kind)
            payload = {'status': 'success' if result['ok'] else 'failed',
                       'request_id': data['request_id'], **result}
            if len(prepared) == 1 and result['results']:
                payload['display_content'] = result['results'][0]['display_content']
            if not result['ok']:
                payload['error'] = result['results'][-1]['error']
                if result['results'][-1].get('delivery', {}).get('submitted'):
                    payload['status'] = 'uncertain'
            self.send_response(200 if result['ok'] else 409)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self._send_cors_headers()
            self.end_headers()
            self._write_json_body(payload)
        except (ValueError, MentionMarkupError) as exc:
            self._send_error_response('Invalid send request', str(exc), status_code=400)
        except Exception as exc:
            logger.exception('Send request failed')
            self._send_error_response('Send request failed', str(exc), status_code=503)
        finally:
            for job in prepared:
                try:
                    job.cleanup()
                except OSError:
                    logger.warning('Failed to remove owned download', exc_info=True)

    def do_GET(self):
        """处理 GET 请求（用于测试）"""
        try:
            parsed_path = urlparse(self.path)
            
            # Read-only health probe; never focuses a window or sends a message.
            if parsed_path.path.strip('/') == 'sender/status':
                with _send_queue_lock:
                    queue = _send_queue
                state = queue.snapshot() if queue is not None else {"closed": True}
                ready = not state['closed'] and self._get_sender().readiness()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self._write_json_body({"service": "wxsendhook", **state,
                                       "wechatReady": bool(ready), "lastSendOk": self._last_send_ok,
                                       "backend": "pyautogui-win-d", "targetVerification": False,
                                       "screenshots": False, "nativeVoice": True,
                                       "voiceInputMode": "foreground-left-shift",
                                       "voiceDeliveryVerification": False})
                return
            # Safe policy check used before a bulk sender starts: no desktop/UI.
            if parsed_path.path.strip('/') == 'queue/status':
                with _send_queue_lock:
                    queue = _send_queue
                if queue is None:
                    self._send_error_response("send queue is not running", status_code=503)
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self._write_json_body({"service": "wxsendhook", **queue.snapshot()})
                return

            # /voice/status 路径：虚拟麦克风注入器状态
            if parsed_path.path.strip('/') == 'voice/status':
                from core.wechat_sender.virtual_mic import VirtualMicInjector
                sender = self._get_sender()
                injector = VirtualMicInjector(
                    playback_device=sender.voice_playback_device,
                    capture_device=sender.voice_capture_device,
                )
                result = {
                    "service": "WeChat Voice Status API",
                    "dry_run": os.environ.get('WECHAT_SENDER_DRY_RUN', '0') == '1',
                    "input_mode": "foreground-left-shift",
                    "delivery_verification": False,
                    "virtual_mic": injector.describe(),
                }
                self.send_response(200 if injector.is_available() else 503)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self._write_json_body(result)
                return

            # Diagnostic reads must never change the active conversation.
            if parsed_path.path.strip('/') == 'test':
                sender = self._get_sender()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.end_headers()
                self._write_json_body({'service': 'WeChat background sender',
                                       'wechatReady': sender.readiness(),
                                       'details': sender.get_debug_info()})
                return

            # 其他路径返回 404
            self._send_error_response("未找到请求的资源", f"未知路径：{parsed_path.path}")
        
        except Exception as e:
            logger.error(f"处理 GET 请求失败：{e}", exc_info=True)
            self._send_error_response("服务器内部错误", str(e), status_code=500)
    
    def _write_json_body(self, payload: Dict[str, Any]):
        """Write a response while treating a client disconnect as non-fatal.

        WinError 10053/10054 and BrokenPipeError mean the HTTP peer closed the
        connection while the bot was still producing its response. This is a
        transport-side secondary error, not an indication that the WeChat or
        LLM operation failed, so avoid a noisy traceback and return to the
        request loop.
        """
        try:
            self.wfile.write(json.dumps(payload, ensure_ascii=False).encode('utf-8'))
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError) as exc:
            logger.info("HTTP client disconnected before response was written: %s", exc)
        except OSError as exc:
            if getattr(exc, "winerror", None) in {10053, 10054}:
                logger.info("HTTP client disconnected before response was written: %s", exc)
                return
            raise

    def _send_success_response(self, data: Dict[str, Any]):
        """发送成功的 JSON 响应"""
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self._send_cors_headers()
        self.end_headers()
        
        response = {
            **data
        }
        self._write_json_body(response)
    
    def _send_error_response(self, error: str, details: str = None, status_code: int = 400):
        """发送错误的 JSON 响应"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self._send_cors_headers()
        self.end_headers()
        
        response = {
            "code": 1,
            "error": error
        }
        if details:
            response["details"] = details
        
        self._write_json_body(response)


def run_server(
    host: str = 'localhost',
    port: int = 9999,
    config: Dict[str, Any] = None,
    ready_event: Optional[threading.Event] = None,
    startup_state: Optional[Dict[str, Any]] = None,
):
    """Run the process-wide wxSend listener until explicit shutdown.

    The startup wrapper waits for ``ready_event`` so a started thread is not
    mistaken for a successfully bound HTTP socket.
    """
    global _httpd, _send_queue
    WeChatHookHandler._sender_config = config if isinstance(config, dict) else {}
    queue = PrioritySendQueue()
    def _configured_idle_account(raw_config):
        raw_config = raw_config if isinstance(raw_config, dict) else {}
        # Accept the two historical names and the optional sender section, but
        # always prefer the explicitly documented current_wechat value.
        candidates = [
            raw_config.get("current_wechat"),
            raw_config.get("current_wx_account"),
            (raw_config.get("wechat_sender") or {}).get("current_wechat")
            if isinstance(raw_config.get("wechat_sender"), dict) else None,
            (raw_config.get("wechat_sender") or {}).get("current_wx_account")
            if isinstance(raw_config.get("wechat_sender"), dict) else None,
        ]
        for value in candidates:
            value = str(value or "").strip()
            if value:
                return value
        return ""

    idle_account = _configured_idle_account(config)
    sender_section = config.get("wechat_sender") if isinstance(config, dict) and isinstance(config.get("wechat_sender"), dict) else {}
    # Restore after the serialized idle grace period unless explicitly disabled.
    auto_restore_idle = bool(sender_section.get('auto_restore_idle',
        sender_section.get('restore_idle_account',
            config.get('auto_restore_idle', True) if isinstance(config, dict) else True)))

    def _restore_idle_account():
        logger.info("send queue idle callback fired; target_account=%r", idle_account)
        print(f"[WX SEND IDLE] queue empty; switching chat to {idle_account!r}", flush=True)
        if not idle_account:
            logger.warning("send queue idle callback skipped: no current_wechat/current_wx_account configured")
            return
        try:
            sender = WeChatHookHandler._get_sender()
            ok = bool(sender.switch_chat(idle_account))
            if ok:
                logger.info("send queue idle: switched chat to %r", idle_account)
                print(f"[WX SEND IDLE] switched chat to {idle_account!r}", flush=True)
            else:
                logger.warning("send queue idle: failed to switch chat to %r", idle_account)
                print(f"[WX SEND IDLE] switch failed for {idle_account!r}", flush=True)
        except Exception as exc:
            logger.exception("send queue idle switch failed target=%r", idle_account)
            print(f"[WX SEND IDLE] switch exception: {type(exc).__name__}: {exc}", flush=True)

    logger.info(
        "send queue configured idle target=%r codepoints=%s",
        idle_account,
        [hex(ord(ch)) for ch in idle_account],
    )
    if idle_account and auto_restore_idle:
        queue.set_idle_callback(_restore_idle_account)
    elif idle_account:
        logger.info("automatic idle chat restoration disabled; set wechat_sender.auto_restore_idle=true to opt in")
    queue.start()
    with _send_queue_lock:
        _send_queue = queue
    logger.info("send queue started; idle_target=%r auto_restore_idle=%s", idle_account, auto_restore_idle)
    server_address = (host, port)
    httpd = None
    try:
        logger.info("starting persistent WeChat Hook HTTP service...")
        httpd = PersistentHTTPServer(server_address, WeChatHookHandler)
        with _httpd_lock:
            _httpd = httpd
        if startup_state is not None:
            startup_state["bound"] = True
        if ready_event is not None:
            ready_event.set()

        logger.info("persistent WeChat Hook HTTP service is ready on %s:%s", host, port)
        httpd.serve_forever(poll_interval=0.5)
    except Exception as exc:
        if startup_state is not None:
            startup_state["error"] = exc
        if ready_event is not None:
            ready_event.set()
        logger.error("WeChat Hook HTTP service stopped: %s", exc, exc_info=not isinstance(exc, OSError))
    finally:
        with _send_queue_lock:
            active_queue = _send_queue
            _send_queue = None
        if active_queue is not None:
            try:
                active_queue.stop(drain=True)
            except Exception:
                logger.exception("failed to drain send queue during shutdown")
        with _httpd_lock:
            if _httpd is httpd:
                _httpd = None
        if httpd is not None:
            try:
                httpd.server_close()
            except Exception:
                logger.debug("failed to close WeChat Hook HTTP service", exc_info=True)
        logger.info("persistent WeChat Hook HTTP service closed")


def shutdown_server() -> None:
    """Request shutdown; the run thread performs the final close."""
    with _httpd_lock:
        httpd = _httpd
    if httpd is not None:
        httpd.shutdown()


def main():
    """主程序入口"""
    import sys
    
    # 默认配置
    default_host = '0.0.0.0'  # 绑定所有网络接口，支持本地和局域网访问
    default_port = 9999
    
    # 解析命令行参数
    host = default_host
    port = default_port
    
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"无效的端口号：{sys.argv[1]}")
            sys.exit(1)
    
    if len(sys.argv) > 2:
        host = sys.argv[2]
    
    # 启动服务器
    run_server(host, port)


if __name__ == "__main__":
    main()
