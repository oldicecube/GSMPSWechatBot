# Claw v2 验证记录

验证日期为 2026 年 12 月 16 日，环境为 Windows、Python 3.13，目录为 D:\Wechat Bot。本文记录分阶段检查结果，文末“sendhook 与插件启动补充复核”为最新交付结论。已按用户授权停止旧 main.py 进程 PID 12340，未重启。未启动 Claw 生产循环，未启动 NapCat，未向真实微信群或 QQ 群发送消息，未操作生产微信桌面。

## 前轮交付结论（历史记录，最新结果见文末）

新架构代码、独立配置、一键启动、审计增强和离线闭环已经通过本轮 Python 回归。真实 preflight 共 25 项，23 PASS、2 FAIL，退出码 2，ready=false。失败项为 NapCat HTTP 13010 和 WebSocket 13011 未监听。WeFlow 鉴权、真实模型、Embedding、原生独立记忆、ACP 空 session 和持久工作区检查通过。当前仍不能宣称本机实战前置条件全满足。

start.bat 会准备配置中的 L1 服务，再由 claw_main.py 执行完整 preflight。NapCat 自动启动后可能需要 QQ 登录，服务健康后才能进入业务循环。此次只对启动器执行 mock 验证，没有双击 start.bat 或运行新生产循环。

## 前轮自动化测试（历史记录）

|范围|最终结果|说明|
|---|---|---|
|python -m pytest tests -q|303 passed，3 warnings|含 Claw 98 项，不重复计数|
|python -m pytest tests/claw_replay -q|98 passed，1 warning|十类故障、微信协议身份、官方恢复与运维回归|
|旧 mai-life 独立基准|309 passed，1 warning|claw_legacy_regression.py mailife|
|旧 forward_messages_auto 独立基准|92 passed，1 warning|claw_legacy_regression.py forward|
|旧 idle_proactive_chat 独立基准|22 passed，1 warning|claw_legacy_regression.py idle|
|本轮离线端到端|通过|真实 SQLite / A_memorix / 文件验收，模型、执行器和发送为替身|

最终微信与官方恢复验证见 final-replay-wechat-official.txt、final-all-tests-wechat-official.txt 与 final-preflight-wechat-official.txt，均位于 C:\MaiWorkspace\audits\claw-20261216。上述旧插件独立基准为上轮留档结果，本轮未重跑。启动器测试还验证正常退出后连续启动可重新取得文件锁。相对封存基线的 58 个 Python 文件 AST、Claw TOML 解析与 git diff --check 通过。Warnings 涉及 pytest 兼容和既有 Pydantic 属性弃用，未影响结果。

上轮另跑旧 Dashboard 得到 3415 passed、165 failed、22 skipped，247 个文件中 35 个失败。问题涉及 fixture、配置 mock、i18n 和 DOM。没有在封存基线逐项对照，不能断言全是基线缺陷。本轮按用户“不管旧 bot”的指示未修复旧 Dashboard，也未再次运行该前端套件。因此不能把 Python 全绿扩展为全仓所有语言套件全绿。

### 十类故障回放映射

|要求|对应测试与断言|
|---|---|
|39806 / 39751 引文隔离|`test_quotes_never_flattened`，正文不含引文，独立 quote 字段，自身 assistant 身份，记忆不混入引用原文|
|39478 分享闭环|`test_39478_absorption_has_no_mandatory_share`，终态、幂等吸收、分享独立，吸收不产生发送|
|7688 ID 纠错|`test_7688_direction_id_cannot_consume_report`，无效方向 ID 不能吸收任务结果|
|368 表达禁用|`test_368_legacy_expression_disabled`，剔除 unchecked、legacy 与泛化复读表达|
|跨模块 Prompt 零污染|`test_cross_module_prompt_zero_pollution`，L4 不接受规划数据，禁止旧 hook 和管理状态注入|
|过期唤醒取消|`test_stale_wake_cancelled` 及 `test_slow_renderer_cannot_send_after_wake_expires`，认领与发送前检查 TTL|
|重复目标去重|`test_duplicate_goal_dedup_global_limit`，目标去重和全局最多三项|
|Verifier 拦截空完成|`test_verifier_blocks_empty_completion`，没有客观验收不能完成|
|Replyer 无矛盾话术|`test_replyer_no_contradictory_claims` 等，已完成结果不能再承诺去做，未验收事实被拦截|
|Embedding 降级阻断|`test_embedding_degradation_blocks_write`，探针失败不写 metadata-only 记忆|

额外回放覆盖多气泡回显、引用或 @ 不改变作者、原生记忆重启与跨群隔离、outbox 故障不阻塞吸收、VERIFYING 重启只重验、ACP session 恢复与 PID 复用保护、L1 本地替身协议、来源抽取、20% 跨领域配额以及模型参数透传。

`incidents.json` 根据故障编号和既有审计摘录重建，是最小脱敏夹具，不是完整原始 WeFlow 报文。它验证新链路的不变量，不能作为重新完成旧系统真实运行日志取证的证明。Gemini 分享页未能读取，本次依据用户逐项规范、仓库与提供的附件实施。


## 前轮真实 preflight（历史记录）

最终控制台记录在 C:\MaiWorkspace\audits\claw-20261216\final-preflight-wechat-official.txt。机器可读结果为 data/claw/preflight-latest.json，原子替换保存。部分 PowerShell 控制台转储为 UTF-16，JSON 本身为 UTF-8。

|检查|结果|证据范围|
|---|---|---|
|configuration|PASS|Claw v2 independent configuration loaded|
|SELF.md|PASS|personality file readable|
|state_disk_space|PASS|1309 MiB free, minimum 64 MiB|
|SQLite|PASS|independent schema v2|
|persistent_workspace|PASS|C:\MaiWorkspace|
|Chrome|PASS|dedicated profile, browser is not launched|
|Playwright|PASS||
|ACP_adapter|PASS|installed executable and entrypoint|
|ACP_auth|PASS|credential presence from local selected provider, no engineering turn|
|ACP_handshake|PASS|ACP initialize|
|ACP_session|PASS|empty engineering session, no prompt or job executed|
|Embedding_A_memorix|PASS|real API probe and native dedicated vector store|
|LLM_decision|PASS|real Arbiter JSON contract, synthetic input|
|LLM_renderer|PASS|real renderer JSON and grounding checks, output never sent|
|legacy_data_isolation|PASS|dedicated memory namespace and expression source|
|self_identity|PASS|configured bot identities present|
|L1_allowlist_wechat|PASS|allowlist checked, identifiers redacted|
|L1_wechat_routes|PASS|2 active destinations uniquely mapped, 2 historical unmatched entries inactive, fresh validation per send|
|L1_wechat|PASS|authenticated SSE headers, no messages consumed|
|L1_allowlist_qq|PASS|allowlist checked, identifiers redacted|
|L1_qq|FAIL|ConnectError|
|L1_qq_websocket|FAIL|ClientConnectorError|
|runtime_exclusion|PASS|[]|
|sender_port|PASS|sender bind availability, no sender started|
|CDP_port|PASS|dedicated Chrome CDP port|

自检会调用真实模型和 Embedding API、创建独立状态表、准备工作区，并产生标记 origin=preflight 的审计事件。它不发送群聊消息，不启动浏览器或桌面任务，不执行工程 turn。QQ WebSocket 探针只鉴权握手后断开，不消费消息帧。

## 真实组件与自主配置选择

decision 和 renderer 当前均设为 wechat_nvidia_nemotron_3_5_super_vl_free，两层可独立配置，timeout 45 秒。这是上轮根据真实探针稳定性作出的自主选择，未修改旧模型源文件。Embedding 使用 free_nemotron_text_embed_1024，固定 1024 维。原 OVH BGE 探针出现 429，没有跨空间静默 fallback。免费服务后续仍可能限流，当前成功不保证持续可用。

上轮保留在 output/claw 的真实组件证据包括 real-model-smoke-final.json、real-memory-smoke.json、real-appcontainer-smoke.json 和 source-health.json。它们分别覆盖孵化双调用和 L4 JSON、记忆写入重开召回、自身身份与 AppContainer 文件产物验收。信源探针获取 10 条素材，bili 与 it_news 当次失败已保留。视频配置为空，字幕和热评只有替身契约测试。

ACP 2.16.0 在 C:\MaiWorkspace\tools\claw-acp，隔离 CODEX_HOME 在 C:\MaiWorkspace\.claw\codex-home。真实 initialize 与空 session/new 通过，没有执行真实工程 turn。Chrome 与 profile 权限通过，没有启动浏览器验证真实登录保持。

## 前轮完整离线演练（历史记录）

使用 src.claw.simulation.simulate，输出目录为 C:\MaiWorkspace\audits\claw-20261216\simulation-wechat-official-final。结果见 result.json，控制台见同级 simulation-wechat-official-final.txt。

|环节|结果|
|---|---|
|群聊刺激|10 条外部合成消息，作者结构化|
|闲逛与灵感碰撞|替身热榜素材，发散与收敛独立调用|
|派发与验收|1 个微实验，独立文件 Verifier 通过|
|任务闭环|terminal_status=COMPLETED，status=ABSORBED|
|分享|SocialIntent 经 L4 渲染，模拟发送 1 次|
|真实消息|0 条|
|Outbox 待消费|0 条|
|Dreaming|1 次|
|离线模型调用|7 次|
|周报|生成，合成样本已标记|

真实 SQLite、原生 A_memorix 与文件验收参与此演练。LLM、transport 和 executor 采用确定性替身。不能称为真实群聊端到端验收。版本化样本见 WEEKLY_AUDIT_SAMPLE.md，参与率 9.1%、沉默比 33.3% 仅用于说明统计功能。

## 旧数据备份与新库状态

停机后备份目录为 C:\MaiWorkspace\backups\wechatbot-pre-claw-20261216-stopped。20 个 SQLite 备份逐个 integrity_check=ok，另有 legacy-config-and-prompts.zip 与 legacy-memorix-native.zip，共 565346392 字节。manifest.json 包含文件路径、大小与 SHA256。配置 ZIP 含密钥，仅本机保存，禁止提交远端。各 SQLite 独立一致，整个 native ZIP 不宣称跨文件全局原子。

旧 MaiBot.db、旧 slang/style/behavior、fun/life 和旧 A_memorix 原件未删除。Claw 仅使用 data/claw_state.db、data/a-memorix/claw-v2 与 data/claw/expressions.sqlite3。表达来源不再指向旧库，缺少独立来源时清空缓存，不导入旧学习表达。

当前生产 Claw 库 messages、tasks、expressions、memory_writes 均为 0，独立记忆没有群聊段落。只读生产周报保存在 C:\MaiWorkspace\audits\claw-20261216\production-weekly-audit-release.md。它明确显示无真实样本，排除了自检与首次 runtime_start 前未标记的历史事件，没有补造十条互动。

## 审计范围与隐私

结构化审计涵盖唤醒发布/认领/过期/完成、决策、任务创建与转换、结果吸收、社交意图和发送、记忆写入、Embedding 与 Dreaming。任务与 outbox 审计随状态事务提交，幂等写入不重复记账。request_id 关联实际 LLM 输入与请求结果。

本轮为后续取证自主开启 audit.capture_prompts。最多保存 40000 字符输入及完整输入 SHA256、截断标识和字符数。状态库可能含敏感聊天，应限制访问。设置为 false 后停止保存新输入正文，历史数据仍保留。provider 响应原文、鉴权 header 和密钥不主动写入审计。周报 SQL 读取前剔除 Prompt 正文，并按已知身份与标识脱敏，公开前仍需人工检查正文隐私。

logs/claw/runtime.log 与 launcher.log 分开写入，避免 Windows 跨进程轮转冲突。各自每文件 2 MiB、3 个备份，单组约 8 MiB，两组约 16 MiB。data/claw_state.db 尚无自动保留期限，完整审计会增长。D 盘当前约余 1.28 GiB。低于 512 MiB 告警，低于 64 MiB 阻断启动。已按用户授权将五项临时文件移出 D 盘，备份全部核对，nginx 未动。自动审批拒绝递归删除后采用可逆移动，C 盘同时保留完整核对备份和移出的原件。

## 尚未验证与工程边界

1. 真实微信/QQ 发送、实际群聊风格、沉默质量与数日自主行为没有实战样本。
2. Chrome 登录保持、书签和桌面完整任务未实测。ACP 真实工程 turn 与生产故障跨进程恢复未全链实测。
3. Verifier 的 pytest/unittest 子进程在宿主运行，不具备 OS 沙箱隔离。浏览器公网检查仍有 DNS rebinding 余地。
4. L4 事实与时态门控、Incubator 空泛目标拒绝、目标去重包含启发式，不能证明任意业务语义正确。
5. A_memorix 复用 metadata/vector 层，仍有私有方法耦合，没有迁入旧高层图能力和旧脏记忆。
6. 旧 Dashboard 不控制 Claw，额外旧前端套件有未修复失败。
7. 原 Gemini 分享页未成功读取，实现依据用户逐项规范、仓库和已提供附件。
8. D 盘剩余约 1.28 GiB，API 限流及 QQ 登录均影响持续运行。五项已授权候选已清理出 D 盘，其他盘点项保留。
9. 微信出站已加会话目录唯一映射校验，桌面 sender 仍按名称搜索首项，尚无最终窗口群 ID 核验。

## 本轮微信与官方恢复补充

详见 [微信身份取证与官方恢复报告](WECHAT_IDENTITY_AND_OFFICIAL_RESTORE_20261216.md)。恢复九份文件以官方 MaiBot 1.3.15 的 baf2bc02e723078d108fafbb3353f69c8929f2bc 为准，没有升级全仓或回接旧主循环。真实只读样本的 39 条自身消息均匹配现有身份，确认的缺陷是 content 丢失引用结构，已改为优先 rawContent。身份依据、拒收和路由校验计数已加入只读周报。最初一次 Embedding 探针失败后，单独复核与最终完整 preflight 通过，仍需关注服务瞬时失败。

## 复跑与启动

```powershell
Set-Location 'D:\Wechat Bot'
python -m pytest tests -q
python -m pytest tests/claw_replay -q
python claw_main.py --simulate
python claw_main.py --preflight
python scripts/claw_weekly_audit.py --database data/claw_state.db --days 7 --output C:\MaiWorkspace\audits\claw-weekly-audit.md
```

正式启动使用原 start.bat。它自动准备配置中的适配器，完整自检通过后才进入新 runtime。当前仅启用微信，QQ/NapCat 已按后续要求停用。此次没有执行生产主循环。


## 2026-12-16 微信单平台启动复核（本节为最新结论）

### NapCat 停用与隔离

生产配置现为 `wechat_enabled=true`、`qq_enabled=false`、`napcat_autostart=false`。本仓库 `depends-data/napcat` 下的 NapCat 启动器与配套 QQ 进程均已停止，进程号与修改前配置保存在 `C:\MaiWorkspace\backups\napcat-disabled-20261216`。仓库 NapCat 启动配置的 autostart 原本为 false，未改动。没有删除 NapCat 安装内容或账号数据，没有停用其他应用。L1 接收和发送统一检查平台开关，禁用平台的历史路由不能继续发送，并记录 `l1_platform_disabled`。

### 一键启动与真实前置检查

保留原 `start.bat`，启动链为批处理 → `scripts/claw_launch.py` → WeFlow 准备或复用 → `claw_main.py` 完整 preflight → 独立 Claw 主循环。当前不会启动、等待或连接 NapCat。启动窗口显示启用平台。模型、Embedding、A_memorix、调度器与三个工作执行器由新 runtime 管理，Chrome 和 ACP 工程作业按需运行。

在真实生产配置下执行与 launcher 相同的互斥检查和适配器准备步骤，WeFlow 冷启动成功。随后实际执行 `python claw_main.py --preflight`，23 项全部 PASS，退出码 0，ready=true。覆盖 WeFlow SSE 鉴权和会话目录、Decision/Renderer LLM API、Embedding 与独立 A_memorix、ACP initialize 与空 session、工作区权限、SQLite、互斥和端口。QQ 检查明确标为 `disabled by configuration`。最终记录在 `C:\MaiWorkspace\audits\claw-20261216\cold-weflow-preflight-final.txt`，机器可读结果为 `data/claw/preflight-latest.json`。

自检结束后优雅停止本次探针启动的 WeFlow。没有运行生产 Claw 主循环，没有启动实际 sender、Chrome 或真实任务，没有向群聊发消息。直接在 WeFlow 未运行时执行 --preflight 会报告连接失败，该模式只检测依赖；start.bat 会先准备 WeFlow，再运行自检。

### 最终自动化验证

|范围|结果|证据文件|
|---|---|---|
|`python -m pytest tests -q`|311 passed，3 warnings|`all-tests-wechat-only-final.txt`|
|`python -m pytest tests/claw_replay -q`|106 passed，1 warning，包含于 311 项|`replay-wechat-only-final.txt`|
|运维测试文件|17 passed，包含于 311 项|`tests/claw_replay/test_operations.py`|
|真实冷启动与 preflight|23/23 PASS，exit 0|`cold-weflow-preflight-final.txt`|
|离线完整闭环及周报 CLI|通过，真实发送 0|`simulation-wechat-only-final/result.json` 与 `weekly-audit-cli.md`|
|生产状态库只读检查|integrity ok，messages/tasks/signals/sends/memory_writes 均为 0|`weekly-production-wechat-only-final.md` 为只读周报|

证据目录为 `C:\MaiWorkspace\audits\claw-20261216`。Warnings 为已有 pytest 和 Pydantic 弃用提示。初次出现的 5 个回放失败由离线配置关闭 L1、协议夹具仍尝试使用适配器导致。本轮让本地 fake HTTP/SSE 协议测试显式开启对应平台，未放宽生产禁用门控，修复后上述最终全套均通过。旧前端 Dashboard 与旧插件独立基准本轮未重跑，不能将本轮 Python 结果扩展为全仓所有语言套件通过。

保留的启动回归实际通过 Windows cmd.exe 执行临时目录中的原版 start.bat，替换的只有临时子脚本。覆盖含空格目录、UTF-8 环境、正常与非零退出、退出后周报调用。另覆盖微信冷启动准备、仅启动微信监听、禁用平台出入站阻断、主循环三条后台协程启动及停止清理、Embedding 不可用时在 L1 启动前拦截。上述测试没有操作生产微信桌面或真实收发服务。

### 离线闭环与审计可用性

最终演练使用独立的真实 SQLite、A_memorix 存储和文件验收，模型、执行器和发送为确定性替身。10 条合成外部消息与模拟闲逛素材触发独立发散/收敛调用，产生 1 个微实验。Verifier 验收文件后任务 COMPLETED → ABSORBED，SocialIntent 经 L4 渲染并模拟发送 1 次。Dreaming 执行 1 次，模型替身共调用 7 次，Outbox 待消费数为 0。真实群聊消息发送数为 0。周报 CLI 已生成含 10 条脱敏互动切片、决策时间线和任务/记忆指标的样本。

运行时审计入口保持 `logs/claw/runtime.log`、`logs/claw/launcher.log`、`data/claw_state.db` 和 `data/claw/preflight-latest.json`。前置探针标记 origin=preflight，周报排除该类记录，避免混入运行效果指标。Prompt 捕获仍按配置开启，上限 40000 字符，含群聊隐私，请控制访问权限。日志有轮转，SQLite 没有自动保留期，D 盘约剩 1.28 GiB，需持续关注空间与备份。修改前配置与旧数据均保留在既有 C 盘备份目录。

### 当前可行性与未实测边界

启动依赖、配置、离线生命周期和核心故障不变量已通过。理论上可通过原 start.bat 启动当前微信单平台系统，并执行统一仲裁、异步任务、独立验收、记忆写入与可选择沉默的表达流程。没有保证实际模型每次选择均符合预期。微信 UI sender 仍按名称搜索，会话目录校验不能证明最终桌面窗口选对。真实投递、Chrome 登录保持、ACP 真实工程 turn、连续数日的群聊自然程度/自主规划与 API 限流恢复尚未实战验证。

保持微信已登录、桌面解锁且运行账号权限一致后，双击根目录 start.bat 即可。启动器会重新自检，当外部服务、限流或权限检查失败时退出，不开启发送循环。不需要另开旧 main.py、NapCat 或手动启动 Chrome。停止时在启动窗口按 Ctrl+C。当前保留规划 45 分钟、闲聊候选 20 分钟、闲逛 30 分钟、每日主动分享上限 3 次以及 00:00–08:00 安静时段，短时间沉默属于允许行为。

## sendhook 与插件启动补充复核

本轮针对用户指出的回切失效及业务插件缺失复核，已确认两者真实存在。L1Adapters.start 原先强制关闭空闲回切并覆盖 sender 子配置，现已改为深拷贝保留本机完整配置。此前关于 start.bat 能完整拉起所有原业务的表述撤回，新入口未加载 30 个顶层命令插件与 8 个自动插件，MC 监控、fx 后台等仍然缺失。本轮没有移植这些插件，也没有恢复旧 Dispatcher 或旧主脑。

|验证范围|本轮结果|
|---|---|
|sendhook、operations、background_send_queue 定向回归|42 passed，1 warning|
|python -m pytest tests -q|326 passed，3 warnings|
|python -m pytest tests/claw_replay -q|121 passed，1 warning，已包含于 326 项|
|生产 UI 回切|未实测，替身 sender 与 HTTP server 隔离真实桌面|
|真实 preflight|本轮未重跑|
|旧业务插件恢复|未实现，已完成库存与依赖核查|

本轮发现已有 Claw PID 21796 与 WeFlow PID 14720，均未被本轮测试启动、停止或重启。文件修复需要在下一次正常进程重启后生效，当前运行中的旧代码不能算已修复。本轮没有发送真实群聊消息或操作生产微信桌面。

测试证据位于 `C:\MaiWorkspace\audits\claw-20261216`，文件名为 `sendhook-all-tests.txt` 与 `sendhook-replay-tests.txt`。详见 SENDHOOK_AND_PLUGIN_STARTUP_20261216.md。