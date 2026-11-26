# -*- coding: utf-8 -*-
"""
个人微信自动发送模块 - 接口版
版本：v3.0.0
创建日期：2025-09-11
功能：基于通用接口的个人微信自动发送功能（WeChat.exe/Weixin.exe）
"""

import logging
import threading
import os
import time
from time import sleep
from typing import Dict, Any

import psutil
import pyautogui
import pyperclip
import win32api
import win32con
import win32gui
import win32process
import win32ts

from core.wechat_sender.message_sender_interface import MessageSenderInterface, MessageSenderFactory
from core.wechat_sender.virtual_mic import VirtualMicInjector, MAX_VOICE_DURATION

# 配置日志
logger = logging.getLogger(__name__)

# 设置 pyautogui 全局配置（必须在任何 pyautogui 操作之前设置）
pyautogui.FAILSAFE = False  # 禁用 fail-safe，防止鼠标移动到角落时触发异常
# pyautogui.PAUSE = 0.1  # 每次操作后的默认暂停时间（秒）

# 语音消息相关常量
VOICE_MAX_DURATION = 60          # 微信语音消息最大时长（秒）
# 微信按住说话快捷键：长按 Shift（按住期间注入音频，注入完成再松开，默认左 Shift）
VOICE_KEY_SHIFT_VK = 0xA0        # VK_LSHIFT 左 Shift
VOICE_KEY_SHIFT_SCAN = 0x2A      # 左 Shift 扫描码
# 按下快捷键后、开始注入前的等待时间（秒）：等微信进入录音状态，避免语音开头被截断
VOICE_PRESS_TO_INJECT_DELAY = 0.5


class WeChatSenderV3(MessageSenderInterface):
    """个人微信发送器 v3.0"""

    def __init__(self, config: Dict[str, Any] = None):
        """初始化个人微信发送器"""
        super().__init__(config)

        # 微信进程和窗口信息
        self.wechat_process = None
        self.wechat_pid = None
        self.wechat_pids = []
        self.main_window_hwnd = None
        # Serialize all WeChat UI operations, including idle chat restoration.
        self._ui_lock = threading.RLock()

        # 默认配置
        self.process_names = ["WeChat.exe", "Weixin.exe", "wechat.exe"]
        self.default_group = config.get('default_group', '文件传输助手') if config else '存储统计报告群'

        # dry-run：拦截所有对微信窗口的真实 UI 操作（用于全流程测试，可配合环境变量 WECHAT_SENDER_DRY_RUN=1）
        self.dry_run = bool((config or {}).get('dry_run', False)) or os.environ.get('WECHAT_SENDER_DRY_RUN', '0') == '1'

        # 语音注入设备从 config.voice_sender 读取；环境变量仍可作为部署时的覆盖项。
        voice_config = (config or {}).get('voice_sender', {})
        if not isinstance(voice_config, dict):
            voice_config = {}
        self.voice_playback_device = voice_config.get('playback_device_name')
        self.voice_capture_device = voice_config.get('capture_device_name')

    def readiness(self) -> bool:
        """Read process/window/session health without activating or changing UI."""
        if self.dry_run:
            return False
        try:
            import ctypes
            pids = {proc.info['pid'] for proc in psutil.process_iter(['pid', 'name'])
                    if str(proc.info.get('name') or '').lower() in {'wechat.exe', 'weixin.exe'}}
            windows = []
            win32gui.EnumWindows(self._enum_windows_callback, windows)
            candidates = [window for window in windows if window['pid'] in pids and
                          ('WeChatMainWndForPC' in window['class'] or
                           window['title'].strip() in ('微信', 'WeChat', 'Weixin'))]
            if not candidates or not self._check_session_active(strict=True):
                return False
            user32 = ctypes.WinDLL('user32', use_last_error=True)
            user32.OpenInputDesktop.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint]
            user32.OpenInputDesktop.restype = ctypes.c_void_p
            user32.CloseDesktop.argtypes = [ctypes.c_void_p]
            desktop = user32.OpenInputDesktop(0, False, 0x0100)
            if not desktop:
                return False
            try:
                user32.GetUserObjectInformationW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]
                desktop_name = ctypes.create_unicode_buffer(256)
                needed = ctypes.c_uint()
                if not user32.GetUserObjectInformationW(desktop, 2, desktop_name, ctypes.sizeof(desktop_name), ctypes.byref(needed)) or desktop_name.value.casefold() != 'default':
                    return False
                user32.IsHungAppWindow.argtypes = [ctypes.c_void_p]
                return any(not user32.IsHungAppWindow(window['hwnd']) for window in candidates)
            finally:
                user32.CloseDesktop(desktop)
        except Exception:
            logger.exception('WeChat sender readiness check failed')
            return False

    def initialize(self) -> bool:
        """初始化个人微信发送器"""
        try:
            logger.info("初始化个人微信发送器...")

            # 查找微信进程
            if not self.find_target_process():
                if self.dry_run:
                    logger.info("[dry-run] 未检测到微信进程，dry-run 模式下继续（不操作微信）")
                else:
                    logger.error("未找到个人微信进程")
                    return False

            # 查找微信窗口
            if not self._find_wechat_windows():
                if self.dry_run:
                    logger.info("[dry-run] 未检测到微信窗口，dry-run 模式下继续（不操作微信）")
                else:
                    logger.error("未找到个人微信窗口")
                    return False

            self.is_initialized = True
            logger.info("个人微信发送器初始化成功")
            return True

        except Exception as e:
            logger.error(f"初始化个人微信发送器失败: {e}")
            return False

    def find_target_process(self) -> bool:
        """查找个人微信进程"""
        try:
            wechat_processes = []
            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                try:
                    proc_name = proc.info['name']
                    if any(name.lower() in proc_name.lower() for name in self.process_names):
                        wechat_processes.append(proc)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            if not wechat_processes:
                logger.error("未找到个人微信进程，请先启动微信")
                return False

            # 选择第一个微信进程
            self.wechat_process = wechat_processes[0]
            self.wechat_pid = self.wechat_process.pid
            self.wechat_pids = [proc.pid for proc in wechat_processes]
            logger.info(f"找到个人微信进程 PID: {self.wechat_pid}")
            return True

        except Exception as e:
            logger.error(f"查找个人微信进程失败: {e}")
            return False

    @staticmethod
    def _window_area(hwnd) -> int:
        """窗口可视面积（用于在多个候选窗口中挑主窗口）。"""
        try:
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            width, height = right - left, bottom - top
            return max(0, width) * max(0, height)
        except Exception:
            return 0

    def _find_wechat_windows(self) -> bool:
        """查找个人微信窗口

        微信 4.x 主窗口类名是 Qt51514QWindowIcon，不再有 WeChatMainWndForPC。
        仅靠「第一个有标题的窗口」容易选到提示气泡/悬浮窗，SetForegroundWindow 会
        报 1400（句柄无效）。这里按「经典类名 > 已知主窗口标题 > 可视面积最大」排序。
        """
        try:
            if not self.wechat_pid:
                logger.error("请先查找个人微信进程")
                return False

            # 枚举所有窗口
            windows_list = []
            win32gui.EnumWindows(self._enum_windows_callback, windows_list)

            # 查找属于微信进程的窗口
            wechat_windows = [w for w in windows_list if w['pid'] in self.wechat_pids]

            if not wechat_windows:
                logger.error("未找到个人微信窗口")
                return False

            # 1) 经典微信主窗口类名
            main_windows = [w for w in wechat_windows if 'WeChatMainWndForPC' in w['class']]
            if main_windows:
                chosen = max(main_windows, key=lambda w: self._window_area(w['hwnd']))
                self.main_window_hwnd = chosen['hwnd']
                logger.info(f"找到个人微信主窗口: {chosen['title']}")
                return True

            # 2) 微信 4.x：标题为「微信 / WeChat」的 Qt 窗口
            titled_windows = [w for w in wechat_windows if w['title'].strip()]
            preferred = [w for w in titled_windows
                         if w['title'].strip() in ('微信', 'WeChat', 'Weixin')]
            if preferred:
                chosen = max(preferred, key=lambda w: self._window_area(w['hwnd']))
                self.main_window_hwnd = chosen['hwnd']
                logger.info(f"找到个人微信主窗口(Qt): {chosen['title']} class={chosen['class']}")
                return True

            # 3) 备选：可视面积最大的有标题窗口
            if titled_windows:
                chosen = max(titled_windows, key=lambda w: self._window_area(w['hwnd']))
                self.main_window_hwnd = chosen['hwnd']
                logger.info(f"使用备选个人微信窗口: {chosen['title']} class={chosen['class']}")
                return True

            logger.error("无法确定个人微信主窗口")
            return False

        except Exception as e:
            logger.error(f"查找个人微信窗口失败: {e}")
            return False

    def _enum_windows_callback(self, hwnd, windows_list):
        """枚举窗口回调函数"""
        if win32gui.IsWindowVisible(hwnd):
            window_text = win32gui.GetWindowText(hwnd)
            class_name = win32gui.GetClassName(hwnd)

            # 获取窗口所属进程ID
            _, window_pid = win32process.GetWindowThreadProcessId(hwnd)

            windows_list.append({
                'hwnd': hwnd,
                'title': window_text,
                'class': class_name,
                'pid': window_pid
            })

    def _check_session_active(self, strict=False) -> bool:
        """
        检查当前 Windows 会话是否处于活动状态（有交互式桌面）
        远程桌面断开后，会话会进入断开连接状态，此时无法进行 GUI 操作
        """
        try:
            # 获取当前进程的会话 ID
            current_session_id = win32ts.ProcessIdToSessionId(win32process.GetCurrentProcessId())
            
            # 枚举所有会话，检查当前会话状态
            sessions = win32ts.WTSEnumerateSessions(win32ts.WTS_CURRENT_SERVER_HANDLE)
            for session in sessions:
                if session['SessionId'] == current_session_id:
                    # WTSActive = 0 表示活动状态
                    # WTSDisconnected = 4 表示断开连接状态
                    state = session['State']
                    if state == win32ts.WTSActive:
                        return True
                    elif state == win32ts.WTSDisconnected:
                        logger.warning("检测到远程桌面已断开连接，GUI 操作将无法正常执行")
                        return False
                    else:
                        logger.warning(f"会话状态异常: {state}")
                        return False
            return not strict
        except Exception as e:
            logger.warning(f"检查会话状态失败: {e}，继续尝试执行")
            return not strict  # 健康检查必须确认会话可用；实际发送保留原有重试行为

    def _wait_for_foreground(self) -> bool:
        """Verify activation before sending keys; never paste into another app."""
        if self.dry_run:
            return True
        if not self.main_window_hwnd:
            return False
        foreground = None
        for attempt in range(6):
            foreground = win32gui.GetForegroundWindow()
            if foreground == self.main_window_hwnd:
                return True
            if attempt < 5:
                time.sleep(0.05)
        logger.warning(
            "WeChat did not acquire foreground: expected=%s actual=%s; keyboard operation aborted",
            self.main_window_hwnd, foreground,
        )
        return False

    def _window_handle_alive(self) -> bool:
        """句柄是否仍指向一个有效窗口（微信重启/窗口重建后旧句柄会失效）。"""
        if self.dry_run:
            return True
        if not self.main_window_hwnd:
            return False
        try:
            return bool(win32gui.IsWindow(self.main_window_hwnd))
        except Exception:
            return False

    def _refresh_windows(self) -> bool:
        """重新发现微信进程与窗口（句柄失效、微信重启后的自愈入口）。"""
        if self.dry_run:
            return True
        previous = self.main_window_hwnd
        try:
            self.main_window_hwnd = None
            if not self.find_target_process() or not self._find_wechat_windows():
                self.main_window_hwnd = previous
                return False
            logger.info(f"已重新发现个人微信窗口: hwnd={self.main_window_hwnd}")
            return True
        except Exception as e:
            self.main_window_hwnd = previous
            logger.warning(f"重新发现微信窗口失败: {e}")
            return False

    def activate_application(self) -> bool:
        """激活个人微信窗口；句柄失效时自动重新发现窗口并重试一次。"""
        if self.dry_run:
            logger.info("[dry-run] 拦截微信窗口激活，不执行任何真实窗口操作")
            return True

        # 检查会话是否活动（远程桌面是否已断开）
        if not self._check_session_active():
            logger.error("远程桌面已断开，无法激活窗口。请重新连接远程桌面后再试。")
            return False

        if self._activate_once():
            return True

        # 句柄可能已失效（微信重启、窗口重建、explorer 重启）：重新发现后再试一次
        logger.warning("个人微信窗口激活失败，尝试重新发现窗口后重试")
        if self._refresh_windows() and self._activate_once():
            return True

        logger.error("微信窗口未获得前台焦点，停止发送快捷键")
        return False

    def _activate_once(self) -> bool:
        """单次激活尝试（三层降级）；失败返回 False，不抛异常。"""
        try:
            if not self._window_handle_alive():
                logger.warning(f"个人微信窗口句柄无效或不存在: hwnd={self.main_window_hwnd}")
                return False

            # 检查窗口是否最小化，如果是则恢复
            if win32gui.IsIconic(self.main_window_hwnd):
                win32gui.ShowWindow(self.main_window_hwnd, win32con.SW_RESTORE)
                time.sleep(0.1)

            # 关键：模拟用户输入使当前进程获得前台权限
            # Windows 只允许前台进程调用 SetForegroundWindow
            pyautogui.press('alt')
            time.sleep(0.1)

            # 第一层：尝试 SetForegroundWindow
            try:
                win32gui.SetForegroundWindow(self.main_window_hwnd)
                time.sleep(0.1)
                if self._wait_for_foreground():
                    logger.info("个人微信窗口已激活 (SetForegroundWindow)")
                    return True
            except Exception as e1:
                logger.warning(f"SetForegroundWindow 失败: {e1}，尝试第二层...")

            # 第二层：尝试 BringWindowToTop
            try:
                win32gui.BringWindowToTop(self.main_window_hwnd)
                time.sleep(0.1)
                # 再次尝试 SetForegroundWindow
                win32gui.SetForegroundWindow(self.main_window_hwnd)
                time.sleep(0.1)
                if self._wait_for_foreground():
                    logger.info("个人微信窗口已激活 (BringWindowToTop + SetForegroundWindow)")
                    return True
            except Exception as e2:
                logger.warning(f"BringWindowToTop 失败: {e2}，尝试第三层...")

            # 第三层：使用 ShowWindow 强制激活
            try:
                win32gui.ShowWindow(self.main_window_hwnd, win32con.SW_SHOW)
                time.sleep(0.1)
                win32gui.SetForegroundWindow(self.main_window_hwnd)
                time.sleep(0.1)
                if self._wait_for_foreground():
                    logger.info("个人微信窗口已激活 (ShowWindow + SetForegroundWindow)")
                    return True
            except Exception as e3:
                logger.warning(f"所有窗口激活方法均失败: {e3}")

            return False

        except Exception as e:
            logger.warning(f"激活个人微信窗口失败: {e}")
            return False

    def search_group(self, group_name: str) -> bool:
        """搜索并进入个人微信群聊"""
        try:
            # dry-run：拦截所有对微信的真实操作
            if self.dry_run:
                logger.info(f"[dry-run] 拦截群聊切换（{group_name}），不执行搜索/点击等真实操作")
                return True

            logger.info(f"搜索个人微信群聊(ctrl+f): {group_name}")

            # 激活微信窗口
            if not self.activate_application():
                return False

            # 使用快捷键打开搜索（Ctrl+F）
            pyautogui.hotkey('ctrl', 'f', interval=0.05)
            time.sleep(0.3)
            pyautogui.hotkey('ctrl', 'f', interval=0.05)
            # Give the second search shortcut time to focus the search field.
            time.sleep(0.3)
            if not self._wait_for_foreground():
                return False

            # 输入群名搜索
            # 将群名称复制到剪贴板，用于后续粘贴到微信搜索框
            pyperclip.copy(group_name)
            # 全选搜索框中的原有内容（Ctrl+A），确保后续的粘贴可以全部覆盖搜索框
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.1)
            # 粘贴剪贴板中的群名称到搜索框（Ctrl+V）
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)

            # 按回车选择第一个结果，进入对应的聊天对象窗口
            pyautogui.press('enter')
            time.sleep(0.2)

            # 退到桌面
            pyautogui.hotkey('win', 'd')
            time.sleep(0.1)
            # 再执行下，又退到微信，以便于激活输入框光标
            pyautogui.hotkey('win', 'd')

            logger.info(f"已搜索并进入个人微信群聊: {group_name}")
            return True

        except Exception as e:
            logger.error(f"搜索个人微信群聊失败: {e}")
            return False

    def send_message(self, message: str, target_group: str = None) -> bool:
        """发送消息到个人微信
            
        Args:
            message: 要发送的消息内容
            target_group: 目标群聊名称（可选）
                
        Returns:
            bool: 发送是否成功
        """
        try:
            logger.info("准备发送消息到个人微信")

            # 如果指定了目标群聊，先搜索群聊
            if target_group:
                if not self.search_group(target_group):
                    logger.error(f"搜索群聊失败：{target_group}")
                    return False

            # 确保微信窗口处于前台
            if not self.activate_application():
                return False

            # 将消息复制到剪贴板
            pyperclip.copy(message)
            time.sleep(0.2)

            # 粘贴消息
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)

            # 发送消息（Alt+S）
            pyautogui.hotkey('alt', 's')
            time.sleep(1)

            logger.info("个人微信消息发送完成")
            return True

        except Exception as e:
            logger.error(f"发送个人微信消息失败：{e}")
            return False

    def cleanup(self) -> bool:
        """清理资源"""
        try:
            logger.info("清理个人微信发送器资源")
            self.wechat_process = None
            self.wechat_pid = None
            self.main_window_hwnd = None
            self.is_initialized = False
            return True
        except Exception as e:
            logger.error(f"清理资源失败: {e}")
            return False

    def send_text_with_mentions(self, segments: list, target_group: str) -> bool:
        """Compose one bubble: text, @name prefix, last glyph, confirm, text, send.

        Group identity is validated by the Hook before this queued operation.
        Enter for a mention relies on WeChat showing its autocomplete suggestion;
        this key sequence is not a server-side mention API.
        """
        normalized = []
        if not isinstance(segments, list) or not segments:
            return False
        for segment in segments:
            if not isinstance(segment, dict):
                return False
            kind = segment.get("type")
            if kind == "text":
                value = segment.get("text")
                if not isinstance(value, str):
                    return False
                if value:
                    normalized.append(("text", value))
            elif kind == "mention":
                nickname = segment.get("nickname")
                if not segment.get("wxid") or not isinstance(nickname, str) or not nickname:
                    return False
                if nickname != nickname.strip() or nickname.startswith("@") or any(ord(ch) < 32 for ch in nickname):
                    return False
                normalized.append(("mention", nickname))
            else:
                return False
        if not normalized:
            return False
        # Do not touch clipboard, window or keyboard during dry-run.
        if self.dry_run:
            logger.info("[dry-run] would compose %s text/@ segments to %s", len(normalized), target_group)
            return True
        with self._ui_lock:
            try:
                # Match send_text's desktop/restore preparation. Background
                # FX notifications have no user input to bring WeChat forward.
                pyautogui.hotkey('win', 'd')
                if not self.initialize() or not self.search_group(target_group) or not self.activate_application():
                    return False

                def paste(value):
                    pyperclip.copy(value)
                    time.sleep(0.12)
                    pyautogui.hotkey("ctrl", "v")
                    time.sleep(0.2)

                for kind, value in normalized:
                    if kind == "text":
                        paste(value)
                    else:
                        # Separate the last character so the autocomplete filter
                        # refreshes before Enter commits the selected member.
                        # Open WeChat's member picker with a real key event.
                        # Clipboard-pasting '@' may insert plain text without
                        # activating autocomplete, even when Enter is pressed.
                        pyautogui.write("@", interval=0.05)
                        time.sleep(0.25)
                        if value[:-1]:
                            paste(value[:-1])
                        paste(value[-1:])
                        time.sleep(0.5)
                        pyautogui.press("enter")
                        time.sleep(0.2)
                pyautogui.press("enter")
                time.sleep(0.5)
                logger.info("mention composition key sequence finished target=%s", target_group)
                return True
            except Exception:
                logger.exception("send text with mentions failed")
                return False
            finally:
                self.cleanup()

    def send_text(self, text: str, target_group: str) -> bool:
        """发送文本消息到指定的个人微信聊天对象
        
        Args:
            text: 要发送的文本内容
            target_group: 目标聊天对象名称
            
        Returns:
            bool: 发送是否成功
        """
        try:
            # 退到桌面（dry-run 下拦截）
            if not self.dry_run:
                pyautogui.hotkey('win', 'd')
            logger.info(f"开始发送文本消息到个人微信：{target_group}")

            # 初始化发送器
            if not self.initialize():
                logger.error("初始化个人微信发送器失败")
                return False

            # 发送消息
            if not self.send_message(text, target_group):
                logger.error("发送消息失败")
                return False

            logger.info(f"个人微信文本消息发送成功！目标：{target_group}")
            return True

        except Exception as e:
            logger.error(f"个人微信自动发送文本消息失败：{e}")
            return False
        finally:
            self.cleanup()

    def send_file(self, file_path: str, target_group: str) -> bool:
        """发送文件到指定的个人微信聊天对象
        
        Args:
            file_path: 本地文件的绝对路径
            target_group: 目标聊天对象名称
            
        Returns:
            bool: 发送是否成功
        """
        try:
            # 退到桌面（dry-run 下拦截）
            if not self.dry_run:
                pyautogui.hotkey('win', 'd')
            logger.info(f"开始发送文件到个人微信：{target_group}")

            # 初始化发送器
            if not self.initialize():
                logger.error("初始化个人微信发送器失败")
                return False

            # 搜索目标聊天对象
            if not self.search_group(target_group):
                logger.error(f"搜索聊天对象失败：{target_group}")
                return False

            # 确保微信窗口处于前台
            if not self.activate_application():
                return False

            # 将文件复制到剪贴板
            from core.wechat_sender.file_copy import copy_file_to_clipboard
            copy_file_to_clipboard(file_path)
            time.sleep(0.3)

            # 粘贴文件
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(1)

            # 发送文件（Alt+S）
            pyautogui.hotkey('alt', 's')
            time.sleep(1)

            logger.info(f"个人微信文件发送成功！目标：{target_group}")
            return True

        except Exception as e:
            logger.error(f"个人微信自动发送文件失败：{e}")
            return False
        finally:
            self.cleanup()

    def _press_voice_key(self):
        """长按 Shift（微信按住说话）"""
        if self.dry_run:
            logger.info("[dry-run] 模拟长按 Shift（不发送真实按键）")
            return
        # 单次长按到底，录音完成前不松开（避免快速按下-松开-再按下导致微信误判）
        win32api.keybd_event(VOICE_KEY_SHIFT_VK, VOICE_KEY_SHIFT_SCAN, 0, 0)
        logger.info("已长按 Shift（开始录音）")

    def _release_voice_key(self):
        """松开 Shift（结束录音）"""
        if self.dry_run:
            logger.info("[dry-run] 模拟松开 Shift（不发送真实按键）")
            return
        win32api.keybd_event(
            VOICE_KEY_SHIFT_VK, VOICE_KEY_SHIFT_SCAN,
            win32con.KEYEVENTF_KEYUP, 0,
        )
        logger.info("已松开 Shift（结束录音）")

    def send_voice(self, voice_path: str, target_group: str, duration: float = None, start: float = None) -> bool:
        """发送语音消息到指定的个人微信聊天对象

        流程与文本/文件发送一致：先切换到目标群聊，然后长按 Shift，
        同时将语音文件注入虚拟麦克风，注入完成后松开 Shift。

        Args:
            voice_path: 语音文件绝对路径（wav/mp3/flac/ogg 等 soundfile 支持的格式）
            target_group: 目标聊天对象名称
            duration: 语音长度（秒），最大 60，支持小数；None 表示按住 Shift 的时长 =
            音频实际长度（超过 60 秒的语音直接截断为 60 秒）
            start: 起始秒（从音频第 N 秒开始注入，支持小数），默认 0

        Returns:
            bool: 发送是否成功
        """
        try:
            # 退到桌面（dry-run 下拦截）
            if not self.dry_run:
                pyautogui.hotkey('win', 'd')
            logger.info(f"开始发送语音消息到个人微信：{target_group}")

            # 校验语音文件
            if not voice_path or not os.path.isfile(voice_path):
                logger.error(f"语音文件不存在：{voice_path}")
                return False

            # 校验语音时长（最大 60 秒，支持小数）
            try:
                duration = float(duration) if duration is not None else None
            except (TypeError, ValueError):
                duration = None
            if duration is not None and (duration < 1 or duration > VOICE_MAX_DURATION):
                logger.error(f"语音时长超出限制（1~{VOICE_MAX_DURATION} 秒）：{duration}")
                return False

            # 校验起始秒（非负，支持小数；非法按 0 处理）
            try:
                start = float(start) if start is not None else None
            except (TypeError, ValueError):
                start = None
            if start is not None and start < 0:
                start = 0.0

            # 初始化发送器
            if not self.initialize():
                logger.error("初始化个人微信发送器失败")
                return False

            # 与其他消息类型一致的切换到群聊流程
            if not self.search_group(target_group):
                logger.error(f"搜索聊天对象失败：{target_group}")
                return False
            if not self.activate_application():
                logger.error("激活微信窗口失败")
                return False

            # 虚拟麦克风就绪检查
            injector = VirtualMicInjector(
                playback_device=self.voice_playback_device,
                capture_device=self.voice_capture_device,
            )
            if not injector.is_available():
                logger.error(
                    f"未找到虚拟麦克风播放设备（{injector.playback_keyword}）。"
                    f"请安装 VB-CABLE 并把微信语音输入设为 'CABLE Output'（或设置 WECHAT_VOICE_PLAYBACK_DEVICE）"
                )
                return False

            # 长按 Shift 开始录音 -> 注入音频 -> 松开 Shift 结束录音
            self._press_voice_key()
            try:
                # 按下快捷键后等 0.5s 再注入：等微信进入录音状态，避免语音开头被截断
                time.sleep(VOICE_PRESS_TO_INJECT_DELAY)
                played_seconds = injector.play(voice_path, duration=duration, start=start)
                logger.info(f"音频注入完成，实际注入时长：{played_seconds:.2f}s")
            finally:
                self._release_voice_key()

            logger.info(f"个人微信语音消息发送成功！目标：{target_group}")
            return True

        except Exception as e:
            logger.error(f"个人微信自动发送语音消息失败：{e}", exc_info=True)
            return False
        finally:
            self.cleanup()

    def get_debug_info(self) -> Dict[str, Any]:
        """获取调试信息"""
        try:
            info = super().get_sender_info()

            # 添加个人微信特有信息
            if self.wechat_process:
                info["个人微信进程信息"] = {
                    "PID": self.wechat_pid,
                    "进程名": self.wechat_process.name(),
                    "可执行文件": getattr(self.wechat_process, 'exe', lambda: "无法获取")()
                }

            if self.main_window_hwnd:
                info["窗口信息"] = {
                    "窗口句柄": self.main_window_hwnd,
                    "窗口标题": win32gui.GetWindowText(self.main_window_hwnd),
                    "窗口类名": win32gui.GetClassName(self.main_window_hwnd)
                }

            return info

        except Exception as e:
            logger.error(f"获取调试信息失败: {e}")
            return {"错误": str(e)}

    # ==================== 向后兼容的方法 ====================
    def smart_search_group(self, group_name: str) -> bool:
        """向后兼容：智能搜索群聊"""
        return self.search_group(group_name)

    def switch_chat(self, target_group: str) -> bool:
        """Open a chat using the same initialize/search/foreground sequence as sending."""
        target_group = str(target_group or "").strip()
        logger.info("switch_chat entered target=%r", target_group)
        self._ui_lock.acquire()
        try:
            if not target_group:
                logger.warning("switch_chat skipped: empty target")
                return False
            if not self.dry_run:
                pyautogui.hotkey("win", "d")
                time.sleep(0.25)
            if not self.initialize():
                logger.warning("switch_chat initialize failed target=%r", target_group)
                return False
            if not self.search_group(target_group):
                logger.warning("switch_chat search failed target=%r", target_group)
                return False
            if not self.activate_application():
                logger.warning("switch_chat foreground activation failed target=%r", target_group)
                return False
            logger.info("switch_chat completed target=%r", target_group)
            return True
        except Exception:
            logger.exception("switch_chat failed target=%r", target_group)
            return False
        finally:
            self._ui_lock.release()
            self.cleanup()

    def send_message_to_current_chat(self, message: str) -> bool:
        """向后兼容：发送消息到当前聊天"""
        return self.send_message(message)

    def interactive_select_process(self) -> bool:
        """向后兼容：交互式选择进程（简化版）"""
        return self.find_target_process()

    def interactive_select_window(self) -> bool:
        """向后兼容：交互式选择窗口（简化版）"""
        return self._find_wechat_windows()


# 注册个人微信发送器到工厂
MessageSenderFactory.register_sender("wechat", WeChatSenderV3)


# ==================== 命令行接口 ====================
def main():
    """主程序入口"""
    import sys
    import json

    # 配置日志
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    sender = WeChatSenderV3()

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "send":
            # 发送文本消息到指定的聊天对象
            # 用法：uv run wechat_sender_v3.py send [聊天对象名] [聊天文本内容]
            if len(sys.argv) < 4:
                print("❌ 参数不足！用法：uv run wechat_sender_v3.py send [聊天对象名] [聊天文本内容]")
                sys.exit(1)

            target_name = sys.argv[2]
            message_text = sys.argv[3]

            success = sender.send_text(message_text, target_name)
            if success:
                print(f"✅ 消息发送成功！目标：{target_name}")
            else:
                print(f"❌ 消息发送失败！目标：{target_name}")
            sleep(0.1)
            print("=" * 60)

        elif command == "voice":
            # 发送语音消息到指定的聊天对象
            # 用法：uv run wechat_sender_v3.py voice [聊天对象名] [语音文件] [时长秒(可选)]
            if len(sys.argv) < 4:
                print("❌ 参数不足！用法：uv run wechat_sender_v3.py voice [聊天对象名] [语音文件] [时长秒(可选，最大60)]")
                sys.exit(1)

            target_name = sys.argv[2]
            voice_path = sys.argv[3]
            duration = None
            if len(sys.argv) > 4 and sys.argv[4].isdigit():
                duration = int(sys.argv[4])

            success = sender.send_voice(voice_path, target_name, duration)
            if success:
                print(f"✅ 语音消息发送成功！目标：{target_name}")
            else:
                print(f"❌ 语音消息发送失败！目标：{target_name}")
            sleep(0.1)
            print("=" * 60)

        elif command == "debug":
            # 退到桌面
            pyautogui.hotkey('win', 'd')
            # 获取调试信息
            sender.initialize()
            debug_info = sender.get_debug_info()
            print("=== 个人微信调试信息 ===")
            print(json.dumps(debug_info, ensure_ascii=False, indent=2))

        elif command == "test":
            test(sender)

        else:
            print("未知命令。可用命令：")
            print("  send [聊天对象名] [聊天文本内容] - 发送文本消息到个人微信")
            print("  voice [聊天对象名] [语音文件] [时长秒(可选)] - 发送语音消息到个人微信（需安装 VB-CABLE）")
            print("  debug - 获取调试信息")
            print("  test - 测试功能")
    else:
        print("个人微信自动发送工具 v3.0 (接口版)")
        print("用法:")
        print("  uv run wechat_sender_v3.py send [聊天对象名] [聊天文本内容] - 发送文本消息")
        print("  uv run wechat_sender_v3.py voice [聊天对象名] [语音文件] [时长秒(可选)] - 发送语音消息（需 VB-CABLE）")
        print("  uv run wechat_sender_v3.py debug - 获取调试信息")
        print("  uv run wechat_sender_v3.py test - 测试功能")


def test(sender: WeChatSenderV3):
    # 退到桌面
    pyautogui.hotkey('win', 'd')
    # 测试功能
    print("测试个人微信进程查找...")
    if sender.find_target_process():
        print("✅ 个人微信进程查找成功")

        print("测试个人微信窗口查找...")
        if sender._find_wechat_windows():
            print("✅ 个人微信窗口查找成功")

            print("测试窗口激活...")
            if sender.activate_application():
                print("✅ 窗口激活成功")
            else:
                print("❌ 窗口激活失败")
        else:
            print("❌ 个人微信窗口查找失败")
    else:
        print("❌ 个人微信进程查找失败")
    print("=" * 60)


if __name__ == "__main__":
    main()
