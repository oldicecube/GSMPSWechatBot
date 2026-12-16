# Claw v2 部署与架构说明

本次重构基于用户逐项规范、已有仓库和所提供的架构审计附件。Gemini 分享页未能读取，不能声明已经逐字核对分享页全文。


## 2026-12-16 启动范围更正与回切修复

sendhook 空闲回切曾被新 L1 适配器硬编码关闭，本轮已修复为完整保留本机配置，并补充离线队列回归。修复在下一次进程启动后生效，未操作生产微信桌面验证 UI 回切。

**原有 30 个顶层命令插件和 8 个自动插件尚未接入新入口。** 原 MC 玩家监控、积分联动与 fx 后台等不会由 start.bat 自动恢复。Grazer 单独复用热榜组件，不代表通用插件加载。此前“整套系统完整拉起”的结论应收窄到新 Claw 主链及已启用的 L1 基础服务。preflight 与离线主链通过均不代表旧业务插件通过。详见 [回切与插件启动核查](SENDHOOK_AND_PLUGIN_STARTUP_20261216.md)。
## 前轮交付状态（启动范围以本轮更正为准）

Claw 新入口、四层执行链、独立 SQLite 与 A_memorix namespace、回放测试和离线模拟闭环已实现。旧 `main.py` 已按用户授权停止。当前配置仅启用微信并停用 QQ/NapCat，仓库 NapCat 与配套 QQ 进程已停止。最终 Python 测试 311 项通过，其中 Claw 回放 106 项。WeFlow 冷启动及真实模型、Embedding、ACP 空会话等前置自检 23 项全部通过。未启动 Claw 实战主循环，没有向真实群聊发送消息，也没有操作微信桌面。

双击仓库根目录 `start.bat` 会经 `scripts/claw_launch.py` 启动 Claw。Launcher 先执行进程与端口互斥检查，按配置复用或准备 WeFlow，再运行完整 preflight。当前 QQ/NapCat 已禁用，不会尝试启动 NapCat。所有已启用前置项通过后才进入运行时。无需切换旧入口或设置旧 runtime 环境变量。

本轮完成微信 rawContent 引用分离、协议方向与作者校验、可信自称同步和每次出站前的唯一会话映射检查。微信 UI sender 仍按名称搜索，最终窗口群 ID 没有实测核验。九份表达/黑话相关文件已恢复到原始引入的官方 MaiBot 1.3.15。五项授权临时文件已备份并移出 D 盘，nginx 保留。本轮未启动生产循环。详见 [本轮取证与恢复报告](WECHAT_IDENTITY_AND_OFFICIAL_RESTORE_20261216.md)。

详细结果见 [VERIFICATION.md](VERIFICATION.md)，改动清单见 [FILES.md](FILES.md)，D 盘候选清单见 [CLEANUP_INVENTORY_20261216.md](CLEANUP_INVENTORY_20261216.md)。

## 归档与分支

|项目|内容|
|---|---|
|封存分支|`maibot-adapter`|
|基线提交|`857b59a18fd66d0ead7b4b9988ba16e511888169`|
|归档标签|`archive/pre-claw-20261216`|
|开发分支|`feat/claw-v2-architecture`|

旧分支与标签已推送，后续重构只提交到新分支。Git 标签可以被有权限的用户移动或删除。应在托管平台为旧分支开启 Branch Protection，并配置 tag ruleset 保护归档标签。

基线保存 Git 管理的文件及当时可加入版本库的改动。被忽略的生产数据库、日志、`config.json`、会话与运行凭据没有放进 Git，这不是这些文件的备份。停机后已将旧数据库与配置备份至 C:\MaiWorkspace\backups\wechatbot-pre-claw-20261216-stopped，共 20 个 SQLite 备份及 2 个 ZIP，详情见验证记录。不要把包含凭据的配置提交到远端。

## 四层边界

### L1 收发与身份

`src/claw/l1/` 支持 WeFlow SSE 与可选的 NapCat OneBot WebSocket，微信出站复用现有发送队列和 HTTP sender，QQ 出站使用 OneBot HTTP。只接受配置白名单内的会话，并从可信入站事件建立出站路由。微信每次出站重新读取会话目录，按群 ID 匹配唯一会话并校验展示名称唯一，目录失败或歧义时拒绝发送。过期白名单项在无对应会话时未激活，不影响其他有效路由。该检查无法替代桌面最终目标核验。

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

表达来源固定为独立的 `data/claw/expressions.sqlite3`。旧 MaiBot.db、旧 slang/style/behavior 库与旧 A_memorix namespace 均不参与 Claw。初始表达表为空，旧原始库不改动。自动导入旧表达已关闭，避免旧数据污染新表达层。

宿主校验完成事实的验收 ID、跨群分享范围和明显的完成/未来时态冲突。自然语言正则不是完整事实证明，仍需通过周报和实际运行观察表达质量。

## 本机依赖

当前 Python 为 3.13。运行依赖见 `requirements-claw.txt`，它复用仓库 requirements 并补充 Playwright 1.61.0。本机现有 Chrome 已被检测到，不需要为了本次测试下载浏览器。

ACP 包安装在 C 盘，避免继续占用空间紧张的 D 盘。

```powershell
python -m pip install -r requirements-claw.txt
npm.cmd install --prefix C:\MaiWorkspace\tools\claw-acp @agentclientprotocol/codex-acp@2.16.0
```

上述安装命令供重新部署使用。本次已具备运行依赖。pytest-asyncio 1.5.0 安装在 `C:\MaiWorkspace\tools\claw-test-deps`，旧测试兼容 runner 会临时加载，未修改全局 Python 包。

## 一键启动与实战前检查

用户双击 `start.bat` 即运行上述 Claw launcher。启动前确认旧入口未运行，并查看启动窗口中的 L1 平台状态与自检结果。当前仅启用微信，QQ/NapCat 配置为关闭，launcher 不会启动或等待 NapCat。启动前会准备或复用 WeFlow。所有启用的平台与其他前置项通过后才进入发送运行时。

--preflight 本身只检测依赖，不启动 WeFlow；WeFlow 未在线时请使用 start.bat，由 launcher 先准备适配器。自检使用真实模型、Embedding、WeFlow 和 ACP 空会话探针，并写入独立 Claw 状态与日志，不会消费群聊事件或发送消息。可单独运行下面命令查看自检结果。正式运行要求全部检查通过。

```powershell
python claw_main.py --preflight
```

保持微信登录、桌面解锁且运行账号权限一致，直接双击 `start.bat`，它会自动执行上述自检。日常无需直接运行旧 `main.py`，也不需要另开 NapCat。停止新运行时在启动窗口按 Ctrl+C。旧配置和旧状态已备份，未删除。

日志与审计见下方体检命令。Prompt 审计默认开启，状态库中会保存截断至 40000 字符的完整输入，可能包含聊天隐私。若不需要逐字取证，可在 `config/claw_config.toml` 将 `[audit].capture_prompts` 设为 false，只保留 SHA256、字符数、请求结果和时间戳。运行时与 launcher 分文件轮转，各约 8 MiB，两组约 16 MiB，SQLite 审计库目前没有自动保留期限，持续使用会增长。五项授权候选移出后 D 盘空间约 1.28 GiB，周报和旧数据备份置于 C 盘。

## 日常只读体检

```powershell
python -B scripts/claw_weekly_audit.py --database data/claw_state.db --days 7 --output C:\MaiWorkspace\audits\claw-weekly-audit.md
```

脚本以 SQLite mode=ro 读取业务库，输出报告文件，不调用模型或收发群聊消息。统计参与率、沉默率、最近十条脱敏互动、任务终态、热情放弃率、领域分布、Embedding 和人格漂移。脱敏依据已知身份映射与标识正则，公开报告前仍需人工检查正文中出现的其他姓名或隐私。
