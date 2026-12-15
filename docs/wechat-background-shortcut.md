# 微信后台快捷键

```powershell
python scripts/wechat_background_shortcut.py "GDUT SIE Minecraft Public Server"
```

微信已登录且不最小化即可。脚本使用旧版 pyautogui 前台方式主动激活微信，再执行 Ctrl+F、输入群名和 Enter。
不截图、不 OCR、不读群标题，也不验证选中目标。`ok=true` 只表示步骤完成。

发送完整实现、剪贴板保存策略、批量队列、空闲回切和验收结果见
[wechat-background-sender-queue-plan.md](wechat-background-sender-queue-plan.md)。

已知限制：搜索首个结果可能不等于预期目标；不要同时手工操作微信或按住修饰键。
原生语音沿用前台切群，再按住右 Alt 录音，释放后恢复原窗口；用户中途切走时停止播放并释放按键，不抢回前台、不自动重发。
