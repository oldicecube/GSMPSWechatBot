# 完整改动文件清单

相对于封存基线 857b59a18fd66d0ead7b4b9988ba16e511888169 共 63 个版本化文件。包含上轮新架构与本轮启动、隔离、审计增强。生产数据库、原始日志、凭据与本机依赖未加入 Git。

|文件|用途|
|---|---|
|`claw_main.py`|独立生产入口、互斥保护、自检和离线演练 CLI|
|`config/SELF.md`|人格底色与边界，外部内容无写权限|
|`config/claw_config.toml`|独立配置、模型路由、信源与阈值|
|`core/__init__.py`|修复根目录 core 命名空间与测试导入兼容|
|`core/worker.py`|旧收发链复用共享自身回显分类|
|`docs/claw-v2/CLEANUP_INVENTORY_20261216.md`|全 D 盘及仓库脚本、临时目录候选清单，供用户决定删除|
|`docs/claw-v2/FILES.md`|本次完整版本化改动清单|
|`docs/claw-v2/README.md`|架构、备份、原 start.bat 实战启动与限制说明|
|`docs/claw-v2/VERIFICATION.md`|最终验证结果、外部阻断与重跑命令|
|`docs/claw-v2/WEEKLY_AUDIT_SAMPLE.md`|明确标记的离线合成体检样本|
|`main.py`|保留旧入口，仅添加反向运行互斥保护|
|`plugins/idle_proactive_chat/plugin.py`|旧闲置信号由高优先级降为低优先级|
|`requirements-claw.txt`|复用运行依赖并固定 Playwright 版本|
|`scripts/claw_launch.py`|新入口启动器、双击互斥、L1 服务准备与 preflight 门控|
|`scripts/claw_legacy_regression.py`|旧插件独立回归 runner 和 Windows 测试兼容|
|`scripts/claw_weekly_audit.py`|只读 SQLite Markdown 周报与脱敏切片|
|`src/A_memorix/core/__init__.py`|存储导入惰性化，隔离旧 runtime 与 hook|
|`src/A_memorix/core/runtime/__init__.py`|保留旧导出兼容并按需加载|
|`src/A_memorix/core/utils/summary_importer.py`|记忆摘要导入不再平铺引用组件|
|`src/chat/message_receive/message.py`|入站 processed_plain_text 排除引文原文|
|`src/claw/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/config.py`|独立配置校验、路径解析与账号收集|
|`src/claw/contracts.py`|消息、任务、SocialIntent、验收契约和状态机|
|`src/claw/core/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/core/arbiter.py`|统一仲裁、滚动规划、沉默休息与注意力恢复|
|`src/claw/core/bus.py`|持久信号、TTL、认领与重启对账|
|`src/claw/core/events.py`|唤醒与任务结果事件契约|
|`src/claw/core/grazer.py`|热榜/RSS/视频采集与跨领域配额|
|`src/claw/core/incubator.py`|独立发散和收敛、可验收实验生成|
|`src/claw/core/social_service.py`|社交边界、发送幂等与过期后禁止发送|
|`src/claw/core/state.py`|唯一 ClawState 与 ComputerSnapshot|
|`src/claw/core/state_store.py`|SQLite WAL、事务、状态与审计表|
|`src/claw/core/task_service.py`|任务全状态机、outbox、幂等吸收与目标去重|
|`src/claw/l1/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/l1/adapters.py`|WeFlow SSE、NapCat WS/HTTP 与真实发送适配|
|`src/claw/l1/normalize.py`|正文、引文、媒体与身份结构化分离|
|`src/claw/llm.py`|独立 HTTP 模型网关、推理参数透传、限频与重试|
|`src/claw/memory/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/memory/dreamer.py`|热情衰减、关系边界与人格漂移检查|
|`src/claw/memory/memory_gateway.py`|原生 A_memorix、Embedding 强探针与来源门控|
|`src/claw/observability.py`|父子进程独立轮转日志与原子 preflight 结果保存|
|`src/claw/preflight.py`|真实依赖与业务 JSON 契约自检，不发送群聊消息|
|`src/claw/runtime.py`|独立主循环、统一事件与后台执行集成|
|`src/claw/runtime_support.py`|运行互斥、端口检测与明确拒绝识别|
|`src/claw/simulation.py`|完全隔离的确定性本地闭环与合成周报样本|
|`src/claw/sources.py`|公网 URL 校验、RSS/Atom、B站字幕和热评提取|
|`src/claw/style/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/style/maibot_renderer.py`|纯 SocialIntent 表达、表达清洗与完成事实门控|
|`src/claw/workers/__init__.py`|包入口，维持新架构模块边界|
|`src/claw/workers/acp_environment.py`|隔离 Codex 配置与 provider 继承|
|`src/claw/workers/codex_async.py`|真实 ACP 异步派工、session 恢复与进程归属检查|
|`src/claw/workers/restricted_python.py`|真实 Windows AppContainer 微实验适配|
|`src/claw/workers/router.py`|异步执行路由、超时、取消与独立验收|
|`src/claw/workers/self_pc.py`|持久 Chrome、Playwright/CDP、SandboxBridge 与快照|
|`src/claw/workers/verifier.py`|文件、测试、截图与 DOM 客观验收|
|`src/claw/workers/workspace.py`|工作区目录准备与路径越界检查|
|`src/services/send_service.py`|出站正文与引用组件分离|
|`start.bat`|原一键入口改为仅启动 Claw，退出后生成只读周报|
|`tests/claw_replay/incidents.json`|按故障编号和审计摘录重建的最小脱敏夹具|
|`tests/claw_replay/test_incidents.py`|十类故障回放及记忆、幂等和离线闭环测试|
|`tests/claw_replay/test_operations.py`|一键启动、QQ 握手、表达隔离、审计隐私与幂等回归|
|`tests/claw_replay/test_recovery_and_transport.py`|恢复、真实适配契约替身、隔离和网关回归|
|`utils/message_identity.py`|自身多账号、别名与回显统一判定|

## 本机生成内容

- data/claw_state.db、data/a-memorix/claw-v2、data/claw/preflight-latest.json 与 logs/claw 为新运行时私有数据。
- C:\MaiWorkspace\backups\wechatbot-pre-claw-20261216-stopped 保存停机后的 20 个 SQLite 与 2 个 ZIP，不提交远端。
- C:\MaiWorkspace\audits\claw-20261216 保存本轮测试、自检、扫描和离线演练证据。
- output/claw 保存上轮组件探针和测试产物。
- C:\MaiWorkspace 的 ACP、独立 Codex home、Chrome profile 和持久产物不加入 Git。
- 版本化周报为明确标记的合成样本，原始生产聊天内容与完整 Prompt 不提交。
