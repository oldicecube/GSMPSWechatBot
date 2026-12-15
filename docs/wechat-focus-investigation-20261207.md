# 微信后台发送焦点调查（2026-12-07）

本次未重启机器人，未改动正在运行的发送后端。机器人 PID 5032，启动于 22:40:34。下述时间为北京时间。

## 实测与证据

- 用 `scripts/wechat_focus_probe.py` 独立监听前台、微信焦点及窗口显示事件，并与发送队列日志关联。它不注入键鼠，不截图、不 OCR、不读取聊天标题；只记录窗口元数据、修饰键状态和发送模块日志。
- 主监听区间 23:20:02–23:25:02；增强窗口属性监听区间 23:22:02–23:23:32。
- 通过现有 `/wxSend` 入口向 GDUT SIE Minecraft Public Server 提交 4 条测试请求，均返回 success / submitted_unverified，单次尝试，耗时约 2.33、2.94、2.67、4.05 秒。这表示发送步骤完成，不是对收件端内容或送达的校验。
- 前 3 次测试存在测试命令经 PowerShell ASCII 管道传入 Python 的编码问题，因此不能用它们证明中文/emoji 正确。第 4 次改为 Unicode 转义，包含六行中文与 emoji。
- 还观察到正常 print 通知的发送排队及多次队列空闲回切。
- 本轮未捕获前台切换：一直是 Code.exe。微信搜索期间出现 Qt51514QWindowToolSaveBits 临时窗口；增强观察中其 topmost=false，实际前台仍为 Code.exe。不能将“显示了窗口”直接认定为“抢前台”。
- 发送期间 last_input_tick 未变化、held_controls 为空。因此没有覆盖用户在别的程序中持续输入/按住修饰键的并发场景，尚未复现最初故障。

原始数据：

- `depends-data/runtime-backups/focus-probe-20261207-2320.jsonl`
- `depends-data/runtime-backups/focus-probe-popup-20261207-2323.jsonl`

历史日志 `logs/app_20261207_224041.log.jsonl` 在约 22:47:05.170 有普通消息发送时微信取得前台的错误。这不是语音的主动前台路径。历史日志缺少具体按键阶段，不能据此确定最初触发点。

## 代码结论与边界

普通路径通过窗口消息输入；修饰键仍使用 AttachThreadInput + SetKeyboardState。工作区代码中主动 SetForegroundWindow 仅用于用户明确允许的原生语音路径。AttachThreadInput 会共享线程输入状态和焦点，并在连接时重置键盘状态，因此仍然不是隔离的输入环境。它和 Qt 搜索弹窗是待排查点，而不是本轮已证实的根因。

上一轮工作区已添加：记录发生前台切换时的输入阶段、切换后停止本次发送、不再把新前台状态作为重试起点。运行进程早于这些修改，尚未加载。此次没有擅自重启。

## 可替代路线

| 路线 | 适用判断 | 本次结论 |
| --- | --- | --- |
| UIA ValuePattern.SetValue、InvokePattern.Invoke、SelectionItemPattern | 控件必须实际暴露对应模式，并通过 IUIAutomation2 将 AutoSetFocus 设为 FALSE；直接操作控件 | 最值得先做适配验证，但不能假定当前微信支持 |
| pywinauto 的 UIA set_edit_text | 官方文档列为静默输入方式；仍取决于目标控件 | 可作为实现参考；不能混用 set_focus、type_keys、click_input |
| wxauto4 免费版 | 文档支持 Python 3.9–3.12、微信至 4.1.8.107 | 当前 Python 3.13、微信 4.2.0.53 超出其免费版声明范围，未直接替换 |
| wx4auto | 宣称 ValuePattern + PostMessage 后台输入，但其文档又包含“激活后恢复前台”及自动显示/布局逻辑 | 只能作为候选；还须审计源码、验证版本与禁用隐式前台回退，不能据宣传保证零抢焦点 |
| SendInput / 常规全局模拟键鼠 | 使用系统输入流，不是投向指定窗口的独立输入设备 | 不能满足隔离要求 |
| 单独虚拟机/另一台机器 | 微信及发送器在独立桌面环境运行，通过现有发送 API 调用 | 若要求任何时候都不干扰宿主前台，这是隔离更彻底的部署方向，尚未部署 |
| 同会话 CreateDesktop 或系统虚拟桌面 | Win32 同一交互窗口站同时仅一个输入桌面有效 | 不能直接当作第二套独立键鼠流；需另行验证，不推荐直接替换 |

wx4auto 与 wxauto 是不同项目；未安装、未在本机验证二者。wx4auto 关于部分新版本 Qt 控件树缺失的描述仅是项目方报告，不代表已证实本机同样失败。

特别注意：Microsoft 文档明确写明，UIA 的 SetValue / Invoke 等方法默认也会先设置焦点。仅把键鼠模拟换成 UIA 并不够，必须显式关闭 IUIAutomation2.AutoSetFocus，并验证使用的库没有再次设置焦点。即使关闭该属性，目标应用自身的激活行为仍需实测。

本轮已尝试通过 Computer Use 工具只读枚举无障碍树，但本机工具返回 native pipe 不存在；按规定重试及重建工具会话后仍失败。因此没有取得当前微信的实际控件树，也没有将 UIA 方案冒充为已通过本机验收。

## 后续验收条件

1. 恢复只读无障碍检查，确认搜索框、会话项、编辑区、发送控件的实际模式。
2. 如可用，先设置并确认 IUIAutomation2.AutoSetFocus=FALSE，只替换发送器内部搜索、填值、提交步骤，保留现有 HTTP 接口、完整事务锁、合并队列和接收路径。普通路径不得调用激活、全局按键或静默前台回退。
3. 验证中文、多行、emoji、附件、连续与跨群队列、空闲回切，以及用户同时在另一应用输入的情况。对不支持的模式明确失败，不能偷偷改用前台发送。
4. UIA 模式调用本身不保证目标程序永不自行激活；同样需要前台事件监听验收。若应用自身仍抢焦点，采用独立虚拟机/机器更符合严格隔离需求。

复查监听命令（只观察，不主动发送）：

```powershell
python -X utf8 scripts/wechat_focus_probe.py --seconds 300 --output depends-data/runtime-backups/focus-probe-next.jsonl
```

## 一手参考资料

- Microsoft AttachThreadInput：https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-attachthreadinput
- Microsoft SendInput：https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- Microsoft ValuePattern.SetValue：https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomationvaluepattern-setvalue
- Microsoft InvokePattern.Invoke：https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomationinvokepattern-invoke
- Microsoft AutoSetFocus：https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomation2-put_autosetfocus
- Microsoft Desktops：https://learn.microsoft.com/en-us/windows/win32/winstation/desktops
- pywinauto 静默输入及远程桌面限制：https://pywinauto.readthedocs.io/en/latest/remote_execution.html
- wxauto 安装与支持版本：https://docs.wxauto.org/docs/install.html
- wx4auto 后台行为说明：https://wx4auto.lightisle.cn/docs/background/
- wx4auto 环境说明：https://wx4auto.lightisle.cn/docs/environment/

## 追加研究：当前版本的无障碍可行性（23:35）

### 本机事实与未证实项

再次读取运行进程及模块：主进程 PID 7760 正在使用 `C:\Program Files\Tencent\Weixin\4.2.0.53\Weixin.dll`，版本 4.2.0.53；进程中已有 `Oleacc.dll` 和 `UIAutomationCore.dll`。这排除了“完全没有加载相关模块”这一情况，但不能证明搜索框、编辑框或按钮提供了可操作的模式。

Computer Use 的只读 `list_apps()` 经重试、重建会话后仍报 `native pipe ... 系统找不到指定的文件 (os error 2)`。这是本机检查工具连接失败，**不是微信拒绝 UIA 的证据**。本轮没有取得真实控件树、没有测试 SetValue/Invoke、没有运行第三方自动化库，也没有发送测试消息。

### 候选库代码审查的新发现

`fanyuantaier/wechatauto-replica` 的 README 明确列出测试过 4.2.0.53，但其方案不等于纯标准 UIA：

- `wechatauto/accessibility.py` 会扫描 DLL、用 `WriteProcessMemory` 修改运行时 accessibility gate，并包含系统屏幕阅读器标志修改。没有在本机执行这些操作。
- `wechatauto/uia_driver.py` 的 `_set_text()` 通过 ValuePattern 填搜索框；聊天正文仍走 `_paste_into()`，后者先点击控件，再修改剪贴板并发送 Ctrl+V。
- `_click_ctrl()` 依据控件矩形调用真实鼠标路径；发送、激活和 OCR 回退也在库中。因此其“支持 UIA”不等于满足“不抢前台、不动鼠标、不改文本剪贴板、无 OCR”的本项目要求，不能整库替换。

上述代码提供了可用于以后核对的候选锚点：搜索框类 `mmui::XValidatorTextEdit`、结果列表 `search_list`、聊天编辑框 `chat_input_field`。它们来自项目源码，**尚未在本机验证**，不应直接写死进生产逻辑。

相比之下，Qt 5.15 官方的 `QWindowsUiaAccessibility::handleWmGetObject()` 会在处理正常无障碍请求时启用内部可访问性；`QWindowsUiaValueProvider::SetValue()` 直接设定可访问文本。由此可提出可测试假设：先尝试标准 UIA 请求和关闭自动聚焦的模式调用，再判断具体微信构建是否需要额外措施。不能从第三方的热激活方案推断本机必然需要改进程内存。

### 按发送功能判断

| 步骤或类型 | 纯无障碍需要的条件 | 当前判断 |
| --- | --- | --- |
| 搜索群聊 | 搜索框提供可写 ValuePattern，查询能更新结果 | 有源码参考，待本机实测 |
| 打开搜索结果 | 对应条目提供 Invoke、SelectionItem 或可用的默认动作 | 必须检查模式；有控件名称还不够 |
| 中文、多行、emoji 文本 | 聊天编辑区可写；独立发送控件可 Invoke | 最适合作为首个实验，不必逐字键入或使用剪贴板 |
| @成员 | 输入框和候选项同时可操作，选择后确实形成 @ 实体 | 不能用纯文本 @ 冒充完成 |
| 图片、文件、GIF | 添加附件及文件选择对话框提供模式，且打开时不自行激活 | 文字可用也不代表附件可用；现有剪贴板方案仍非完全隔离 |
| 原生语音 | 目前实现依赖前台右 Alt | 单凭 UIA 不能宣布已解决；保留用户先前允许的例外 |
| 空闲回切 | 与打开群聊相同的条件 | 可复用同一串行操作逻辑 |

UIA 没有替每个应用提供第二套独立物理键鼠。要达到本项目的目标，关键是**完全避开物理输入通道**，不是换一个 SendKeys 库。任何库内置的 SetFocus、activate、Click、SendKeys、剪贴板粘贴、失败后前台回退，都需要单独排除；IUIAutomation2.AutoSetFocus=FALSE 只控制 UIA 自己的自动聚焦，不约束目标程序自己的行为。

以后若实际接入，UIA 对象应由专用 MTA 工作线程持有；保留完整事务队列，并给跨进程调用设置截止时间、处理元素失效。微软明确提示 UIA 线程使用不当可能卡顿或死锁。首阶段只验收文本和切群，只有这些通过后才扩展附件，不能先宣布全面替换成功。

### 本轮结论

**值得继续验证，但尚不能承诺当前 4.2.0.53 可以完全依靠无障碍后台发送。** 现在有了匹配版本的实现参考，也明确了它的真实输入依赖；下一项决定性证据仍是本机搜索框、结果条目、编辑区和发送动作的实际模式清单。当前限制是诊断工具连接失败，而不是已证实微信不支持。

追加一手来源：

- 版本说明：https://github.com/fanyuantaier/wechatauto-replica
- 热激活实现：https://github.com/fanyuantaier/wechatauto-replica/blob/main/wechatauto/accessibility.py
- 搜索、粘贴、点击实现：https://github.com/fanyuantaier/wechatauto-replica/blob/main/wechatauto/uia_driver.py
- Qt 5.15 标准无障碍请求：https://github.com/qt/qtbase/blob/5.15/src/plugins/platforms/windows/uiautomation/qwindowsuiaaccessibility.cpp
- Qt 5.15 ValuePattern：https://github.com/qt/qtbase/blob/5.15/src/plugins/platforms/windows/uiautomation/qwindowsuiavalueprovider.cpp
- UIA 线程要求：https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-threading
