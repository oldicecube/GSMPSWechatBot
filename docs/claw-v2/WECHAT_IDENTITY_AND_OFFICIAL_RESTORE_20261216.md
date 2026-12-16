# 微信身份取证、临时文件清理与 MaiBot 官方行为恢复

审计与验证日期为 2026 年 12 月 16 日。工作分支为 `feat/claw-v2-architecture`。本轮以新 Claw 运行效果与可追溯性为优先。

## 执行边界

- 没有启动旧机器人或新 Claw 生产循环，没有向真实群聊发送消息，没有操作生产微信桌面。
- 微信检查通过现有鉴权读取 WeFlow health、sessions 与 messages。SSE 自检只验证响应头，不读取事件内容。
- 按用户要求暂不处理 NapCat。没有启动 QQ 客户端，没有改动 QQ 平台配置或取消 QQ 自检。
- 清理范围为上一轮明确列出的五项候选。nginx、运行依赖和其他业务目录均保留。
- 官方恢复以原始引入的 MaiBot 1.3.15 固定版本为依据。没有执行全仓跨版本升级。

## 一、清理结果

五项均已移出 D 盘，原路径不再存在。

|原相对路径|逻辑大小 MiB|结果|
|---|---|---|
|temp/db-recovery-20261117|299.90|备份核对后移出|
|temp/db-repair-20261118-013616|148.82|备份核对后移出|
|temp/MaiBot-before-expression-time-repair-20261031.db|49.07|备份核对后移出|
|temp/maibot-reference|47.16|备份核对后移出|
|depends-data/napcat/installers/QQ_9.9.33_260813_x64_01.exe|300.00|仅移出安装包，未动已安装客户端|

合计 885,999,868 bytes，约 844.96 MiB。核对时 D 盘可用空间约 1,373,270,016 bytes，即约 1.28 GiB。逻辑文件大小与文件系统实际空间变化可能略有差异。

完整备份位于 `C:\MaiWorkspace\backups\cleanup-20261216`。`manifest.json` 记录五项全部通过逐文件 SHA256 核对。

自动审批拒绝了递归删除操作，因此采用可逆跨盘移出，没有永久销毁数据。C 盘同时保留核对备份与移出的原件，其中参考仓库原件因隐藏 Git 文件分布在 `removed-from-d/maibot-reference` 与 `reference-move-remainder`。这会占用额外 C 盘空间，本轮没有擅自再删备份。`D:\nginx\logs\access.log` 核对时仍存在。

## 二、微信只读取证

证据文件为本机 `C:\MaiWorkspace\audits\claw-20261216\wechat-readonly-probe.json`。群号与账号只保留哈希，不输出群名、昵称或聊天正文。

查询范围为近七天，每个允许目标群取最新 100 条，共 200 条。实际返回样本集中在最近数小时，不能解释为完整七天统计。

|指标|结果|
|---|---|
|当前会话目录|288 项|
|存在重复展示名称的名称组|3 组|
|当前允许且可解析的目标群|2 个，名称均唯一|
|自身方向消息|39 条|
|群友方向消息|161 条|
|自身作者可被现有身份配置匹配|39 / 39|
|原始引用 XML|14 条，展示 content 均没有 refermsg 结构|
|缺作者记录|两个群分别 2 条、8 条，可能包含系统消息|

39 条自身样本说明当前账号配置在这些样本中能够正确匹配。没有据此认定生产中所有身份问题都不存在，也没有证据支持“当前自身账号配错”的结论。

### 已确认的接口缺陷

`weflow-core/src/services/messagePushService.ts` 的 `buildPayload` 同时提供展示用 `content` 与原始 `rawContent`。`getMessageDisplayContent` 对类型 49 提取标题或占位文本，引用作者与原文仍位于 `rawContent` 的 `refermsg`。

新 Claw 原先读取 `text || content`，真实引用消息的结构因此可能丢失。本轮 `src/claw/l1/normalize.py` 改为优先读取 `rawContent`，将当前作者正文、引用作者、引用原文与引用 ID 分离。记忆输入仍只使用本条作者正文。损坏 XML 不退回可能混有引文的展示文本。

### 身份与事件处理加固

- 协议布尔值按 true/false、1/0 与对应字符串解析，避免字符串 false 被当作真值。
- WeFlow `isSend=1` 可证明当前账号自身方向，缺作者时仍归为自身。明确配置的其他机器人账号在 `isSend=0` 时也属于同一自身身份。
- 结构化作者优先。群 ID 不得充当作者，sender 对象不再直接字符串化。
- 仅可信原始群消息中的协议前缀可补充作者。展示正文和未知嵌套 wrapper 不得伪造自身账号。
- 撤回事件、缺会话、缺作者、无效数值与未来时间戳拒绝进入正常对话。
- 多气泡自身回显继续通过已发送记录去重，不重复唤醒和写入记忆。
- 新 Claw 的 L2 与 L4 使用同一份操作者配置的自称和别名。不读取旧 behavior_style，也不根据群聊内容推断新身份。

### 出站路由与剩余风险

`src/claw/l1/adapters.py` 每次微信出站前读取当前会话目录，按稳定群 ID 查唯一会话，再校验名称唯一与白名单。目标缺失、重名或不再允许时拒绝发给 sender。

旧白名单共有五个字符串，其中一个群同时以名称和 ID 配置。当前解析为两个独立群，另有两条历史名称找不到会话。本轮保留配置，将这两条标记为未激活。至少有一个有效目标才能通过检查，匹配歧义仍阻断。未来每次实际发送都必须重新核验。

既有 `core/wechat_sender/wechat_sender_v3.py::search_group` 仍通过 Ctrl+F 搜索名称并选择首项。本轮增加的目录校验可以减少错误名称和重名风险，但没有实现微信桌面最终窗口的稳定群 ID 核验。搜索结果变化或选择错误仍是剩余风险。出站 payload 的 recipient_id/group_id 用于路由关联，不代表 UI sender 已改为按 ID 直接发送。此次没有操作桌面验证实际窗口。

## 三、MaiBot 魔改恢复

对照官方仓库 `Mai-with-u/MaiBot` 的原始引入版本 1.3.15，固定提交 `baf2bc02e723078d108fafbb3353f69c8929f2bc`。本地 Git 对象含有该版本，可逐文件读取官方内容与核对 SHA256。

|恢复文件|发现的潜在影响|
|---|---|
|src/chat/replyer/maisaka_expression_selector.py|将 legacy 短回应复活并泛化为接梗或复读场景|
|src/chat/replyer/expression_vector_index.py|用泛化表达值覆盖向量候选场景，可能破坏语用匹配|
|src/chat/replyer/maisaka_generator_base.py|向 Replyer 增加任务交接、工具约束、身份与主动分享指导|
|prompts/zh-CN/expression_evaluation.prompt|改变表达评价倾向|
|prompts/zh-CN/jargon_compare_inference.prompt|加强非标准表达推断|
|prompts/zh-CN/jargon_inference_content_only.prompt|鼓励依据不足时推断黑话|
|prompts/zh-CN/jargon_inference_with_context.prompt|鼓励高频或冒犯表达的学习与解释|
|prompts/zh-CN/learn_jargon.prompt|提高非标准、粗口与阴阳表达的学习倾向|
|prompts/zh-CN/learn_style.prompt|加强冒犯口头禅等表达学习倾向|

上述九份文件均恢复为固定官方版本内容，并由九项 SHA256 回归锁定。恢复前完整内容位于 `C:\MaiWorkspace\backups\cleanup-20261216\maibot-customizations`，manifest 记录官方版本及恢复后哈希。

新 Claw 原本就不加载这九份旧 Replyer/学习 Prompt。此次恢复消除未来误复用的风险，不能据此宣称新 Claw 口吻必然发生直接变化。新 L4 仍保留独立 SocialIntent 边界，不回接旧 MaiSaka 主循环或旧黑话库。

本轮也复核了旧接收、人物解析、配置和模型层的剩余差异。身份 ID 优先与同名拒绝、引文与学习证据隔离、异常传播、端点兼容、学习排除和访问控制等保护性改动予以保留。文档生成器仅在要求非空时追加 user 消息的差异也保留。没有把这些保护连同旧功能一起整体覆盖回官方版本。旧 Planner/工具主循环的其他差异与新运行时保持隔离。

## 四、审计与验证

新增微信协议回归覆盖方向布尔、缺作者、自身多账号、真实 content/rawContent 引用结构、群 ID 与 sender 对象、损坏 XML、作者前缀、撤回、无效时间戳、名称变更、重复名称、会话缺失、过期白名单、多气泡去重和可信自称来源。

审计事件新增身份分类依据、原始方向、引用是否存在、身份拒收、事件忽略、路由核验和路由拒绝。周报新增微信身份与路由计数，并明确目录核验不包含桌面目标验证。这些计数记录分类依据，不能自动证明分类准确率。

|验证范围|最终结果|
|---|---|
|python -m pytest tests -q|303 passed，3 warnings|
|python -m pytest tests/claw_replay -q|98 passed，1 warning，已包含在上述 303 项中|
|官方恢复哈希|9 / 9 通过|
|离线完整闭环|通过，真实消息发送 0 条|
|python claw_main.py --preflight|25 项，23 PASS、2 FAIL，退出码 2|
|生产状态库检查|integrity_check 为 ok，messages/tasks/signals/sends/memory_writes 均为 0|

Warnings 为既有 pytest 与 Pydantic 弃用提示。旧 Dashboard 与旧插件独立基准没有在本轮重跑，不能把上述结果扩展为全仓所有套件全绿。

真实 preflight 中微信鉴权、两个有效目标路由、L2/L4 模型、Embedding、独立记忆、工作区、ACP 空会话、端口互斥等通过。失败项仅为既有 NapCat HTTP 与 WebSocket 连接失败。本轮没有关闭 QQ 配置来使结果全绿。完整双平台启动仍被自检阻止，原 start.bat 的 Claw 一键入口保持不变。

最初一次 Embedding 探针失败并阻断写入，后续单独复核与最终完整 preflight 均通过。该记录说明服务存在瞬时可用性风险，不能承诺持续健康。全过程没有进行静默降级。

离线演练位于 `C:\MaiWorkspace\audits\claw-20261216\simulation-wechat-official-final`，使用隔离状态库与替身模型、执行器和发送器。完成合成群聊刺激、素材选择、发散与收敛、任务派发、文件 Verifier、COMPLETED 后 ABSORBED、SocialIntent 渲染、一次模拟发送、一次 Dreaming 和只读周报。共 7 次替身模型调用，待消费 outbox 为 0。演练不会证明真实群聊效果。

测试控制台、最终 preflight 与生产只读周报分别保存在同级 `final-all-tests-wechat-official.txt`、`final-replay-wechat-official.txt`、`final-preflight-wechat-official.txt` 和 `weekly-production-wechat-official.md`。

## 五、最终判断

真实接口已确认存在展示正文丢失引用结构的问题，修复与离线协议回归均完成。自身账号配置在抽样消息中匹配正常。身份结构、可信自称来源、出站会话映射及后续审计均已加固。

尚不能宣称微信适配器绝无误投或身份误识别。微信桌面最终目标核验与真实群聊发送没有实测，模型语义判断仍可能出错。NapCat 两项前置条件未满足，当前双平台实战启动仍会被正确拦截。
