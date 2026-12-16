# D 盘清理候选盘点

盘点日期为 2026 年 12 月 16 日。下表保留清理前的历史盘点，最新执行结果见下一节。

## 已执行的授权清理

用户授权后，五项明确候选已移出 D 盘，nginx 保留。范围为 db-recovery-20261117、db-repair-20261118-013616、MaiBot-before-expression-time-repair-20261031.db、maibot-reference 和 QQ_9.9.33_260813_x64_01.exe 安装包。合计约 844.96 MiB，原五个路径均已不存在。其他盘点项没有自动清理。

备份位于 C:\MaiWorkspace\backups\cleanup-20261216，五项逐文件 SHA256 核对通过，见 manifest.json。自动审批拒绝递归删除后采用可逆跨盘移出，C 盘保留备份及移出的原件，存在重复备份。D 盘当前可用约 1.28 GiB。详细过程与剩余风险见 [本轮报告](WECHAT_IDENTITY_AND_OFFICIAL_RESTORE_20261216.md)。

## 清理前结论与范围

D 盘剩余空间约 463 MiB，已经不适合长期积累数据库、截图和运行日志。优先考虑历史恢复副本、验收临时目录和缓存。顶层 scripts 约 2.02 MiB，tests 约 0.94 MiB，包含扫描时缓存。删掉测试源码节省的空间很少。

全 D 盘按文件逻辑大小扫描，没有跟随 reparse point。System Volume Information 无权读取，扫描不是磁盘块占用核算，也没有对文件内容做全盘重复哈希。详细原始清单位于本机 C 盘的 audits/claw-20261216/disk_inventory.json 与 repository_sizes.json，不能据文件名判定其他业务数据无用。

## 顶层占用

|目录或文件|逻辑大小 MiB|处理意见|
|---|---|---|
|D:\Wechat Bot|6115.10|本次重点，按下表决定|
|D:\maibot|955.38|另一个旧仓库，确认无服务依赖后可归档|
|D:\Print Server|702.40|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\PrintServer-QA-Chrome|563.24|浏览器测试 profile，确认无运行或登录保留需求后可归档|
|D:\nginx|373.43|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\Print-Web-Workshop-QA.local|342.27|浏览器测试 profile，确认无运行或登录保留需求后可归档|
|D:\Print Web|179.45|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\codex-worktrees|140.97|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\node-v22|93.97|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\nailongMini|29.35|需确认归属，本次保留|
|D:\PrintServer-Sumatra-tree.json|1.89|需确认归属，本次保留|
|D:\Print|0.52|需确认归属，本次保留|
|D:\新建文本文档.txt|0.16|需确认归属，本次保留|
|D:\PrintServer-Sumatra-source-list.json|0.13|需确认归属，本次保留|
|D:\PrintServer-Print-copies.cpp|0.09|需确认归属，本次保留|
|D:\ssl|0.05|涉及其他业务、运行依赖或 worktree，本次保留|
|D:\Downloads|0.02|需确认归属，本次保留|
|D:\B站鉴史标签报告-2026-11-01T18-33-54-298Z.txt|0.01|需确认归属，本次保留|
|D:\__pycache__|0.00|需确认归属，本次保留|
|D:\$RECYCLE.BIN|0.00|需确认归属，本次保留|

## 优先候选

仓库 temp 共约 1078.24 MiB，872 个直接子项。以下是其中重点候选，不能将表内合计与整个 temp 重复相加。

|精确路径|MiB|建议|
|---|---|---|
|`D:\Wechat Bot\temp\db-recovery-20261117`|299.90|历史恢复证据，确认无需取证后归档或删除|
|`D:\Wechat Bot\temp\db-repair-20261118-013616`|148.82|历史恢复证据，确认无需取证后归档或删除|
|`D:\Wechat Bot\temp\MaiBot-before-expression-time-repair-20261031.db`|49.07|历史恢复证据，确认无需取证后归档或删除|
|`D:\Wechat Bot\temp\community-ro-audit-4z7d98lf`|44.80|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\community-ro-audit-iy0idwfk`|44.80|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\maibot-reference`|47.16|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\qq-adapter-research-20261029`|35.14|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\dsh-our-free-model`|34.61|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\bilibili`|28.08|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\expression-source-repair-20261029-220814`|22.98|历史恢复证据，确认无需取证后归档或删除|
|`D:\Wechat Bot\temp\appcontainer-probe`|22.82|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\maibot-plugin-install-20261029`|16.44|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\temp\anima-connection-fix`|13.78|历史验收、研究或下载产物，确认没有活动作业后可删除|
|`D:\Wechat Bot\depends-data\napcat\installers\QQ_9.9.33_260813_x64_01.exe`|300.01|安装包候选。已安装客户端位于另一路径，保留重新安装能力后可删安装包|
|`D:\nginx\logs\access.log`|256.98|其他业务日志。建议由该业务确认保留期后轮转归档，不在服务运行时直接删|

全盘 Python 与测试缓存合计 67.48 MiB，其中本仓库约 47.91 MiB。可重建缓存属于低风险候选，但它们与 temp 表中的目录存在包含关系。

## 旧运行内容与污染风险

|路径|观察或风险|处理状态|
|---|---|---|
|data/MaiBot.db|expressions 共 2398 条，其中 checked=1 仅 12 条，旧聊天与表达可能混入新风格|20 库备份之一。Claw 不再读取它|
|data/llm_learning.sqlite3|旧黑话、风格、行为学习表|已备份。Claw 无读取链路|
|data/memory.sqlite3|旧记忆与归属风险|已备份。Claw 无读取链路|
|data/a-memorix，排除 claw-v2|旧来源不明记忆、图及旧向量空间|元数据 SQLite 和原生文件包均已备份。新命名空间独立|
|data/plugins/wechatbot.autonomous-life/fun.sqlite3 与 life.sqlite3|旧自主报告和计划|已备份。新主循环不加载旧模块|
|data/legacy_import 与 data/plugins 下旧学习库副本|重复历史导入，可能被误用|已备份。保留原件，未导入 Claw|
|data/emoji、prompt_imgs、images|约 720、393、126 MiB 的旧媒体资产|不会自动进入新 Prompt。可能含有用户素材，未逐内容备份审查，保留待用户判断|
|data/backups 与 data/snapshots|历史回滚材料|不等同于当前最终备份，不在本轮自动删除范围|

最终停机后备份位于 `C:\MaiWorkspace\backups\wechatbot-pre-claw-20261216-stopped`，共 20 个完整性检查为 ok 的 SQLite 快照，另有配置 Prompt 压缩包与 A_memorix 原生文件包，总计约 539.16 MiB。manifest.json 保存路径和 SHA256。配置包包含密钥，备份只保存在本机，不提交远端。第一次在线备份也保留在同级不带 stopped 后缀的目录。

清理采用新运行路径隔离，没有清空旧原始数据库。新状态库 messages、tasks、expressions、memory_writes 均为 0，新 A_memorix paragraphs 为 0。启动时来源不存在也清掉新表达缓存，避免历史缓存残留。

## 应保留的运行依赖

- src/claw、claw_main.py、config/SELF.md、config/claw_config.toml，以及真实模型路由和生产收发配置。
- core/weflow_headless.py、core/wechat_sender、WeFlow 已编译产物、所需 node_modules、src/A_memorix 存储原语、src/computer、src/agent，以及 plugins/hot-topics/hot_core.py 依赖。
- depends-data/napcat/qq-client 与 NapCat 注入运行文件。安装包与已安装运行目录应分别判断。
- data/claw_state.db、data/a-memorix/claw-v2、data/claw 的运行登记，以及 C:/MaiWorkspace 的 Chrome profile、projects、notes、jobs、证据和工具。
- .git 与 git worktree 管理数据。不能直接删掉 object pack 或把 worktree 当重复文件夹处理。
- tests/claw_replay 是新架构回归保障。原 tests 中有收发和身份回归，本轮全部通过，不建议为不到 1 MiB 的收益删除。

## 顶层 scripts 逐项意见

扫描时共 112 项，新增 claw_launch.py 另列为必需启动入口。下表历史脚本属于归档候选，依据其用途与新主循环调用范围分类。未执行任意 live、send、focus 或修复类脚本，也未证明旧脚本在其他业务中毫无用途。Git 已跟踪的文件可从归档基线恢复，未跟踪项需要单独备份。

|相对路径|字节|Git 跟踪|建议|
|---|---|---|---|
|scripts/claw_launch.py|新增|本轮提交|保留，新一键启动入口|
|`scripts/account_identity_acceptance.py`|7586|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/adopted_config_acceptance.py`|9435|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/adopt_maibot_model_pool.py`|4365|是|历史工具，核对其他业务引用后归档|
|`scripts/alert_source_acceptance.py`|4116|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/anima_connection_billing_acceptance.py`|6561|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/at_only_reply_acceptance.py`|10595|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/backfill_high_frequency_learning.py`|2204|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/bind_entry_acceptance.py`|6225|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/business_prompt_acceptance.py`|19128|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/bv_short_link_acceptance.py`|14695|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/claw_legacy_regression.py`|2414|是|保留，当前启动、维护或回归工具|
|`scripts/claw_weekly_audit.py`|6153|是|保留，当前启动、维护或回归工具|
|`scripts/clean_adopted_shell_config.py`|7496|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/clean_inactive_chat_data.py`|6562|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/community_context_acceptance.py`|14825|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/community_runtime_audit.py`|11723|是|历史工具，核对其他业务引用后归档|
|`scripts/configure_autonomous_life.py`|7136|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_embedding_backups.py`|3855|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_free_api_routes.py`|2135|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_llm_latency_repair.py`|6222|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_napcat.py`|10167|是|保留，当前启动、维护或回归工具|
|`scripts/configure_native_web_search.py`|3396|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_nvidia_deepseek.py`|4424|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_ovh_free_apis.py`|2284|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/configure_preferred_free_apis.py`|5475|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/decode_lx_scripts.py`|3455|是|历史工具，核对其他业务引用后归档|
|`scripts/embedding_failover_acceptance.py`|5123|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/embedding_route_health.py`|4658|是|历史工具，核对其他业务引用后归档|
|`scripts/group_feature_acceptance.py`|13683|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/gsmps_config_acceptance.py`|1518|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/identity_relay_acceptance.py`|16657|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/install_vb_cable.bat`|2058|是|历史工具，核对其他业务引用后归档|
|`scripts/install_weflow_patch.py`|5983|是|保留，当前启动、维护或回归工具|
|`scripts/learning_memory_audit.py`|3639|是|历史工具，核对其他业务引用后归档|
|`scripts/linked_identity_acceptance.py`|13622|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/llm_maibot_acceptance.py`|278|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_agent_tools_acceptance.py`|17943|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_api_pool_check.py`|9329|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_autonomous_life_acceptance.py`|20275|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_autonomous_live_probe.py`|2871|是|旧实战/桌面探针，归档候选，勿为验证清理而执行|
|`scripts/maibot_autonomy_acceptance.py`|7865|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_autonomy_config.py`|7297|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_bridge_acceptance.py`|134668|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_config_api_check.py`|11822|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_dual_adapter_acceptance.py`|21215|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_dual_plugin_acceptance.py`|27903|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_embedding_acceptance.py`|12153|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_embedding_probe.py`|4167|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_emoji_acceptance.py`|11163|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_emoji_migrate.py`|3449|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/maibot_free_api_probe.py`|5476|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_llm_context_probe.py`|3456|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_llm_format_acceptance.py`|11930|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_llm_latency_probe.py`|6840|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_management_acceptance.py`|10869|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_native_search_acceptance.py`|6640|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_native_smoke.py`|1014|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_ovh_native_probe.py`|3705|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_plugin_acceptance.py`|12088|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_project_acceptance.py`|20872|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_qq_acceptance.py`|18569|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_reminder_acceptance.py`|13061|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_repost_planner_acceptance.py`|9935|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_research_acceptance.py`|14516|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_runtime_repair_acceptance.py`|9987|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_shell_config_acceptance.py`|10488|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_style_acceptance.py`|9497|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_webui_acceptance.py`|8832|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/maibot_webui_only.py`|3983|是|历史工具，核对其他业务引用后归档|
|`scripts/maibot_weflow_contract_acceptance.mjs`|4124|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/model_rotation_acceptance.py`|5535|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/model_system_prompt_probe.py`|3864|是|历史工具，核对其他业务引用后归档|
|`scripts/napcat_guard_acceptance.py`|8466|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/napcat_health.py`|2195|是|保留，当前启动、维护或回归工具|
|`scripts/napcat_lan_acceptance.py`|4462|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/napcat_lan_webui.py`|6579|是|保留，当前启动、维护或回归工具|
|`scripts/napcat_login_acceptance.py`|6685|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/napcat_login_watch.py`|17906|是|保留，当前启动、维护或回归工具|
|`scripts/napcat_parent_watch.ps1`|1003|是|保留，当前启动、维护或回归工具|
|`scripts/open_napcat_webui.ps1`|505|是|保留，当前启动、维护或回归工具|
|`scripts/patpat_punishment_acceptance.py`|2736|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/planner_replyer_contract_acceptance.py`|17175|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/player_monitor_rewards_acceptance.py`|13392|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/plugin_cleanup_help_acceptance.py`|10808|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/plugin_execution_db_resilience_acceptance.py`|6290|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/qq_adapter_onebot11_compat_acceptance.py`|4347|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/qq_live_acceptance.py`|9558|是|旧实战/桌面探针，归档候选，勿为验证清理而执行|
|`scripts/qq_napuketto_compat_acceptance.py`|18434|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/qq_self_context_acceptance.py`|4519|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/repair_maibot_db.py`|16777|是|一次性配置或数据维护，归档候选，执行会有副作用|
|`scripts/repost_dual_delivery_acceptance.py`|19894|是|旧实战/桌面探针，归档候选，勿为验证清理而执行|
|`scripts/repost_manual_settings_acceptance.py`|8709|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/response_window_acceptance.py`|7601|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/show_qq_qr.ps1`|2350|是|保留，当前启动、维护或回归工具|
|`scripts/sleep_cross_platform_acceptance.py`|7807|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/start_napcat.ps1`|4855|是|保留，当前启动、维护或回归工具|
|`scripts/start_qq_napuketto_lab.bat`|380|是|历史工具，核对其他业务引用后归档|
|`scripts/story_fun_identity_acceptance.py`|30152|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/story_webui_acceptance.py`|5337|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/symmetry_animation_acceptance.py`|11310|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/symmetry_random_acceptance.py`|8262|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/symmetry_weflow_acceptance.cjs`|3224|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/test_business_prompt_contract.py`|8826|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/test_patpat_contract.py`|7424|否|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/wechat_background_acceptance.py`|2962|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/wechat_background_shortcut.py`|879|是|旧实战/桌面探针，归档候选，勿为验证清理而执行|
|`scripts/wechat_focus_probe.py`|8107|是|旧实战/桌面探针，归档候选，勿为验证清理而执行|
|`scripts/wechat_identity_acceptance.py`|6052|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/wechat_long_text_fixture.py`|480|是|历史工具，核对其他业务引用后归档|
|`scripts/fixtures/maibot_autonomous_fixture.py`|2784|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/fixtures/maibot_repost_fixture.py`|1262|是|旧验收或夹具，按功能归档，保留收发身份回归价值|
|`scripts/fixtures/maibot_research_fixture.py`|586|是|旧验收或夹具，按功能归档，保留收发身份回归价值|

## 完整 temp 子项清单

下表全部只读盘点。临时目录里的数据库、截图和诊断材料仍可能有取证价值，删除决定归用户。目录内包含脚本或依赖时，不能单凭扩展名判断风险。

|路径|MiB|文件数|
|---|---|---|
|`D:\Wechat Bot\temp\db-recovery-20261117`|299.90|7|
|`D:\Wechat Bot\temp\db-repair-20261118-013616`|148.82|1|
|`D:\Wechat Bot\temp\MaiBot-before-expression-time-repair-20261031.db`|49.07|1|
|`D:\Wechat Bot\temp\maibot-reference`|47.16|1942|
|`D:\Wechat Bot\temp\community-ro-audit-4z7d98lf`|44.80|8|
|`D:\Wechat Bot\temp\community-ro-audit-iy0idwfk`|44.80|8|
|`D:\Wechat Bot\temp\qq-adapter-research-20261029`|35.14|90|
|`D:\Wechat Bot\temp\dsh-our-free-model`|34.61|646|
|`D:\Wechat Bot\temp\plugins`|29.73|49|
|`D:\Wechat Bot\temp\bilibili`|28.08|2|
|`D:\Wechat Bot\temp\expression-source-repair-20261029-220814`|22.98|2|
|`D:\Wechat Bot\temp\appcontainer-probe`|22.82|47|
|`D:\Wechat Bot\temp\maibot-plugin-install-20261029`|16.44|1321|
|`D:\Wechat Bot\temp\maibot-dashboard-upstream`|15.51|858|
|`D:\Wechat Bot\temp\maibot-embedding-acceptance`|13.82|164|
|`D:\Wechat Bot\temp\anima-connection-fix`|13.78|1017|
|`D:\Wechat Bot\temp\reference-bewlycat`|7.84|602|
|`D:\Wechat Bot\temp\bewlycat-reference`|7.80|597|
|`D:\Wechat Bot\temp\maibot_diagnostics`|6.37|19|
|`D:\Wechat Bot\temp\config-api-check`|5.61|51|
|`D:\Wechat Bot\temp\maibot-live-acceptance-`|5.41|57|
|`D:\Wechat Bot\temp\fx`|4.03|12|
|`D:\Wechat Bot\temp\maibot-plugin-research-20261029`|2.99|136|
|`D:\Wechat Bot\temp\free-api-research-20261029-extra`|2.50|5|
|`D:\Wechat Bot\temp\llm-catalog-20261031`|2.47|7|
|`D:\Wechat Bot\temp\bind-entry-q4jsuvvl`|2.45|53|
|`D:\Wechat Bot\temp\plugin-compatibility`|2.34|18|
|`D:\Wechat Bot\temp\bind-entry-0zrix0nb`|2.33|52|
|`D:\Wechat Bot\temp\bind-entry-za5hzpb6`|2.33|52|
|`D:\Wechat Bot\temp\maibot-acceptance`|2.16|25|
|`D:\Wechat Bot\temp\linked-person-8pg_ps8_`|2.06|17|
|`D:\Wechat Bot\temp\linked-person-rxzwrocr`|2.06|17|
|`D:\Wechat Bot\temp\dual-plugin-ioezadat`|2.01|101|
|`D:\Wechat Bot\temp\free-api-dsh-research-20261029`|1.85|13|
|`D:\Wechat Bot\temp\linked-person-_ywa93qw`|1.71|14|
|`D:\Wechat Bot\temp\sleep-dual-x7t1lh6s`|1.64|53|
|`D:\Wechat Bot\temp\sleep-dual-moqry3he`|1.64|53|
|`D:\Wechat Bot\temp\sleep-dual-k07pm6p3`|1.63|53|
|`D:\Wechat Bot\temp\linked-person-3d_49c51`|1.59|13|
|`D:\Wechat Bot\temp\linked-person-na4pc8w0`|1.59|13|
|`D:\Wechat Bot\temp\qq-adapter-trhw1u12`|1.57|62|
|`D:\Wechat Bot\temp\gi2_probe.png`|1.52|1|
|`D:\Wechat Bot\temp\linked-person-_vdz55yy`|1.47|12|
|`D:\Wechat Bot\temp\dual-plugin-3l3gih9c`|1.45|40|
|`D:\Wechat Bot\temp\gi2_edit.png`|1.40|1|
|`D:\Wechat Bot\temp\linked-person-so92fvu3`|1.36|11|
|`D:\Wechat Bot\temp\sleep-dual-1hi_jyfc`|1.36|11|
|`D:\Wechat Bot\temp\free-api-research-20261029`|1.33|4|
|`D:\Wechat Bot\temp\ovh-native-8t6sgfpv`|1.26|6|
|`D:\Wechat Bot\temp\native-style-88jtfdb6`|1.24|7|
|`D:\Wechat Bot\temp\ovh-native-k7e24ztc`|1.22|9|
|`D:\Wechat Bot\temp\ovh-native-88f72z25`|1.19|6|
|`D:\Wechat Bot\temp\ovh-native-8q1_1an_`|1.19|6|
|`D:\Wechat Bot\temp\native-style-3rmmptde`|1.17|12|
|`D:\Wechat Bot\temp\native-style-jgand2jx`|1.17|7|
|`D:\Wechat Bot\temp\tmperphytwn`|1.16|6|
|`D:\Wechat Bot\temp\maibot-quote-unit`|1.15|12|
|`D:\Wechat Bot\temp\native-style-op7tv_ap`|1.13|7|
|`D:\Wechat Bot\temp\webui-acceptance-dyali5kw`|1.12|7|
|`D:\Wechat Bot\temp\webui-acceptance-4u7sahb0`|1.12|7|
|`D:\Wechat Bot\temp\webui-acceptance-j5z_wk_b`|1.12|7|
|`D:\Wechat Bot\temp\webui-acceptance-out9o2qv`|1.11|6|
|`D:\Wechat Bot\temp\runtime-repair-c5kufchk`|1.11|6|
|`D:\Wechat Bot\temp\runtime-repair-m1zu4q17`|1.11|6|
|`D:\Wechat Bot\temp\runtime-repair-cfp5sxqk`|1.11|6|
|`D:\Wechat Bot\temp\runtime-repair-s_ckha8m`|1.11|6|
|`D:\Wechat Bot\temp\runtime-repair-yucfnzn2`|1.11|6|
|`D:\Wechat Bot\temp\native-style-3s8ivlg3`|1.11|6|
|`D:\Wechat Bot\temp\native-style-hm1_8gb1`|1.10|6|
|`D:\Wechat Bot\temp\native-style-4c5vm7qu`|1.10|6|
|`D:\Wechat Bot\temp\native-style-kugy4sl6`|1.10|6|
|`D:\Wechat Bot\temp\native-style-x0tns7lb`|1.09|6|
|`D:\Wechat Bot\temp\story-fun-79765cnv`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-fv222rip`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-gi9note0`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-gkj22g8c`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-pyriun0x`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-_nzb44ct`|1.08|3|
|`D:\Wechat Bot\temp\planner-replyer-5va5j31d`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-7kqymsfi`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-x832qzbw`|1.08|5|
|`D:\Wechat Bot\temp\runtime-repair-o7936v12`|1.08|5|
|`D:\Wechat Bot\temp\cfgcheck-p2msg1kj`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-mwpdzyu6`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-v4l_6qme`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-64p84b3s`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-cbf0tgtn`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-rs_q42wc`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-zovpe5hy`|1.08|5|
|`D:\Wechat Bot\temp\planner-replyer-_x1td9_d`|1.08|5|
|`D:\Wechat Bot\temp\native-search-2a9r086a`|1.08|5|
|`D:\Wechat Bot\temp\native-search-2_6ypnd1`|1.08|5|
|`D:\Wechat Bot\temp\native-search-fvbwzb7o`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-n_nxq16q`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-kfb1azep`|1.08|5|
|`D:\Wechat Bot\temp\runtime-repair-75zwm__o`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-8gjkglhr`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-g2a9auwm`|1.08|5|
|`D:\Wechat Bot\temp\llm-format-mrsr6cmr`|1.08|5|
|`D:\Wechat Bot\temp\native-search-6i4ybzy9`|1.08|5|
|`D:\Wechat Bot\temp\native-search-p9xtk5_5`|1.08|5|
|`D:\Wechat Bot\temp\identity-relay-i5hbfiht`|1.08|5|
|`D:\Wechat Bot\temp\qq-live-send-0ltynyew`|1.08|5|
|`D:\Wechat Bot\temp\story-fun-wcwg7q6k`|1.08|3|
|`D:\Wechat Bot\temp\story-fun-mnukc1wp`|1.06|3|
|`D:\Wechat Bot\temp\story-fun-w7xm2tqk`|1.06|3|
|`D:\Wechat Bot\temp\agent-tools-all-candidate-plugins`|1.06|100|
|`D:\Wechat Bot\temp\story-fun-vfq6jcw0`|1.05|3|
|`D:\Wechat Bot\temp\peer-context-7wwji1pj`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-ccbujfhm`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-evjqupyx`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-gqpj8vh6`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-j7h68t1m`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-qof5q_a8`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-sib6kdvj`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-unn50efg`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-vbh9ur2l`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-yfukis39`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-yyeygge2`|1.03|3|
|`D:\Wechat Bot\temp\peer-context-zaz1c_dh`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-5jl6ce37`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-8chvylgq`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-pmhzqt2g`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-rs19gvqc`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-t6ik_0rh`|1.03|3|
|`D:\Wechat Bot\temp\quiet-hours-_l6c4o6i`|1.03|3|
|`D:\Wechat Bot\temp\repost-settings-7mbxzrhp`|1.03|3|
|`D:\Wechat Bot\temp\repost-settings-c8nmadyv`|1.03|3|
|`D:\Wechat Bot\temp\repost-settings-gc0fflmx`|1.03|3|
|`D:\Wechat Bot\temp\rotation-j67mwtu0`|1.03|3|
|`D:\Wechat Bot\temp\rotation-t0z0rhjv`|1.03|3|
|`D:\Wechat Bot\temp\airforce-models.json`|0.87|1|
|`D:\Wechat Bot\temp\gemini-zh.html`|0.85|1|
|`D:\Wechat Bot\temp\gemini-en.html`|0.85|1|
|`D:\Wechat Bot\temp\gemini-refactor-share.html`|0.85|1|
|`D:\Wechat Bot\temp\bind-prod-copy-odg58zzk`|0.85|1|
|`D:\Wechat Bot\temp\maibot-reminder-candidate-plugins`|0.83|75|
|`D:\Wechat Bot\temp\maibot-api-repair-models.json`|0.83|1|
|`D:\Wechat Bot\temp\openrouter-model-discovery.json`|0.83|1|
|`D:\Wechat Bot\temp\identity-relay-ey6ryhjf`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-hijk08tl`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-ycrsk6hz`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-27a6hynu`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-dt5q999w`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-l1n1sq80`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-9aa5y8yd`|0.77|7|
|`D:\Wechat Bot\temp\identity-relay-mztddv9w`|0.77|7|
|`D:\Wechat Bot\temp\maibot-catalog-20261029.json`|0.70|1|
|`D:\Wechat Bot\temp\maibot-deploy-backup`|0.67|7|
|`D:\Wechat Bot\temp\autonomy-config-backup-20261029`|0.64|36|
|`D:\Wechat Bot\temp\dual-plugin-j7tus9k0`|0.62|34|
|`D:\Wechat Bot\temp\embedding-catalog-kilo.json`|0.50|1|
|`D:\Wechat Bot\temp\help-preview-wallpaper.jpg`|0.49|1|
|`D:\Wechat Bot\temp\official-planner-audit`|0.49|9|
|`D:\Wechat Bot\temp\help-preview-light.jpg`|0.49|1|
|`D:\Wechat Bot\temp\help-preview-dark.jpg`|0.47|1|
|`D:\Wechat Bot\temp\emoji-acceptance-1m9iukdx`|0.45|13|
|`D:\Wechat Bot\temp\emoji-acceptance-_hbi2oe1`|0.45|13|
|`D:\Wechat Bot\temp\emoji-acceptance-k5s1a9yj`|0.45|12|
|`D:\Wechat Bot\temp\emoji-acceptance-99k1kfwj`|0.45|11|
|`D:\Wechat Bot\temp\account-identity-titnv8jl`|0.44|4|
|`D:\Wechat Bot\temp\forward_extract`|0.42|53|
|`D:\Wechat Bot\temp\tieba_extract`|0.41|15|
|`D:\Wechat Bot\temp\mai-repost-shit-upstream`|0.32|47|
|`D:\Wechat Bot\temp\autonomous-life-research-20261029`|0.28|26|
|`D:\Wechat Bot\temp\patpat-messages.json`|0.25|1|
|`D:\Wechat Bot\temp\embedding-free-routes-live-20261030.json`|0.22|1|
|`D:\Wechat Bot\temp\story-webui-light.png`|0.21|1|
|`D:\Wechat Bot\temp\story-webui-dark.png`|0.21|1|
|`D:\Wechat Bot\temp\tieba-share-review-20261029`|0.21|4|
|`D:\Wechat Bot\temp\screen.png`|0.20|1|
|`D:\Wechat Bot\temp\qq-mention-native-bridge.log`|0.19|1|
|`D:\Wechat Bot\temp\community-reaudit-bridge-final.log`|0.19|1|
|`D:\Wechat Bot\temp\community-reaudit-bridge.log`|0.19|1|
|`D:\Wechat Bot\temp\llm-full-bridge-20261031-final.log`|0.19|1|
|`D:\Wechat Bot\temp\llm-full-bridge-20261031.log`|0.19|1|
|`D:\Wechat Bot\temp\community-full-bridge.log`|0.19|1|
|`D:\Wechat Bot\temp\all-final-bridge.log`|0.18|1|
|`D:\Wechat Bot\temp\community-final-bridge.log`|0.18|1|
|`D:\Wechat Bot\temp\bridge-account-regression.log`|0.18|1|
|`D:\Wechat Bot\temp\tieba.zip`|0.18|1|
|`D:\Wechat Bot\temp\bridge-provenance-final.log`|0.18|1|
|`D:\Wechat Bot\temp\gemini-public-client.js`|0.17|1|
|`D:\Wechat Bot\temp\story-recommend-reference.md`|0.17|1|
|`D:\Wechat Bot\temp\bridge-provenance-first.log`|0.17|1|
|`D:\Wechat Bot\temp\combined-acceptance-current.log`|0.16|1|
|`D:\Wechat Bot\temp\app-core-CXC7Tmlm.js`|0.16|1|
|`D:\Wechat Bot\temp\pending-task-recheck-20261030`|0.16|15|
|`D:\Wechat Bot\temp\native-upstream-20261031`|0.15|6|
|`D:\Wechat Bot\temp\autonomous-life-bridge.log`|0.15|1|
|`D:\Wechat Bot\temp\SharedConversationSurface-hjtbyrbE.js`|0.15|1|
|`D:\Wechat Bot\temp\forward_auto.zip`|0.14|1|
|`D:\Wechat Bot\temp\repost-inline-page.png`|0.13|1|
|`D:\Wechat Bot\temp\repost-planner-bridge.log`|0.13|1|
|`D:\Wechat Bot\temp\anima-research`|0.13|6|
|`D:\Wechat Bot\temp\autonomy-bridge-acceptance.log`|0.13|1|
|`D:\Wechat Bot\temp\embedding-bridge-acceptance.log`|0.13|1|
|`D:\Wechat Bot\temp\agent-tools-installed-bridge.log`|0.13|1|
|`D:\Wechat Bot\temp\peer-context-r2kk3j0o`|0.13|2|
|`D:\Wechat Bot\temp\agent-tools-bridge.log`|0.12|1|
|`D:\Wechat Bot\temp\agent-tools-bridge-final.log`|0.12|1|
|`D:\Wechat Bot\temp\navy-model-discovery.json`|0.12|1|
|`D:\Wechat Bot\temp\cateye_extract`|0.11|6|
|`D:\Wechat Bot\temp\header-baseline.json`|0.11|1|
|`D:\Wechat Bot\temp\header-current.json`|0.11|1|
|`D:\Wechat Bot\temp\bridge-final-regression.log`|0.11|1|
|`D:\Wechat Bot\temp\dual-core-full-recheck.log`|0.11|1|
|`D:\Wechat Bot\temp\cleanup-bridge-test.log`|0.11|1|
|`D:\Wechat Bot\temp\story-bridge-test.log`|0.11|1|
|`D:\Wechat Bot\temp\planner-replyer-bridge-audit.log`|0.11|1|
|`D:\Wechat Bot\temp\reply-recovery-bridge.log`|0.11|1|
|`D:\Wechat Bot\temp\planner-replyer-bridge-audit-final.log`|0.11|1|
|`D:\Wechat Bot\temp\native-style-bridge-20261030.log`|0.10|1|
|`D:\Wechat Bot\temp\bridge-emoji-regression.log`|0.10|1|
|`D:\Wechat Bot\temp\maibot-reminder-bridge.log`|0.10|1|
|`D:\Wechat Bot\temp\free-api-life-bridge.log`|0.10|1|
|`D:\Wechat Bot\temp\management-bridge-acceptance.log`|0.10|1|
|`D:\Wechat Bot\temp\opencode-model-discovery.json`|0.10|1|
|`D:\Wechat Bot\temp\free-api-patpat-bridge.log`|0.10|1|
|`D:\Wechat Bot\temp\project-bridge-acceptance.log`|0.10|1|
|`D:\Wechat Bot\temp\free-api-life-bridge-final.log`|0.10|1|
|`D:\Wechat Bot\temp\_out.txt`|0.09|1|
|`D:\Wechat Bot\temp\maibot-bot-interaction-wire-acceptance.log`|0.09|1|
|`D:\Wechat Bot\temp\autonomous-life-backup-20261029`|0.08|7|
|`D:\Wechat Bot\temp\maibot-bot-interaction-acceptance.log`|0.08|1|
|`D:\Wechat Bot\temp\maibot-quote-drop-acceptance.log`|0.08|1|
|`D:\Wechat Bot\temp\maibot-plugin-installed-final-acceptance.log`|0.08|1|
|`D:\Wechat Bot\temp\maibot-plugin-bridge-final-acceptance.log`|0.08|1|
|`D:\Wechat Bot\temp\patpat-group-members.json`|0.08|1|
|`D:\Wechat Bot\temp\maibot-plugin-installed-acceptance.log`|0.08|1|
|`D:\Wechat Bot\temp\dual-adapter-native-final.log`|0.07|1|
|`D:\Wechat Bot\temp\dual-adapter-native-full.log`|0.07|1|
|`D:\Wechat Bot\temp\maibot-plugin-bridge-all-acceptance.log`|0.07|1|
|`D:\Wechat Bot\temp\web-research-bridge.log`|0.07|1|
|`D:\Wechat Bot\temp\maibot-plugin-bridge-acceptance.log`|0.07|1|
|`D:\Wechat Bot\temp\dual-adapter-bridge.log`|0.07|1|
|`D:\Wechat Bot\temp\api-pool-backup-20261029-232157`|0.07|3|
|`D:\Wechat Bot\temp\ovh-api-config-backup-20261029-225403`|0.07|3|
|`D:\Wechat Bot\temp\config-acceptance-final-console.log`|0.07|1|
|`D:\Wechat Bot\temp\config-acceptance-console.log`|0.07|1|
|`D:\Wechat Bot\temp\config-api-check-backup`|0.07|3|
|`D:\Wechat Bot\temp\free-api-life-backup-20261029-181340`|0.07|4|
|`D:\Wechat Bot\temp\ovh-api-config-backup-20261029-223632`|0.06|3|
|`D:\Wechat Bot\temp\preferred-free-api-backup-20261029-193115-985141`|0.06|3|
|`D:\Wechat Bot\temp\nvidia-deepseek-backup-20261029-185123-397195`|0.06|3|
|`D:\Wechat Bot\temp\bridge-post-cleanup-final.log`|0.06|1|
|`D:\Wechat Bot\temp\bridge-post-cleanup.log`|0.06|1|
|`D:\Wechat Bot\temp\bridge-quote-forward-accepted.log`|0.06|1|
|`D:\Wechat Bot\temp\bridge-quote-forward-complete.log`|0.05|1|
|`D:\Wechat Bot\temp\parallel-web_search.json`|0.05|1|
|`D:\Wechat Bot\temp\napuketto-w5jqbmqs`|0.05|2|
|`D:\Wechat Bot\temp\self_avatar.jpg`|0.05|1|
|`D:\Wechat Bot\temp\embedding-image-routes-live-20261030.json`|0.05|1|
|`D:\Wechat Bot\temp\runtime-repair-nd0zmu39`|0.05|2|
|`D:\Wechat Bot\temp\bridge-quote-forward-check.log`|0.05|1|
|`D:\Wechat Bot\temp\bridge-final-repair.log`|0.05|1|
|`D:\Wechat Bot\temp\runtime-repair-bridge-test.log`|0.05|1|
|`D:\Wechat Bot\temp\native-plugin-index.json`|0.05|1|
|`D:\Wechat Bot\temp\embedding-config-backup-20261029`|0.05|2|
|`D:\Wechat Bot\temp\player-monitor-rewards-test.log`|0.04|1|
|`D:\Wechat Bot\temp\staged-whitespace-check.log`|0.04|1|
|`D:\Wechat Bot\temp\napcat-config-backup-20261030-002405-485542`|0.04|5|
|`D:\Wechat Bot\temp\plugin-research`|0.04|6|
|`D:\Wechat Bot\temp\napcat-config-backup-20261029-233338-845554`|0.04|1|
|`D:\Wechat Bot\temp\business_prompt_simulation_report.json`|0.04|1|
|`D:\Wechat Bot\temp\peer-context-tpqlotqg`|0.04|3|
|`D:\Wechat Bot\temp\embedding-catalog-openrouter.json`|0.04|1|
|`D:\Wechat Bot\temp\bridge-quote-forward-final.log`|0.04|1|
|`D:\Wechat Bot\temp\parallel-web_fetch.json`|0.04|1|
|`D:\Wechat Bot\temp\agent-tools-running.json`|0.03|1|
|`D:\Wechat Bot\temp\at-only-build.log`|0.03|1|
|`D:\Wechat Bot\temp\repost-inline-build.log`|0.03|1|
|`D:\Wechat Bot\temp\maibot-dashboard-build-audit.log`|0.03|1|
|`D:\Wechat Bot\temp\dashboard-management-build.log`|0.03|1|
|`D:\Wechat Bot\temp\dashboard-native-search-build.log`|0.03|1|
|`D:\Wechat Bot\temp\group-features-ui-build.log`|0.03|1|
|`D:\Wechat Bot\temp\embedding-native-acceptance.log`|0.03|1|
|`D:\Wechat Bot\temp\agent-tools-installed.json`|0.03|1|
|`D:\Wechat Bot\temp\cateye.zip`|0.03|1|
|`D:\Wechat Bot\temp\_pyspy_dump.txt`|0.03|1|
|`D:\Wechat Bot\temp\patpat-db-audit.txt`|0.03|1|
|`D:\Wechat Bot\temp\_boot_head.py`|0.03|1|
|`D:\Wechat Bot\temp\wechat-outbound`|0.02|1|
|`D:\Wechat Bot\temp\gemini-shared-conversation.json`|0.02|1|
|`D:\Wechat Bot\temp\reminder-agent-tool-regression.log`|0.02|1|
|`D:\Wechat Bot\temp\maibot-reminder-installed-unit.log`|0.02|1|
|`D:\Wechat Bot\temp\maibot-reminder-unit.log`|0.02|1|
|`D:\Wechat Bot\temp\story-dual-plugin-test.log`|0.02|1|
|`D:\Wechat Bot\temp\symmetry-dual-plugin-test.log`|0.02|1|
|`D:\Wechat Bot\temp\repost-dual-plugin-test.log`|0.02|1|
|`D:\Wechat Bot\temp\group-features-dual-plugin.log`|0.02|1|
|`D:\Wechat Bot\temp\qq-identity-dual-acceptance.log`|0.02|1|
|`D:\Wechat Bot\temp\qq-mention-dual-plugin.log`|0.02|1|
|`D:\Wechat Bot\temp\config-api-probe-console.log`|0.02|1|
|`D:\Wechat Bot\temp\plugin-cleanup-test.log`|0.02|1|
|`D:\Wechat Bot\temp\cleanup-dual-plugin-test.log`|0.02|1|
|`D:\Wechat Bot\temp\all-final-dual-plugins.log`|0.02|1|
|`D:\Wechat Bot\temp\community-reaudit-dual.log`|0.02|1|
|`D:\Wechat Bot\temp\dual-plugin-test.log`|0.02|1|
|`D:\Wechat Bot\temp\dashboard-management-final-build.log`|0.02|1|
|`D:\Wechat Bot\temp\qq_login_window.png`|0.02|1|
|`D:\Wechat Bot\temp\claw_architecture_spec.md`|0.02|1|
|`D:\Wechat Bot\temp\maibot-quote-unit.log`|0.02|1|
|`D:\Wechat Bot\temp\_e2.txt`|0.02|1|
|`D:\Wechat Bot\temp\header-baseline-plugin-webui.ts`|0.01|1|
|`D:\Wechat Bot\temp\config-api-probe-final-console.log`|0.01|1|
|`D:\Wechat Bot\temp\story-fun-test.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-peer-final.log`|0.01|1|
|`D:\Wechat Bot\temp\patpat-real-events.json`|0.01|1|
|`D:\Wechat Bot\temp\repost-community-test.log`|0.01|1|
|`D:\Wechat Bot\temp\model_config-before-system-prompt-20261031.toml`|0.01|1|
|`D:\Wechat Bot\temp\freeseek-internal_deepseek_free.go`|0.01|1|
|`D:\Wechat Bot\temp\reply-recovery-test.log`|0.01|1|
|`D:\Wechat Bot\temp\story-planner-test.log`|0.01|1|
|`D:\Wechat Bot\temp\community-context-test.log`|0.01|1|
|`D:\Wechat Bot\temp\maibot-shell-config-acceptance.json`|0.01|1|
|`D:\Wechat Bot\temp\qq-self-identity-live.log`|0.01|1|
|`D:\Wechat Bot\temp\autonomy-tools-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\agent-tools-installed-unit.log`|0.01|1|
|`D:\Wechat Bot\temp\shared-2a735820-CvuL8ADM.js`|0.01|1|
|`D:\Wechat Bot\temp\patpat-audit.txt`|0.01|1|
|`D:\Wechat Bot\temp\db-repair-report.json`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-peer.log`|0.01|1|
|`D:\Wechat Bot\temp\repost-planner-tools.log`|0.01|1|
|`D:\Wechat Bot\temp\agent-tools-unit.log`|0.01|1|
|`D:\Wechat Bot\temp\_patch_boot4.py`|0.01|1|
|`D:\Wechat Bot\temp\all-final-autonomous-life.log`|0.01|1|
|`D:\Wechat Bot\temp\repost-life-test.log`|0.01|1|
|`D:\Wechat Bot\temp\story-life-test.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-life.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-live-components.json`|0.01|1|
|`D:\Wechat Bot\temp\header-baseline-plugin-pages-settings.tsx`|0.01|1|
|`D:\Wechat Bot\temp\life-acceptance-current.log`|0.01|1|
|`D:\Wechat Bot\temp\community-life-regression.log`|0.01|1|
|`D:\Wechat Bot\temp\current-life-check.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-bind.log`|0.01|1|
|`D:\Wechat Bot\temp\symmetry-animation-test.log`|0.01|1|
|`D:\Wechat Bot\temp\freeseek-internal_cli_free.go`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-bind-final.log`|0.01|1|
|`D:\Wechat Bot\temp\_dump2.txt`|0.01|1|
|`D:\Wechat Bot\temp\_pyspy_dump2.txt`|0.01|1|
|`D:\Wechat Bot\temp\_dump_final.txt`|0.01|1|
|`D:\Wechat Bot\temp\_dump_mc.txt`|0.01|1|
|`D:\Wechat Bot\temp\bind-entry-tests.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-identity-relay.log`|0.01|1|
|`D:\Wechat Bot\temp\maibot-plugin-installed-compatibility.log`|0.01|1|
|`D:\Wechat Bot\temp\native-style-live-20261030.log`|0.01|1|
|`D:\Wechat Bot\temp\repost-monitor-test.log`|0.01|1|
|`D:\Wechat Bot\temp\group-features-backend.log`|0.01|1|
|`D:\Wechat Bot\temp\at-only-window-regression.log`|0.01|1|
|`D:\Wechat Bot\temp\_rw.txt`|0.01|1|
|`D:\Wechat Bot\temp\response-window-test.log`|0.01|1|
|`D:\Wechat Bot\temp\maibot-plugin-compatibility.log`|0.01|1|
|`D:\Wechat Bot\temp\napcat_guard_tail.txt`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-linked-final.log`|0.01|1|
|`D:\Wechat Bot\temp\story-bv-test.log`|0.01|1|
|`D:\Wechat Bot\temp\dual-delivery-final.log`|0.01|1|
|`D:\Wechat Bot\temp\adopted-config-cleanup.log`|0.01|1|
|`D:\Wechat Bot\temp\dual_out.txt`|0.01|1|
|`D:\Wechat Bot\temp\repost-dual-adapter-test.log`|0.01|1|
|`D:\Wechat Bot\temp\all-final-identity-relay.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-adapters.log`|0.01|1|
|`D:\Wechat Bot\temp\dual-adapter-current.log`|0.01|1|
|`D:\Wechat Bot\temp\community-identity-regression.log`|0.01|1|
|`D:\Wechat Bot\temp\identity-relay-test.log`|0.01|1|
|`D:\Wechat Bot\temp\_patch_boot3.py`|0.01|1|
|`D:\Wechat Bot\temp\project-acceptance-current.log`|0.01|1|
|`D:\Wechat Bot\temp\all-final-project.log`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-project.log`|0.01|1|
|`D:\Wechat Bot\temp\_w_gi2.py`|0.01|1|
|`D:\Wechat Bot\temp\shell-config-http-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\retired-plugin-config-backup-20261108-213811`|0.01|2|
|`D:\Wechat Bot\temp\cleanup-shell-config-test.log`|0.01|1|
|`D:\Wechat Bot\temp\shell-config-current.log`|0.01|1|
|`D:\Wechat Bot\temp\manual-settings-final.log`|0.01|1|
|`D:\Wechat Bot\temp\model-system-prompt-probe-all.log`|0.01|1|
|`D:\Wechat Bot\temp\symmetry-random-test.log`|0.01|1|
|`D:\Wechat Bot\temp\free-api-contract.log`|0.01|1|
|`D:\Wechat Bot\temp\repost-inline-dual-test.log`|0.01|1|
|`D:\Wechat Bot\temp\repost-random-test.log`|0.01|1|
|`D:\Wechat Bot\temp\story-repost-dual-test.log`|0.01|1|
|`D:\Wechat Bot\temp\llm-research-regression.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-provenance-check.log`|0.01|1|
|`D:\Wechat Bot\temp\webui-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\search-bing.txt`|0.01|1|
|`D:\Wechat Bot\temp\search-cn.txt`|0.01|1|
|`D:\Wechat Bot\temp\community-reaudit-linked.log`|0.01|1|
|`D:\Wechat Bot\temp\linked-identity-tests.log`|0.01|1|
|`D:\Wechat Bot\temp\_a1.txt`|0.01|1|
|`D:\Wechat Bot\temp\_at.txt`|0.01|1|
|`D:\Wechat Bot\temp\_p3.py`|0.01|1|
|`D:\Wechat Bot\temp\model-system-prompt-probe-final.log`|0.01|1|
|`D:\Wechat Bot\temp\model-system-prompt-probe.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-live-final-send.log`|0.01|1|
|`D:\Wechat Bot\temp\_qq.log`|0.01|1|
|`D:\Wechat Bot\temp\_a4.txt`|0.01|1|
|`D:\Wechat Bot\temp\_qqacc.txt`|0.01|1|
|`D:\Wechat Bot\temp\_qqacc2.txt`|0.01|1|
|`D:\Wechat Bot\temp\_qq_acc.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-after-mute-tool-change.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-final-context-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-identity-fix-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\qq-mention-codec.log`|0.01|1|
|`D:\Wechat Bot\temp\simulate_business_prompt.py`|0.01|1|
|`D:\Wechat Bot\temp\repost-manual-settings-test.log`|0.01|1|
|`D:\Wechat Bot\temp\_add_test.py`|0.01|1|
|`D:\Wechat Bot\temp\emoji-native-acceptance.log`|0.01|1|
|`D:\Wechat Bot\temp\_patch_doc2.py`|0.01|1|
|`D:\Wechat Bot\temp\maibot-api-repair-native.log`|0.01|1|
|`D:\Wechat Bot\temp\_patch_docs4.py`|0.01|1|
|`D:\Wechat Bot\temp\embedding-live-probe.log`|0.01|1|
|`D:\Wechat Bot\temp\agent-tools-runtime-final.json`|0.01|1|
|`D:\Wechat Bot\temp\_patch_mc.py`|0.01|1|
|`D:\Wechat Bot\temp\islands-A2sCsDEY.js`|0.01|1|
|`D:\Wechat Bot\temp\repost-dual-test.log`|0.01|1|
|`D:\Wechat Bot\temp\_patch_test4.py`|0.00|1|
|`D:\Wechat Bot\temp\style-learning-final.log`|0.00|1|
|`D:\Wechat Bot\temp\native-persona-test.log`|0.00|1|
|`D:\Wechat Bot\temp\at-only-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\cleanup-at-only-test.log`|0.00|1|
|`D:\Wechat Bot\temp\community-reaudit-qq-controls.log`|0.00|1|
|`D:\Wechat Bot\temp\native-qq-current.log`|0.00|1|
|`D:\Wechat Bot\temp\account-identity-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\all-final-accounts.log`|0.00|1|
|`D:\Wechat Bot\temp\community-account-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\_p5.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_stdio.py`|0.00|1|
|`D:\Wechat Bot\temp\story-runtime-test.log`|0.00|1|
|`D:\Wechat Bot\temp\llm-runtime-repair-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\installed-repost-plugin-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\web-research-life-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\llm-new-models.log`|0.00|1|
|`D:\Wechat Bot\temp\napcat-login-current.log`|0.00|1|
|`D:\Wechat Bot\temp\autonomous-life-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\autonomous-life-after-project.log`|0.00|1|
|`D:\Wechat Bot\temp\autonomous-life-merge-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_test.py`|0.00|1|
|`D:\Wechat Bot\temp\llm-latency-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_adapter.py`|0.00|1|
|`D:\Wechat Bot\temp\sleep-cross-tests.log`|0.00|1|
|`D:\Wechat Bot\temp\planner-replyer-format-audit.log`|0.00|1|
|`D:\Wechat Bot\temp\patch_qrwatch.py`|0.00|1|
|`D:\Wechat Bot\temp\llm-format-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\community-reaudit-sleep.log`|0.00|1|
|`D:\Wechat Bot\temp\adopted-config-current.log`|0.00|1|
|`D:\Wechat Bot\temp\story-ui-check.js`|0.00|1|
|`D:\Wechat Bot\temp\learning-memory-audit-final.log`|0.00|1|
|`D:\Wechat Bot\temp\learning-memory-audit.log`|0.00|1|
|`D:\Wechat Bot\temp\shell-config-b23-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\shell-config-final-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_deaf.py`|0.00|1|
|`D:\Wechat Bot\temp\maibot-test-deps.log`|0.00|1|
|`D:\Wechat Bot\temp\ovh-native-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\maibot-plugin-idle-tests.log`|0.00|1|
|`D:\Wechat Bot\temp\runtime-repair-unit-test.log`|0.00|1|
|`D:\Wechat Bot\temp\dual-adapter-contract.log`|0.00|1|
|`D:\Wechat Bot\temp\dual-adapter-recheck.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_acc.py`|0.00|1|
|`D:\Wechat Bot\temp\_o2.txt`|0.00|1|
|`D:\Wechat Bot\temp\_patch_cmd.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_tests2.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_qr.py`|0.00|1|
|`D:\Wechat Bot\temp\_qq1.txt`|0.00|1|
|`D:\Wechat Bot\temp\_qq2.txt`|0.00|1|
|`D:\Wechat Bot\temp\bv-short-link-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\project-life-merge-final.log`|0.00|1|
|`D:\Wechat Bot\temp\model-rotation-test.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_test3.py`|0.00|1|
|`D:\Wechat Bot\temp\bv-dual-recheck.log`|0.00|1|
|`D:\Wechat Bot\temp\patch_restart_for_qr.py`|0.00|1|
|`D:\Wechat Bot\temp\minekuai-llm.html`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard.py`|0.00|1|
|`D:\Wechat Bot\temp\project-life-merge.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_logger.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_qr2.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_live_qr.py`|0.00|1|
|`D:\Wechat Bot\temp\native-search-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\napcat-lan-test.log`|0.00|1|
|`D:\Wechat Bot\temp\_mk_test.py`|0.00|1|
|`D:\Wechat Bot\temp\_p1.py`|0.00|1|
|`D:\Wechat Bot\temp\_a3.txt`|0.00|1|
|`D:\Wechat Bot\temp\_ob.log`|0.00|1|
|`D:\Wechat Bot\temp\llm-context-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\llm-config-repair.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_boot2.py`|0.00|1|
|`D:\Wechat Bot\temp\web-research-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\maibot-management-acceptance.json`|0.00|1|
|`D:\Wechat Bot\temp\free-api-native.log`|0.00|1|
|`D:\Wechat Bot\temp\community-reaudit-qq.log`|0.00|1|
|`D:\Wechat Bot\temp\persona-shell-cleanup.log`|0.00|1|
|`D:\Wechat Bot\temp\qq-live-current.log`|0.00|1|
|`D:\Wechat Bot\temp\_e3.txt`|0.00|1|
|`D:\Wechat Bot\temp\verify_repost_inline.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_supervisor.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_main_lifecycle.py`|0.00|1|
|`D:\Wechat Bot\temp\_qq1e.txt`|0.00|1|
|`D:\Wechat Bot\temp\_qq2e.txt`|0.00|1|
|`D:\Wechat Bot\temp\community-runtime-reaudit.log`|0.00|1|
|`D:\Wechat Bot\temp\community-reaudit-repost.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-low-activity-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-planner-test.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-random-planner-test.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-unified-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\story-repost-planner-test.log`|0.00|1|
|`D:\Wechat Bot\temp\dual-adapter-baseline.log`|0.00|1|
|`D:\Wechat Bot\temp\dual-adapter-qq-final.log`|0.00|1|
|`D:\Wechat Bot\temp\dual-adapter-qq-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\qq-final-recheck.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-live-render-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\autonomy-routing-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\agent-tools-declarations.json`|0.00|1|
|`D:\Wechat Bot\temp\shareViewer-yhJin-kP.js`|0.00|1|
|`D:\Wechat Bot\temp\native-style-post-cleanup.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_wf.py`|0.00|1|
|`D:\Wechat Bot\temp\business-learning-final.log`|0.00|1|
|`D:\Wechat Bot\temp\patpat-original.json`|0.00|1|
|`D:\Wechat Bot\temp\ovh-native-image-cap.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_qr3.py`|0.00|1|
|`D:\Wechat Bot\temp\community-repost-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\repost-planner-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\community-wxid-regression.log`|0.00|1|
|`D:\Wechat Bot\temp\free-api-patpat-business.log`|0.00|1|
|`D:\Wechat Bot\temp\story-wx-identity-test.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_anima_pts.py`|0.00|1|
|`D:\Wechat Bot\temp\maibot-plugin-life-tests.log`|0.00|1|
|`D:\Wechat Bot\temp\project-kickoff-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_w_ps1.py`|0.00|1|
|`D:\Wechat Bot\temp\ovh-native-27b-recheck.log`|0.00|1|
|`D:\Wechat Bot\temp\add_tests.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_policy.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_start_napcat_parent.py`|0.00|1|
|`D:\Wechat Bot\temp\repair-when-stopped.ps1`|0.00|1|
|`D:\Wechat Bot\temp\story-qq-identity-test.log`|0.00|1|
|`D:\Wechat Bot\temp\add_restart_test.py`|0.00|1|
|`D:\Wechat Bot\temp\patpat-final.log`|0.00|1|
|`D:\Wechat Bot\temp\patpat-punishment-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\patpat-mute-fix-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_qr_e2e.py`|0.00|1|
|`D:\Wechat Bot\temp\_a2.txt`|0.00|1|
|`D:\Wechat Bot\temp\add_guard_tests.py`|0.00|1|
|`D:\Wechat Bot\temp\napcat-login-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_unique.py`|0.00|1|
|`D:\Wechat Bot\temp\boot-shared-Dn2YaDx3.js`|0.00|1|
|`D:\Wechat Bot\temp\native-search-config.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_meta2.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_qr_refresh_on_open.py`|0.00|1|
|`D:\Wechat Bot\temp\adopted-config-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_pt.log`|0.00|1|
|`D:\Wechat Bot\temp\qq-self-context-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\embedding-failover-acceptance.json`|0.00|1|
|`D:\Wechat Bot\temp\wechat-identity-acceptance.json`|0.00|1|
|`D:\Wechat Bot\temp\_patch_doc3.py`|0.00|1|
|`D:\Wechat Bot\temp\anima_research.py`|0.00|1|
|`D:\Wechat Bot\temp\_main.py`|0.00|1|
|`D:\Wechat Bot\temp\qq-napcat-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_cfgcheck.py`|0.00|1|
|`D:\Wechat Bot\temp\sharing-DgDKnLiT.js`|0.00|1|
|`D:\Wechat Bot\temp\_add_login_tests.py`|0.00|1|
|`D:\Wechat Bot\temp\anima_research_more.py`|0.00|1|
|`D:\Wechat Bot\temp\_p6.py`|0.00|1|
|`D:\Wechat Bot\temp\webui-live.err.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_meta.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_launcher.py`|0.00|1|
|`D:\Wechat Bot\temp\_p4.py`|0.00|1|
|`D:\Wechat Bot\temp\patpat_readonly_qq.py`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test.py`|0.00|1|
|`D:\Wechat Bot\temp\db-repair-watch.log`|0.00|1|
|`D:\Wechat Bot\temp\_patch_doc.py`|0.00|1|
|`D:\Wechat Bot\temp\_mkmsg4.py`|0.00|1|
|`D:\Wechat Bot\temp\_mkmsg.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_main.py`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test3.py`|0.00|1|
|`D:\Wechat Bot\temp\api-pool-live-check.log`|0.00|1|
|`D:\Wechat Bot\temp\patpat_db_audit.py`|0.00|1|
|`D:\Wechat Bot\temp\_qr_watch_once.py`|0.00|1|
|`D:\Wechat Bot\temp\autonomous-life-live-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg4.txt`|0.00|1|
|`D:\Wechat Bot\temp\_e.txt`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg.txt`|0.00|1|
|`D:\Wechat Bot\temp\qq-abilities-20261030-204122.toml`|0.00|1|
|`D:\Wechat Bot\temp\_allhist.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_restart_retry.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq18.py`|0.00|1|
|`D:\Wechat Bot\temp\extra-free-gemini-deepseek-20261102.json`|0.00|1|
|`D:\Wechat Bot\temp\_mkmsg2.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_cfg.py`|0.00|1|
|`D:\Wechat Bot\temp\_test_stdio.py`|0.00|1|
|`D:\Wechat Bot\temp\_recent.py`|0.00|1|
|`D:\Wechat Bot\temp\_api_edit.py`|0.00|1|
|`D:\Wechat Bot\temp\_api_gen.py`|0.00|1|
|`D:\Wechat Bot\temp\_hist.py`|0.00|1|
|`D:\Wechat Bot\temp\_mkmsg5.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_repair.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_test2.py`|0.00|1|
|`D:\Wechat Bot\temp\napcat_net.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_terminate_launcher.py`|0.00|1|
|`D:\Wechat Bot\temp\db-repair-dryrun.json`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg2.txt`|0.00|1|
|`D:\Wechat Bot\temp\capture_window.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_patch_gi2_test.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_readme.py`|0.00|1|
|`D:\Wechat Bot\temp\_addtest2.py`|0.00|1|
|`D:\Wechat Bot\temp\_anima_pre2.py`|0.00|1|
|`D:\Wechat Bot\temp\_qq_send2.py`|0.00|1|
|`D:\Wechat Bot\temp\verify_close_refresh3.py`|0.00|1|
|`D:\Wechat Bot\temp\write_msg2.py`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg5.txt`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_debug.py`|0.00|1|
|`D:\Wechat Bot\temp\expression-ui-tests-final.log`|0.00|1|
|`D:\Wechat Bot\temp\gemini-deepseek-reprobe-20261102.json`|0.00|1|
|`D:\Wechat Bot\temp\_qq_send_test.py`|0.00|1|
|`D:\Wechat Bot\temp\adopted-config-cleanup-final.log`|0.00|1|
|`D:\Wechat Bot\temp\_boot_live.py`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test2.py`|0.00|1|
|`D:\Wechat Bot\temp\write_msg.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_qr_window.py`|0.00|1|
|`D:\Wechat Bot\temp\_db_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\qq_hist.py`|0.00|1|
|`D:\Wechat Bot\temp\_anima_probe2.py`|0.00|1|
|`D:\Wechat Bot\temp\_mc_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\_qq_probe2.py`|0.00|1|
|`D:\Wechat Bot\temp\fix_proxy_bypass.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq12.py`|0.00|1|
|`D:\Wechat Bot\temp\_p2.py`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg_qq_guard.txt`|0.00|1|
|`D:\Wechat Bot\temp\_patch_acc5.py`|0.00|1|
|`D:\Wechat Bot\temp\capture_window2.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_patch_atexit.py`|0.00|1|
|`D:\Wechat Bot\temp\_p7.py`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test4.py`|0.00|1|
|`D:\Wechat Bot\temp\_anima_pre.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob_probe5.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_plugins.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_remove_mutex.py`|0.00|1|
|`D:\Wechat Bot\temp\fix_comment.py`|0.00|1|
|`D:\Wechat Bot\temp\maibot-api-repair-vision-probe.json`|0.00|1|
|`D:\Wechat Bot\temp\_mc_tcp.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq8.py`|0.00|1|
|`D:\Wechat Bot\temp\_mkmgs.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq.py`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg_wechat_sender.txt`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq7.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob11_check.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob_probe4.py`|0.00|1|
|`D:\Wechat Bot\temp\_respawn_adapter.py`|0.00|1|
|`D:\Wechat Bot\temp\_mk2.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq2.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_boot.py`|0.00|1|
|`D:\Wechat Bot\temp\embedding-live-probe-initial.json`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test6.py`|0.00|1|
|`D:\Wechat Bot\temp\_wx_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\_api_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\maibot-api-repair-fallback-probes.json`|0.00|1|
|`D:\Wechat Bot\temp\_scan_logs.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq6.py`|0.00|1|
|`D:\Wechat Bot\temp\_check_ob2.py`|0.00|1|
|`D:\Wechat Bot\temp\_embed_test5.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq14.py`|0.00|1|
|`D:\Wechat Bot\temp\_kilo_check.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq24.py`|0.00|1|
|`D:\Wechat Bot\temp\_ps1_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\restore_napk.py`|0.00|1|
|`D:\Wechat Bot\temp\live-qq-policy.json`|0.00|1|
|`D:\Wechat Bot\temp\anima-research-status.log`|0.00|1|
|`D:\Wechat Bot\temp\_scan2.py`|0.00|1|
|`D:\Wechat Bot\temp\_anima_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\verify_restart_qr.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq19.py`|0.00|1|
|`D:\Wechat Bot\temp\_check_ob.py`|0.00|1|
|`D:\Wechat Bot\temp\group-features-ui-tests.log`|0.00|1|
|`D:\Wechat Bot\temp\find_qqplat.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_debug2.py`|0.00|1|
|`D:\Wechat Bot\temp\_scan3.py`|0.00|1|
|`D:\Wechat Bot\temp\agent-tools-config-hashes.json`|0.00|1|
|`D:\Wechat Bot\temp\reorder_guard.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq27.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq11.py`|0.00|1|
|`D:\Wechat Bot\temp\_scan_drop.py`|0.00|1|
|`D:\Wechat Bot\temp\_prompt_qq2.py`|0.00|1|
|`D:\Wechat Bot\temp\fix_restart_test.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_acc2.py`|0.00|1|
|`D:\Wechat Bot\temp\_fix_gi2.py`|0.00|1|
|`D:\Wechat Bot\temp\patpat_audit.py`|0.00|1|
|`D:\Wechat Bot\temp\_list_plugins.py`|0.00|1|
|`D:\Wechat Bot\temp\dashboard-provider-tests.log`|0.00|1|
|`D:\Wechat Bot\temp\test_wx_sender.py`|0.00|1|
|`D:\Wechat Bot\temp\find_ping.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq25.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob_probe2.py`|0.00|1|
|`D:\Wechat Bot\temp\_verify_login.py`|0.00|1|
|`D:\Wechat Bot\temp\test_restart_napcat.py`|0.00|1|
|`D:\Wechat Bot\temp\_ps1_probe2.py`|0.00|1|
|`D:\Wechat Bot\temp\_mc_dns.py`|0.00|1|
|`D:\Wechat Bot\temp\project-live-probe.log`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq4.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq28.py`|0.00|1|
|`D:\Wechat Bot\temp\fix_guard_test.py`|0.00|1|
|`D:\Wechat Bot\temp\_bootstat.py`|0.00|1|
|`D:\Wechat Bot\temp\_verify_hint.py`|0.00|1|
|`D:\Wechat Bot\temp\live-sessions.json`|0.00|1|
|`D:\Wechat Bot\temp\_o.txt`|0.00|1|
|`D:\Wechat Bot\temp\_recvstat.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq13.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_debug3.py`|0.00|1|
|`D:\Wechat Bot\temp\_prompt_qq.py`|0.00|1|
|`D:\Wechat Bot\temp\qr_view.png`|0.00|1|
|`D:\Wechat Bot\temp\_addconst.py`|0.00|1|
|`D:\Wechat Bot\temp\watch_qr_change.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob_probe3.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_cfg4.py`|0.00|1|
|`D:\Wechat Bot\temp\_shutdown_cleanup.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_patch_qr4.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_qr_hash.py`|0.00|1|
|`D:\Wechat Bot\temp\switch_backend.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq16.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq5.py`|0.00|1|
|`D:\Wechat Bot\temp\_reconnect.py`|0.00|1|
|`D:\Wechat Bot\temp\_cfg_tok.py`|0.00|1|
|`D:\Wechat Bot\temp\_runnerlines.py`|0.00|1|
|`D:\Wechat Bot\temp\wait_login.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_relaunch_cmd.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_acc3.py`|0.00|1|
|`D:\Wechat Bot\temp\_add_pid_test.py`|0.00|1|
|`D:\Wechat Bot\temp\_lognd.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq26.py`|0.00|1|
|`D:\Wechat Bot\temp\at-only-typecheck.log`|0.00|1|
|`D:\Wechat Bot\temp\patch_guard_reuse.py`|0.00|1|
|`D:\Wechat Bot\temp\_lastline.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qfiles.py`|0.00|1|
|`D:\Wechat Bot\temp\stub_pkg2.py`|0.00|1|
|`D:\Wechat Bot\temp\_evt.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_log_qq.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_accept_parent.py`|0.00|1|
|`D:\Wechat Bot\temp\qr_fetch.py`|0.00|1|
|`D:\Wechat Bot\temp\_loggers.py`|0.00|1|
|`D:\Wechat Bot\temp\_bootlog.py`|0.00|1|
|`D:\Wechat Bot\temp\_bootlog2.py`|0.00|1|
|`D:\Wechat Bot\temp\_probe_ports.py`|0.00|1|
|`D:\Wechat Bot\temp\capture.ps1`|0.00|1|
|`D:\Wechat Bot\temp\_dump3.txt`|0.00|1|
|`D:\Wechat Bot\temp\_patch_cfg3.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_clear_error.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq20.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_launch.py`|0.00|1|
|`D:\Wechat Bot\temp\find_disp.py`|0.00|1|
|`D:\Wechat Bot\temp\debug_guard.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_opened_once.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq3.py`|0.00|1|
|`D:\Wechat Bot\temp\poll_login.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_acc4.py`|0.00|1|
|`D:\Wechat Bot\temp\napcat_status.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qf3.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq22.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq15.py`|0.00|1|
|`D:\Wechat Bot\temp\inline-vitest-final.log`|0.00|1|
|`D:\Wechat Bot\temp\test_refresh_qr.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qroot.py`|0.00|1|
|`D:\Wechat Bot\temp\_msglogcall.py`|0.00|1|
|`D:\Wechat Bot\temp\_webui.py`|0.00|1|
|`D:\Wechat Bot\temp\find_qpath.py`|0.00|1|
|`D:\Wechat Bot\temp\_fix_indent.py`|0.00|1|
|`D:\Wechat Bot\temp\_window.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qf2.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qqver2.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qqver3.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq21.py`|0.00|1|
|`D:\Wechat Bot\temp\debug_poll.py`|0.00|1|
|`D:\Wechat Bot\temp\_mediapatch.py`|0.00|1|
|`D:\Wechat Bot\temp\_mkmsg3.py`|0.00|1|
|`D:\Wechat Bot\temp\verify_close_refresh2.py`|0.00|1|
|`D:\Wechat Bot\temp\_disc.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_avatar.py`|0.00|1|
|`D:\Wechat Bot\temp\_bootlogcode.py`|0.00|1|
|`D:\Wechat Bot\temp\_cmp.py`|0.00|1|
|`D:\Wechat Bot\temp\_ob_probe.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq9.py`|0.00|1|
|`D:\Wechat Bot\temp\_procs.ps1`|0.00|1|
|`D:\Wechat Bot\temp\verify_close_refresh.py`|0.00|1|
|`D:\Wechat Bot\temp\embedding-final-acceptance.log`|0.00|1|
|`D:\Wechat Bot\temp\_route2.py`|0.00|1|
|`D:\Wechat Bot\temp\management-post-cleanup.log`|0.00|1|
|`D:\Wechat Bot\temp\_msglog.py`|0.00|1|
|`D:\Wechat Bot\temp\_route.py`|0.00|1|
|`D:\Wechat Bot\temp\_t.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_watch_guard.py`|0.00|1|
|`D:\Wechat Bot\temp\set_launch_env.py`|0.00|1|
|`D:\Wechat Bot\temp\_mc_evt.py`|0.00|1|
|`D:\Wechat Bot\temp\_patch_cfg2.py`|0.00|1|
|`D:\Wechat Bot\temp\test_relaunch_direct.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qpath.py`|0.00|1|
|`D:\Wechat Bot\temp\_restartrunner.py`|0.00|1|
|`D:\Wechat Bot\temp\grep_qqver.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq23.py`|0.00|1|
|`D:\Wechat Bot\temp\_wx_act.py`|0.00|1|
|`D:\Wechat Bot\temp\show_mcp.py`|0.00|1|
|`D:\Wechat Bot\temp\_srch.py`|0.00|1|
|`D:\Wechat Bot\temp\reminder-existing-plugin-config-hashes.json`|0.00|1|
|`D:\Wechat Bot\temp\_commit_qq_lifecycle.txt`|0.00|1|
|`D:\Wechat Bot\temp\_commit_qq_guard.txt`|0.00|1|
|`D:\Wechat Bot\temp\_enc_check.py`|0.00|1|
|`D:\Wechat Bot\temp\_db_chat.py`|0.00|1|
|`D:\Wechat Bot\temp\_msglog2.py`|0.00|1|
|`D:\Wechat Bot\temp\_msglog3.py`|0.00|1|
|`D:\Wechat Bot\temp\maibot-weflow-contract`|0.00|2|
|`D:\Wechat Bot\temp\qq-live-role.json`|0.00|1|
|`D:\Wechat Bot\temp\_fix_os.py`|0.00|1|
|`D:\Wechat Bot\temp\_fix_io.py`|0.00|1|
|`D:\Wechat Bot\temp\_threads.py`|0.00|1|
|`D:\Wechat Bot\temp\_policy.py`|0.00|1|
|`D:\Wechat Bot\temp\_route3.py`|0.00|1|
|`D:\Wechat Bot\temp\gsmps-config-api-final.log`|0.00|1|
|`D:\Wechat Bot\temp\_commitmsg3.txt`|0.00|1|
|`D:\Wechat Bot\temp\_commit_qrrefresh.txt`|0.00|1|
|`D:\Wechat Bot\temp\_acc.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq10.py`|0.00|1|
|`D:\Wechat Bot\temp\story-webui-test.log`|0.00|1|
|`D:\Wechat Bot\temp\stub_pkg.py`|0.00|1|
|`D:\Wechat Bot\temp\_astacks.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_start_napcat.py`|0.00|1|
|`D:\Wechat Bot\temp\_webui2.py`|0.00|1|
|`D:\Wechat Bot\temp\_router.py`|0.00|1|
|`D:\Wechat Bot\temp\_hi.py`|0.00|1|
|`D:\Wechat Bot\temp\_hl.py`|0.00|1|
|`D:\Wechat Bot\temp\_commit_qr.txt`|0.00|1|
|`D:\Wechat Bot\temp\_db_chat2.py`|0.00|1|
|`D:\Wechat Bot\temp\_cfghealth.py`|0.00|1|
|`D:\Wechat Bot\temp\_connloop.py`|0.00|1|
|`D:\Wechat Bot\temp\_diag_qq17.py`|0.00|1|
|`D:\Wechat Bot\temp\_rm_qr.ps1`|0.00|1|
|`D:\Wechat Bot\temp\bv-short-link-live-plan.json`|0.00|1|
|`D:\Wechat Bot\temp\_watchdog.py`|0.00|1|
|`D:\Wechat Bot\temp\patch_startnapcat.py`|0.00|1|
|`D:\Wechat Bot\temp\_logger2.py`|0.00|1|
|`D:\Wechat Bot\temp\_logger.py`|0.00|1|
|`D:\Wechat Bot\temp\_recvloop.py`|0.00|1|
|`D:\Wechat Bot\temp\_enc2.py`|0.00|1|
|`D:\Wechat Bot\temp\_native.py`|0.00|1|
|`D:\Wechat Bot\temp\_rs.py`|0.00|1|
|`D:\Wechat Bot\temp\_crlf.py`|0.00|1|
|`D:\Wechat Bot\temp\napcat-current-health.json`|0.00|1|
|`D:\Wechat Bot\temp\_commit_qrwin.txt`|0.00|1|
|`D:\Wechat Bot\temp\_filters.py`|0.00|1|
|`D:\Wechat Bot\temp\test_stop_napcat.py`|0.00|1|
|`D:\Wechat Bot\temp\qq-live-group-audit.json`|0.00|1|
|`D:\Wechat Bot\temp\_dbg.py`|0.00|1|
|`D:\Wechat Bot\temp\anima-research-more.log`|0.00|1|
|`D:\Wechat Bot\temp\maibot-reminder-unit.json`|0.00|1|
|`D:\Wechat Bot\temp\reminder-agent-tool-regression.json`|0.00|1|
|`D:\Wechat Bot\temp\header-baseline.log`|0.00|1|
|`D:\Wechat Bot\temp\qr_probe.png`|0.00|1|
|`D:\Wechat Bot\temp\header-current.log`|0.00|1|
|`D:\Wechat Bot\temp\bv-short-link-acceptance.json`|0.00|1|
|`D:\Wechat Bot\temp\gemini-rpc-MaZiqc.txt`|0.00|1|
|`D:\Wechat Bot\temp\gemini-rpc-hNvQHb.txt`|0.00|1|
|`D:\Wechat Bot\temp\qq-authorized-test-once-20261030.json`|0.00|1|
|`D:\Wechat Bot\temp\gemini-initial-data.json`|0.00|1|
|`D:\Wechat Bot\temp\napcat-login-status.json`|0.00|1|
|`D:\Wechat Bot\temp\symmetry-weflow-build.log`|0.00|1|
|`D:\Wechat Bot\temp\maibot-agent-tools-unit.json`|0.00|1|
|`D:\Wechat Bot\temp\_commit_status.txt`|0.00|1|
|`D:\Wechat Bot\temp\maibot-research-acceptance.json`|0.00|1|
|`D:\Wechat Bot\temp\webui-only.pid`|0.00|1|
|`D:\Wechat Bot\temp\acgpic`|0.00|0|
|`D:\Wechat Bot\temp\agent-tool-candidates`|0.00|0|
|`D:\Wechat Bot\temp\external-repost-install-20261031`|0.00|0|
|`D:\Wechat Bot\temp\help`|0.00|0|
|`D:\Wechat Bot\temp\qrwatch_err.txt`|0.00|1|
|`D:\Wechat Bot\temp\qrwatch_out.txt`|0.00|1|
|`D:\Wechat Bot\temp\qr_window.log`|0.00|1|
|`D:\Wechat Bot\temp\webui-live.out.log`|0.00|1|
|`D:\Wechat Bot\temp\_o3.txt`|0.00|1|
|`D:\Wechat Bot\temp\_qq3.txt`|0.00|1|
