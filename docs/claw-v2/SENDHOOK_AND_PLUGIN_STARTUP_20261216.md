# Sendhook 回切与外部插件启动核查

核查日期为 2026 年 12 月 16 日。本轮没有启动生产机器人主循环，没有向真实群聊发消息，没有切换或操作生产微信桌面。

## 结论与交付范围更正

用户指出的两项问题均成立。

1. 新微信适配器启动 sender 时，硬编码关闭了空闲回切，并覆盖整个 `wechat_sender` 子配置。本轮已修复，改为深拷贝并完整传递本机配置。现有 sender 的开关优先级、空闲宽限期与单队列串行回切机制保持不变。
2. 新入口没有加载旧 Dispatcher 的命令插件和自动插件。此前关于 start.bat 能完整拉起整套业务的表述范围过大。它能启动新 Claw 主链及已配置的微信基础服务，但没有覆盖原有全部业务插件。本轮完成库存与依赖审计，没有把这些插件接入生产新入口，也没有恢复旧主脑。

当前本机配置的有效回切开关为开启，且已配置回切目标。此处不记录目标名称。修复对下一次新进程启动生效，已经运行的进程不会自动热更新。

## 回切链路与修复

`start.bat` 经 `scripts/claw_launch.py` 进入 `claw_main.py`，运行时调用 `src/claw/l1/adapters.py` 中的 `L1Adapters.start`，再启动 `core/wechat_sender/wechat_hook_server.py` 中的 `run_server`。

故障代码把根级和嵌套的 `auto_restore_idle` 都写为 False，同时把嵌套配置替换为仅含一个字段的新字典。即使 config.json 已配置开启，新入口也会把它关掉。

修复后，sender 收到 `copy.deepcopy(self.config.local)`。原 sender 继续按嵌套 `auto_restore_idle`、嵌套 `restore_idle_account`、根级 `auto_restore_idle` 的顺序取开关，未设置时默认开启。目标按根级 `current_wechat`、根级 `current_wx_account`、对应嵌套字段的顺序选择。

回切由 `PrioritySendQueue` 的空闲回调执行，发送后队列空闲达到宽限期才调用 `switch_chat`。回调与发送共用一个工作线程。启动空队列不会立刻切换微信窗口。

新增回归使用真实发送队列，HTTP server 与桌面 sender 均为替身。覆盖开关、别名、配置优先级、未配置目标、启动空队列不回切、发送后回切，以及发送与回切线程一致。适配器测试另外覆盖完整配置传递、嵌套字段保留和调用方配置不被改写。

这些测试没有验证当前微信客户端 UI 上的实际切换成功率。

## 插件遗漏的代码证据

旧 `main.py` 调用 `Dispatcher.load_plugins()` 和 `Dispatcher.init_plugins(config)`。`core/dispatcher.py` 扫描顶层 `plugins/*.py` 与 `auto/*.py`，注册命令，调用 init，再调用可用的 start 启动后台功能。

`src/claw/runtime.py` 没有上述插件发现、初始化、命令分发或后台生命周期。其消息入口只接入 Claw 自身消息、记忆、边界和唤醒链路。单纯把 plugins 目录保留在磁盘上，不会执行其中业务。

已复用的 `plugins/hot-topics/hot_core.py` 由 `src/claw/core/grazer.py` 单独导入。热榜、RSS 和配置的视频信源属于 Grazer 链路，这不能证明通用插件宿主存在。`restricted_python`、`self_pc`、`codex_async` 是新执行器，也不会自动执行旧插件。

## 顶层命令插件库存

以下 30 个文件目前均未由新入口注册。分组仅用于说明恢复时的检查重点，不等于已经完成每个插件的安全移植或运行验证。

|文件组|当前影响与恢复注意事项|
|---|---|
|`acgpic`、`ba`、`bv`、`christ`、`echo`、`otto`、`song`|原有图片、链接、音频或文本命令没有接入新消息路由。需要保留原业务权限、外部服务配置与媒体发送语义。|
|`alert`、`ban`、`bind`、`default_status`、`escape`、`help`、`list`、`ping`、`points`、`rcon`、`seed`、`sign`、`status`、`theroom`|原有管理、游戏、状态、积分等命令没有接入。RCON 等包含真实外部副作用，不能用生产调用作为离线测试。|
|`anima`|图像业务包含外部生成服务与多模式配置，需核实依赖后适配。|
|`emoji`、`jane`、`player`|含旧 llm 或 native_model_bridge 依赖。直接加载可能回到旧模型路径。|
|`fx`|有延迟订单、外部信源和市场时段后台线程，也包含旧 LLM 事件生成依赖。新入口没有启动这些线程。|
|`shit`|含旧 native_runtime 引用和手动转发后台线程，需要拆分依赖。|
|`persona`|当前文件只是退休兼容提示，仍引导使用旧 MaiBot WebUI，不适合原样恢复为新 Claw 人格管理入口。|
|`qq`、`wx`|涉及原平台管理入口，需要与新路由和权限适配。QQ/NapCat 按用户要求保持停用。|

## 自动插件库存

以下 8 个文件目前均未由新入口加载。

|文件|缺失能力或迁移重点|
|---|---|
|`auto/player_monitor.py`|原 MC 双端点玩家轮询、事件广播及奖励联动没有启动。原 start 启动守护线程，没有对应 stop hook，迁移需补可停止生命周期。|
|`auto/tournament_monitor.py`|未初始化。其 start 主要初始化依赖，原同步由玩家监控联动触发，不能用独立轮询线程数量判断是否工作。|
|`auto/bv.py`|自动识别与处理 BV 链接没有注册。|
|`auto/patpat.py`|原拍一拍事件响应没有注册。|
|`auto/sleep.py`|原 sleep 命令及其自动模块状态没有注册，不能默认认为它能暂停新 Claw。|
|`auto/repeat_echo.py`|原自动复读没有注册。恢复前需要评估它与新社交沉默权、重复消息去重的相互作用。|
|`auto/picture.py`|原图片自动处理与 start 回调没有接入，含旧翻译层依赖。|
|`auto/anima_media.py`|原生成图片媒体事件处理没有接入，含旧翻译层依赖。|

目录型 MaiBot SDK 插件，例如 scheduled_reminder、forward_messages_auto、cateye_mai_forward、tieba_share、restricted_rcon，也不会通过上述顶层 Python 扫描自动进入 Claw。此处列举已核查的代表，不声称穷尽所有目录型插件及其配置状态。

## 恢复时的工程边界

直接恢复旧 Dispatcher 会在 init_plugins 中执行 `_init_llm()`，并将旧 LLM service 注入模块。其后台广播与部分插件直接发送还会绕过新 Claw 的消息记账与出站审计。这与用户要求的旧主脑隔离有冲突，因此本轮没有用启动旧 main.py 的方式补齐功能。

后续接入原业务需要一个独立插件宿主，保留确定的命令与非 LLM 业务逻辑，统一权限、消息结构、发送记账与后台停止接口。对混合插件拆出旧模型调用。接入后的 init、start、stop、分发、失败与发送结果需要进入审计，才能证明业务实际运行。

本轮只修复 sendhook 明确回归并纠正交付范围。旧业务插件遗漏仍然存在，不能把新主链测试通过解读为这些插件已经恢复。
## 现场进程与生效边界

核查时发现本仓库已有 Claw 主进程 PID 21796 与 WeFlow PID 14720。它们不是本轮测试启动的，本轮没有停止或重启它们。当前进程不会自动加载 Python 文件变更，因此不能宣称运行中的 sender 已恢复回切。需要在用户安排的下一次正常重启后生效，本轮没有通过热补丁或桌面操作强行验证。

## 本轮验证

- sendhook、适配器运维与发送队列定向回归共 42 项通过。
- `python -m pytest tests -q` 共 326 项通过，3 个既有依赖弃用警告。
- 测试中的 QQ 启动日志来自带 Popen 替身的测试，不代表实际启动 NapCat。
- 未再次执行真实 preflight，也未再次启动生产主循环。已有运行进程期间，不以并发运行探针或另一个 runtime 的方式验证修复。
- 证据保存在 `C:\MaiWorkspace\audits\claw-20261216`，本轮测试日志文件名为 `sendhook-all-tests.txt` 与 `sendhook-replay-tests.txt`。