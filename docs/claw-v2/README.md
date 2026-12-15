# Claw v2 部署与架构说明

本次重构基于用户逐项规范、已有仓库和所提供的架构审计附件。Gemini 分享页未能读取，不能声明已经逐字核对分享页全文。

## 当前交付状态

独立入口、四层执行链、持久状态、原生 A_memorix 网关、回放测试与离线演练已经实现。本机生产自检尚未全绿。旧 `main.py` 进程占用发送端口，NapCat HTTP/WS 当前不可达。开发期间没有停止旧服务，没有启动 Claw 生产循环，没有向真实群聊发送消息，也没有操作生产微信桌面。

详细测试结果见 [VERIFICATION.md](VERIFICATION.md)，完整改动清单见 [FILES.md](FILES.md)。

## 归档与分支

|项目|内容|
|---|---|
|封存分支|`maibot-adapter`|
|基线提交|`857b59a18fd66d0ead7b4b9988ba16e511888169`|
|归档标签|`archive/pre-claw-20261216`|
|开发分支|`feat/claw-v2-architecture`|

旧分支与标签已推送，后续重构只提交到新分支。Git 标签可以被有权限的用户移动或删除。应在托管平台为旧分支开启 Branch Protection，并配置 tag ruleset 保护归档标签。

基线保存 Git 管理的文件及当时可加入版本库的改动。被忽略的生产数据库、日志、`config.json`、会话与运行凭据没有放进 Git，这不是这些文件的备份。生产切换前应另外保留它们的受控副本。不要把包含凭据的配置提交到远端。

## 四层边界

### L1 收发与身份

`src/claw/l1/` 直接接入 WeFlow SSE 与 NapCat OneBot WebSocket，微信出站复用现有发送队列和 HTTP sender，QQ 出站使用 OneBot HTTP。只接受配置白名单内的会话，并从可信入站事件建立出站路由。

微信 SSE 使用 Bearer header，token 不进入查询字符串。自身身份来自明确配置的账号、WeFlow 自身 wxid 与 QQ 自身账号。普通 UI 目标昵称不能充当自身账号。`utils/message_identity.py` 与旧 `core/worker.py` 共用回显分类逻辑。

消息契约分别保存正文 `self_text`、引文作者 `quote_author`、引文正文 `quote_text`、引文 ID、附件与 `is_self_message`。`processed_plain_text` 和记忆正文只包含本条消息的作者正文。历史中自己的消息使用 `role=assistant`、`sender=self`、`is_self=true`，其他成员使用 `role=user`。独立的 quote 字段保留引文归属。

发送成功先记录唯一自身事件。之后的自身多气泡回显通过发送记录比对过滤，既不再次唤醒，也不重复写记忆。回显无法匹配时仍按自身消息保存，不归给群友。出站失败或中断保留 `UNCERTAIN`，重启不盲目重发。

### L2 唯一控制面

`ClawState` 存在 `data/claw_state.db`，包括能量、情绪、模式、专注度、活跃兴趣数、电脑快照与注意力栈。所有唤醒先进入持久化信号队列，单个 Arbiter 串行仲裁。闲置信号没有专用发言通道。Dreaming 与社交决策共用决策锁，执行器在后台异步运行。

每次只选择一个 30–90 分钟微规划。最多三个活跃任务，最多一个非 ACP 前台微实验，ACP 工程任务可在上限内后台并存。每日留白、夜间安静、社交间隔、主动发言上限与明确拒绝边界由宿主执行。@ 提醒可以打断注意力，注意力栈到期后恢复。能量随决策、实验与休息变化，不用于模拟真实生理指标。

Grazer 复用 `plugins/hot-topics/hot_core.py`，同时读取 RSS/Atom 与配置的 B 站视频字幕、热评。低成本去重和屏蔽词过滤后，候选充足时保留 20% 跨领域随机配额。来源失败写审计事件，不虚构素材。`video_urls` 默认为空，没有擅自选择固定视频。

Incubator 使用独立发散和收敛调用，生成带客观验收条件的具体实验。代码在 Schema 层拒绝空泛的短目标。该启发式无法覆盖所有语义改写，目标是否有价值仍取决于模型质量。

### 任务、结果与分享

```text
CREATED → DISPATCHED → RUNNING → VERIFYING
                                  ↓
                COMPLETED / FAILED / TIMED_OUT / CANCELLED
                                  ↓
                              ABSORBED
```

终态、结果吸收、是否分享分别记录。终态与 `task_outcome` outbox 同事务写入，吸收使用任务 ID 和事件 ID 双重幂等约束。结果吸收不会强制生成社交报告，分享只由 Arbiter 在当前群聊语境中选择。

启动会对账未结束任务与未吸收结果。VERIFYING 任务只重新验收。持有 ACP session 的任务尝试恢复，其他失联执行标记失败或超时。重启后的已认领唤醒标记中断，过期唤醒取消。目标归一化和 24 小时去重是词法判断，没有宣称具备通用语义去重。

Outbox 按结果吸收优先处理，记忆故障按指数退避重试。写记忆失败不会丢掉已持久化的任务终态，也不会切换成 metadata-only。

### 统一记忆与夜间整理

复用原生 A_memorix `MetadataStore`、`VectorStore`，使用独立目录 `data/a-memorix/claw-v2`。没有加载旧 SDK kernel、NativeRuntime、fun_system、mai-life 或全局 planner hook。旧脏记忆没有自动迁入新空间，现有关系图等旧高层功能也没有全部搬进新主循环。

启动和每次写入前执行真实 Embedding 探针。维度不匹配、全零、非有限值或 API 错误都会显式失败。写入保留来源类型、作者身份、原始事件或验收凭据。外部文字不能改写 SELF。原文相同但作者或事件不同的消息不会合并归属。

L2 和 L4 默认分别选择已经通过真实业务 Prompt 探针的 `wechat_nvidia_nemotron_3_5_super_vl_free`，两个选择项可以独立更换。没有复用旧 planner/replyer 路由中本次持续 429 的优先模型，避免每一步先等待失效来源。模型生成参数中的 reasoning 禁用设置会透传，保留配置的请求间隔与有限瞬态重试。超时为 45 秒。

新配置固定使用已有的 `free_nemotron_text_embed_1024` 模型，1024 维并发送 dimensions 参数。此前 OVH BGE 路由出现持续限流，因此为新命名空间选择该模型。旧模型配置未修改。向量空间指纹固定，不能仅因维度相同就替换模型。如果换 Embedding 模型，应使用新命名空间或明确重建索引。

Dreaming 每夜按配置衰减热情、取消低热情任务、提炼有证据的经历和明确关系边界，并检查 SELF 哈希与模型评估的漂移。跨群整理结果写到私有 stream，避免在其他群召回。不会自动修改 SELF。

### L3 执行与独立验收

- `restricted_python` 使用现有 Windows AppContainer，无网络的标准库微实验。程序在临时当前目录生成小型文本产物，宿主复制到 `projects/<task_id>/`。
- `self_pc` 使用 `C:\MaiWorkspace` 下的独立持久 Chrome profile、notes、projects、jobs、evidence。默认 headless，通过 Playwright 控制并开放独立 CDP 19222。桌面路径复用 SandboxBridge，没有操作生产微信桌面。
- `codex_async` 复用 ACPConnection，持久化 session、进程与创建时间，派发后不等待工程完成。使用独立 CODEX_HOME，只继承选中的 provider 与模型配置，不继承旧 hooks、插件和 MCP。
- Verifier 独立检查文件存在/内容/新鲜度、图像格式、DOM selector 证据或 Python 测试退出码。非空文本结论不能作为完成凭据。

边界需要明确。Verifier 的测试命令运行在宿主子进程，限制为 Python pytest/unittest 和参数数组，但不是 OS 沙箱。浏览器公网地址检查仍可能存在 DNS rebinding 风险。文件和 DOM 证据能证明限定条件，不能证明所有业务语义。A_memorix 适配对上游私有 ID 方法仍有少量耦合。ACP 的真实工程 turn、浏览器登录保持与桌面任务尚未端到端实测。

### L4 表达

L4 仅消费 SocialIntent 和独立 SELF 文本，包含情绪、要点、结构化历史、关系边界和已经验收的产物引用。任务队列、执行报告原文、规划状态和旧 hook 不进入 L4 Prompt。

旧表达库以只读方式导入独立清洗表，仅保留 checked=1、非 legacy、非泛化复读场景的数据，保留已有语用条件。没有捏造无法恢复的原始场景。最多按当前内容匹配两条可选表达，不读取旧 30% 随机强制黑话策略。原始 MaiBot.db 未改动。

宿主校验完成事实的验收 ID、跨群分享范围和明显的完成/未来时态冲突。自然语言正则不是完整事实证明，仍需通过周报和实际运行观察表达质量。

## 本机依赖

当前 Python 为 3.13。运行依赖见 `requirements-claw.txt`，它复用仓库 requirements 并补充 Playwright 1.61.0。本机现有 Chrome 已被检测到，不需要为了本次测试下载浏览器。

ACP 包安装在 C 盘，避免继续占用空间紧张的 D 盘。

```powershell
python -m pip install -r requirements-claw.txt
npm.cmd install --prefix C:\MaiWorkspace\tools\claw-acp @agentclientprotocol/codex-acp@2.16.0
```

上述安装命令供重新部署使用。本次已具备运行依赖。pytest-asyncio 1.5.0 安装在 `C:\MaiWorkspace\tools\claw-test-deps`，旧测试兼容 runner 会临时加载，未修改全局 Python 包。

## 从冷备份切换到生产

下面步骤会启动实际服务，仅在明确准备实战时执行。此次开发没有执行它们。

1. 在旧机器人的控制台按 Ctrl+C 正常退出 `main.py`，等待旧发送服务退出。不要同时保留两个入口。旧入口退出时可能连带关闭它拥有的 WeFlow/NapCat，需要确认后重新准备这些服务。
2. 在独立终端准备 WeFlow。若 5031 已有健康实例，不重复启动。按现有 wrapper 的启动方式，优先使用仓库 `WeFlow.exe`。

```powershell
Set-Location 'D:\Wechat Bot\weflow-core'
.\WeFlow.exe dist/index.js 'D:\Wechat Bot\config.json'
```

若本机没有 `WeFlow.exe`，现有 wrapper 的兼容方式是使用 `node dist/index.js`。应先核对部署目录和微信接入配置。

3. 按现有配置准备 NapCat，检查 QQ 已登录、HTTP 13010 与 WS 13011 可达。可使用仓库脚本，`-IfConfigured` 只在已配置自动启动时生效。

```powershell
Set-Location 'D:\Wechat Bot'
powershell.exe -NoProfile -File .\scripts\start_napcat.ps1 -IfConfigured -Background
```

4. 核对 `config.json` 的白名单、自身 wxid、WeFlow token，以及 bot_config 中的 QQ 账号和允许群。`claw_config.toml` 默认继承这些生产配置，没有扩大允许群范围。核对模型凭据和独立持久工作区权限。
5. 执行自检，退出码为 0 且所有检查 PASS 后再启动。

```powershell
Set-Location 'D:\Wechat Bot'
python -B claw_main.py --preflight
python -B claw_main.py
```

生产启动本身会再次运行自检并持有独立 writer lock。当前任一必需项不通过就拒绝进入主循环。不要通过关闭 QQ 或移除互斥检查伪造通过。

初次启动会进行真实信源读取、记忆探针与模型调用，并可能在白名单群聊发言。旧 Dashboard 不控制 Claw 的状态和配置，不应把旧 WebUI 的开关当成新运行时开关。

停止 Claw 使用其终端的 Ctrl+C。需要回退时先确认 Claw 完全退出，再启动旧 `main.py`。两个入口均有同仓库进程检查，新入口还有 writer lock 和端口检查。旧状态库与新状态库隔离，回退不会自动合并新记忆。

## 日常只读体检

```powershell
python -B scripts/claw_weekly_audit.py --database data/claw_state.db --days 7 --output output/claw/weekly-audit.md
```

脚本以 SQLite mode=ro 读取业务库，输出报告文件，不调用模型或收发群聊消息。统计参与率、沉默率、最近十条脱敏互动、任务终态、热情放弃率、领域分布、Embedding 和人格漂移。脱敏依据已知身份映射与标识正则，公开报告前仍需人工检查正文中出现的其他姓名或隐私。
