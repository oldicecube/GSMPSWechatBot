# Claw v2 验证记录

验证日期为 2026 年 12 月 16 日，环境为 Windows、Python 3.13，工作目录为 `D:\Wechat Bot`。本次没有启动 Claw 生产循环，没有向真实微信或 QQ 群发送消息，没有操作生产微信桌面，也没有停止原有机器人。

## 交付结论

代码、独立配置、自动化回放与本地模拟闭环已完成。生产启动自检仍为失败退出，退出码 2，`ready=false`。当前不能宣称已经通过全部仓库测试或已经具备本机直接上线的全部外部条件。

最终配置下共检查 21 项，其中 18 项 PASS、1 项 FAIL、2 项 BLOCKED。外部条件是 NapCat 不可达、旧 `main.py` 仍运行，以及发送端口 9999 被占用。未通过关闭 QQ、停止旧服务或绕开检查来改变结果。

## 自动化测试

|范围|最终结果|说明|
|---|---|---|
|`python -B -m pytest tests -q`|248 passed，3 warnings，15.88 秒|包括原有根目录基准 205 项及 Claw 回放 43 项|
|`python -B -m pytest tests/claw_replay -q`|43 passed，1 warning，7.64 秒|单独复跑，同一批测试不重复计入总数|
|旧 mai-life 插件|309 passed，1 warning|独立兼容 runner|
|旧 forward_messages_auto 插件|92 passed，1 warning|独立兼容 runner|
|旧 idle_proactive_chat 插件|22 passed，1 warning|独立兼容 runner|
|额外旧 Dashboard 测试|3415 passed，165 failed，22 skipped|共 3602 项，247 个文件中 212 通过、35 失败|
|Python AST 检查|50 个新增或修改 Python 文件通过|不执行生产入口|
|`git diff --check`|通过|无空白错误|

Dashboard 执行约 1029.71 秒。典型失败涉及 fixture 缺少 `model_type`、config-api mock 缺少 `getModelConfig`、i18n 和 DOM 结构等。此次没有修改前端，也没有在封存基线上重新跑同一套测试，因此不能断言已经逐项证明它们全是基线失败。其失败保留为交付缺陷，不以缩小测试范围宣称全仓全绿。

根目录 warnings 涉及 anyio 的 pytest 兼容弃用和既有 Pydantic 属性弃用。旧插件 runner 为 mai-life 提供原历史包名 `mailife`，并允许 Windows asyncio 内部所需的标准库 loopback socketpair，原业务网络禁用 fixture 保持生效。pytest-asyncio 1.5.0 安装在 C 盘专用测试依赖目录，未全局替换 Python 包。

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

## 最终真实 preflight

原始输出保存在 `output/claw/preflight-20261216-final.json`，stderr 单独保留。PowerShell 重定向产物可能为 UTF-16。

|检查|结果|证据范围|
|---|---|---|
|configuration|PASS|独立配置成功解析|
|SELF.md|PASS|人格文件可读|
|SQLite|PASS|独立 schema v2|
|persistent_workspace|PASS|`C:\MaiWorkspace` 可访问|
|Chrome|PASS|专用 profile 路径与权限，没有启动浏览器|
|Playwright|PASS|依赖可用|
|ACP_adapter|PASS|已安装可执行入口|
|ACP_auth|PASS|选中 provider 的本地凭据存在|
|ACP_handshake|PASS|真实 initialize 握手|
|ACP_session|PASS|真实空 session/new，没有发送工程 prompt|
|Embedding_A_memorix|PASS|真实 Embedding API 与独立原生向量存储|
|LLM_decision|PASS|真实 Arbiter JSON 契约，合成输入|
|LLM_renderer|PASS|真实 L4 JSON 与 grounding 校验，输出不发送|
|self_identity|PASS|自身账号配置存在，未输出账号|
|L1_allowlist_wechat|PASS|微信白名单校验，标识脱敏|
|L1_wechat|PASS|WeFlow 鉴权 SSE 响应头，不消费群消息|
|L1_allowlist_qq|PASS|QQ 白名单校验，标识脱敏|
|L1_qq|FAIL|ConnectError，NapCat HTTP 13010 / WS 13011 未监听|
|runtime_exclusion|BLOCKED|现有 `main.py`，检查时 PID 12340|
|sender_port|BLOCKED|发送端口 9999 被占用，没有启动新 sender|
|CDP_port|PASS|专用端口 19222 可用|

自检会调用真实模型和 Embedding API、检查依赖并准备独立状态，不是完全离线或完全无写入模式。它不执行群聊发送、桌面操作、浏览器启动或工程 turn。运行 `--simulate` 才采用隔离离线替身。

## 真实组件探针

### 模型与 Embedding 选择

旧 planner/replyer 路由曾遇到 HTTP 429、空输出与连接超时。修复新 ModelGateway 漏传 `extra_params.reasoning.enabled=false`，加入 provider 最小间隔、有界瞬态重试，并增加回归测试。日志仅记录 HTTP 状态和异常类型，不记录密钥、响应正文与完整 Prompt。

真实业务探针最终通过。NVIDIA 模型分别完成发散 5.699 秒、收敛 6.078 秒、L4 渲染 1.054 秒，生成 restricted_python 微实验与两条验收条件，表达输出通过 Schema。探针没有启动 executor，没有发送消息。详见 `output/claw/real-model-smoke-final.json`。

基于该实测，自主将新独立配置的 decision 与 renderer 都明确设为 `wechat_nvidia_nemotron_3_5_super_vl_free`，超时 45 秒。两个层的配置键仍可独立调整，旧模型配置未修改。探针 JSON 中的 `production_config_changed=false` 描述当次探针的执行行为，后续才作上述独立配置选择。

Embedding 使用已有 `free_nemotron_text_embed_1024`，固定 1024 维。原 OVH BGE 来源持续 429，没有跨向量空间静默 fallback。免费 API 可用性仍有波动，当前探针通过不能保证后续请求一定成功。

### 存储、执行与信源

- `real-memory-smoke.json` 记录真实 Embedding 与原生 A_memorix 的写入、关闭、重开、召回往返，保留 self 身份。使用临时 namespace，未写生产群聊记录。
- `real-appcontainer-smoke.json` 记录真实 Windows AppContainer 微实验，输出 42，生成 sample.csv，并通过独立文件 Verifier，证据一条。临时目录已清理，未发送消息。
- `source-health.json` 记录只读热榜/RSS 获取 10 条素材，来源为 hot-topics 与 RSS。bili 和 it_news 本次 RuntimeError，已显式保留失败。视频配置默认为空，字幕热评仅做契约替身测试，没有真实视频抓取验收。
- ACP 2.16.0 位于 `C:\MaiWorkspace\tools\claw-acp`，隔离 CODEX_HOME 位于 `C:\MaiWorkspace\.claw\codex-home`。custom provider 握手与空 session 通过，没有执行真实工程 turn，也没有完整测试 ChatGPT 登录认证模式。

## 完整离线端到端演练

执行 `python -B claw_main.py --simulate`。最终演练数据库位于 `output/claw/simulation-1797367780/claw_state.db`，摘要保存在 `output/claw/simulation-final.json`。

|环节|最终结果|
|---|---|
|合成群聊刺激|10 条外部合成消息，结构化作者身份|
|闲逛素材与孵化|确定性热榜素材，独立发散/收敛调用|
|任务派发|一个微实验，产物写入隔离演练工作区|
|独立验收|真实文件 Verifier 通过|
|终态与吸收|terminal_status=COMPLETED，status=ABSORBED，absorbed_at 有值|
|社交意图与表达|Arbiter 选择分享，L4 渲染，shared_at 有值|
|出站|1 次模拟发送，0 条真实群聊消息|
|outbox|待消费 0 条|
|Dreaming|完成 1 次|
|模型调用|7 次离线替身调用|
|只读周报|生成 10 条脱敏片段、参与率、沉默比、兴趣、记忆与漂移统计|

此闭环使用真实 SQLite、原生 A_memorix 与文件 Verifier，LLM、transport 和 executor 使用确定性离线替身。不能把这次闭环称为真实生产端到端验收。

周报 CLI 已对该数据库单独运行，源数据库 SHA256 前后不变。版本化样本见 [WEEKLY_AUDIT_SAMPLE.md](WEEKLY_AUDIT_SAMPLE.md)，明确标记“离线合成演练样本”。样本参与率 9.1%、决策沉默比 33.3%、Embedding 探针 17 次且无异常，仅用于说明统计能力，不能推断真实群聊效果。

## 尚未验证与工程边界

1. 真实 Chrome 登录保持、书签、CDP 页面操作、截图与桌面完整任务尚未实测，开发期间没有启动生产浏览器或操作生产桌面。
2. 真实 ACP 工程 turn、故障跨进程恢复在生产模型侧尚未全链实测，恢复逻辑有离线回归。
3. Verifier 的 Python 测试命令运行于宿主子进程，不具备 OS 沙箱隔离。浏览器公网 DNS 检查仍有 DNS rebinding 余地。
4. L4 的事实与时态门控包含自然语言正则，不能证明任意语义陈述为真。Incubator 空泛目标拒绝和目标去重也有启发式边界。
5. 原生 A_memorix 复用其 metadata/vector 层，未迁入旧高层关系图等全部能力，并存在私有 `_generate_id` 方法耦合。旧脏记忆未自动迁移。
6. 旧 Dashboard 未接管新 Claw，不能从旧 UI 控制新运行时。其额外测试失败已经列出。
7. 被 Git 忽略的生产数据库、日志、凭据与会话未归档到 Git。运行产物与本机依赖未推送。

## 复跑命令

以下三组 Python 测试和模拟命令不需要真实群聊发送。

```powershell
Set-Location 'D:\Wechat Bot'
python -B -m pytest tests -q
python -B -m pytest tests/claw_replay -q
python -B scripts/claw_legacy_regression.py mailife
python -B scripts/claw_legacy_regression.py forward
python -B scripts/claw_legacy_regression.py idle
python -B claw_main.py --simulate
python -B scripts/claw_weekly_audit.py --database output/claw/simulation-1797367780/claw_state.db --days 7 --output output/claw/weekly-cli-sample.md
```

重新演练会产生新的独立目录。检查其 JSON 中的 state_db，再把周报命令的数据库路径换成对应目录。

真实外部自检命令如下，不发送群聊消息，但会调用 API 并准备独立存储。

```powershell
python -B claw_main.py --preflight
```

生产切换步骤见 [README.md](README.md)。需要操作人员正常退出旧入口并准备 NapCat 后重新自检。只有全部必需检查 PASS 且退出码 0，才能进入正式运行。
