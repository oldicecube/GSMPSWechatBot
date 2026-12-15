# 微信后台发送实现与验收（2026-12-07）

代码已接入 wxSend、壳子发送入口和 MaiBot 微信驱动；文件修改需要重启 bot 后加载。

## 输入和发送

- 按最新要求，窗口激活和聊天搜索恢复为旧版 `pyautogui` 前台方式：模拟 Alt 后依次尝试 `SetForegroundWindow`、`BringWindowToTop`、`ShowWindow`；切群使用 `Ctrl+F`、可恢复剪贴板粘贴和 Enter。
- 正文、Emoji、附件、原生 @ 与提交快捷键继续使用现有串行动作实现，不随窗口控制方式回退。
- 因微信 Qt 不识别合成 Ctrl 状态，剪贴板粘贴的 Ctrl+V 单独改为前台 `pyautogui.hotkey`；其余发送步骤和事务边界不变。同一 HTTP batch 或 3 秒短时间窗口内，连续同目标请求复用当前聊天；目标变化时始终重新前台搜索，避免错误复用其他群聊。
- 图片、GIF、视频及普通文件通过 CF_HDROP 文件粘贴发送，不再使用不生效的 Ctrl+O。
- 临时使用剪贴板前复制原有格式；粘贴完成后恢复。如果期间用户复制了新内容，不覆盖新剪贴板。剪贴板内容不落盘、不写日志。
- 原生 @ 使用昵称检索候选后 Enter。上游仍根据群成员信息将 wxid 转成昵称；发送器不核验候选结果。
- 按用户要求移除截图、OCR、模板、会话标题、草稿与发送结果的运行时校验。保留参数格式约束、进程窗口定位和传输错误处理。
- 不确认群聊实际身份或结果是否送达。完成回执是 `submitted_unverified`，`target_verified=false`，`recipient_delivery_confirmed=false`。
- 原生语音先使用与普通消息相同的 `pyautogui` 前台切群，再用 SendInput 按住真实右 Alt（扩展扫描码 E0 38），注入虚拟麦克风，释放后恢复原前台窗口。完整过程仍占用发送锁，不与其他请求交错。若用户主动切走，不抢回前台；停止音频、释放右 Alt，并返回结果不确定，避免重复发出部分录音。不自动改成文件发送。
- 原生语音成功回执仍是 `submitted_unverified`，并记录 `input_mode=foreground-right-alt`、`foreground_restored`；没有实际送达验证。`/sender/status` 和 `/voice/status` 标注语音使用前台输入。其他类型维持后台输入。

## 队列

- HTTP 多线程收请求，单 worker 独占执行每个步骤组；整个 batch 不可交错。
- 同优先级已到达的 A1/B1/A2/C1/A3 可调度为 A1/A2/A3/B1/C1。仍逐条发送，不拼接气泡。
- 打印优先、普通随后、bulk 最后。每批最多连续 5 个请求或 10 秒，在请求边界让出；其他目标等待 15 秒后优先让出。
- 活动请求不抢占。`request_id` 防止重复执行；同 ID 不同内容拒绝。完成缓存 10 分钟，最多保留 2048 条。
- 待执行请求可取消；处理中的请求不可盲目重试。提交结果不明时标记 uncertain。
- 微信窗口激活和切群会主动置顶。准备阶段遭遇输入状态异常可限次重试；开始输入正文后不自动重发。
- 切群完成后，若发送期间前台离开微信，属于独立中断类型，不可通过重试把新的前台当作起点。每个按键步骤及事务结束均检查前台变化，并记录步骤编号；不读取窗口内容。
- 文件下载在 UI 队列外进行，使用唯一临时文件，避免同名附件互相覆盖或删除。
- 新实现的各进程还通过 Windows 命名互斥体串行；旧运行实例不认识这把锁，因此不宜长期同时运行新旧发送器。

## 空闲回切

配置读取 `current_wechat`，其次 `current_wx_account`。本机值为 `ぱくぱく楽しい`。
有回切目标时默认开启；`wechat_sender.auto_restore_idle=false` 可显式关闭。
发送队列清空后等待 2 秒，若没有待执行项/正在提交项，则在同一 worker 执行回切。
回切期间新请求可以立即入队，但要等回切步骤结束才执行。回切也不核验最终群标题。

## 验收结果

- 自动测试 25 项：调度、优先级、公平性、幂等、取消、失败恢复、空闲宽限与并发入队、HTTP batch、Unicode、输入策略和健康接口。
- 实际群：GDUT SIE Minecraft Public Server。文本、换行、emoji、图片、GIF、文件、视频、原生 @ 已执行并在消息记录中出现；首条文本由用户确认正常。
- 旧的剪贴板文本实现曾实测：2357 字、60 行中文英文混排长文本约 3.7 秒。2026-12-11 起含 Emoji 文本回到可恢复剪贴板路径；该修复已通过模拟回归，尚待重启后实发验收。
- 两条独立文本加视频的 HTTP batch 约 5.6 秒；清空后等待 2 秒执行回切，回切步骤约 1.4 秒。全过程记录的前台 HWND 不变；最终会话不做图像核验。
- 初次测试曾出现前台变化，守卫中断；逐步复测与后续测试未复现。旧 bot 仍运行，其旧发送器会抢前台，当前证据不足以把首次变化单独归因于新后端。
- 先前语音后台测试未产生语音消息；随后按用户要求新增临时前台右 Alt 路径。该路径已做模拟回归，尚未做真实群语音验收；未重启运行中 bot。

## 重现

### 右 Alt 补测（2026-12-07）

- 按用户指定改测右 Alt（VK_RMENU），修正后台输入对左右修饰键的区分：右 Alt 使用通用 VK_MENU 窗口消息及扩展键位，键盘状态同时设置 VK_MENU 与 VK_RMENU，释放时保留扩展位并恢复原状态。
- 向 GDUT SIE Minecraft Public Server 执行一次后台测试：按住右 Alt、等待 1 秒、注入 3 秒音频、等待 0.3 秒后释放。步骤完成，前台 HWND 前后均为 263828。
- 测试后 WeFlow 消息查询 HTTP 200，测试时间范围内没有新消息，没有原生语音。后台右 Alt 路径未通过验收，彼时接口仍返回不支持。此后按用户授权改用上文的临时前台右 Alt 路径，尚未实发验收。
- 自动测试新增右 Alt 扩展系统键消息校验。

不发送消息的检查：

```powershell
python -m unittest discover -s tests -p 'test_background*.py' -q
python -m unittest discover -s tests -p 'test_sender_health.py' -q
python -m unittest discover -s tests -p 'test_voice_playback.py' -q
```

实际发送前通知操作员，再运行 `scripts/wechat_background_acceptance.py --send`。
该脚本使用随机本地端口，不替换现有 9999 服务；需要临时目录中的测试视频。
`scripts/wechat_background_shortcut.py` 仅切群，不发送消息；现在也复用正式无校验后端。

## 非 BMP Emoji 输入修复（2026-12-11）

微信 4.2 Qt 编辑器会把单独注入的 `WM_CHAR` 当作一个 UTF-16 code unit 处理，因此
U+FFFF 以上的 Emoji 被拆成高低代理项后会丢失。普通中文和换行仍使用无剪贴板的窗口消息；
文本只要包含任意 Emoji（含 BMP 表情与变体选择符），就改用 `ClipboardLease` 一次性粘贴完整 Unicode 文本，
随后恢复原始剪贴板的所有格式。该路径只在含 Emoji 时启用，文件和普通无 Emoji 文本行为不变。

