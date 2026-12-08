# Releases 快照正式接入与 12 月 7 日补发

- Lifecycle schema: `operating-modes-v1`
- Status: Active
- Plan slug: `2026-12-08-tang-strategy-release-snapshot-production-plan`
- Revision: `v2-proposed-2026-12-08`
- Design reviews: review-001.md
- Latest design verdict: approve
- Review independence: attested
- Activation evidence: user-instruction:2026-12-08-republish-with-releases
- Current phase: phase-1
- Phase state: in-progress
- Phase entry gate: design-approved
- Next gate: production-acceptance
- Implementation review: implementation-review-001.md
- Final disposition: none
- Verified implementation commit: none
- Lifecycle reconciliation commit: none

## 授权与目标

用户在完成 Releases 草稿往返试验后明确要求“重新发布吧”。本次执行该选定方案的正式接入，并恢复 2026-12-07 发布：快照、Git、Pages、网页验收、Discord 顺序交付与回读均须完成。此指令授权本范围内的正式 Release、必要代码部署与 main 的普通快进推送；不授权无关仓库改动、强推 main、修改交易数据或绕过验收。设计通过后，按本次指令激活实施和发布，无需重复请求同一授权。

发布前维持 circuit open。安装期间暂时禁用固定 cron，保留完整原声明；按步骤 6 在受 lease 保护的恢复移交前恢复同一 enabled cron，成功后确认声明一致，不更改调度、分类器、交易来源或凭据。

## 基线与不变项

- 远端 main 为 `7521714c7351114d196f0172ed42f12b3adb1e55`，最近 Pages run `47471284903` 成功，当前无运行中的发布任务。
- 失败事务为 `production-dfc404a9ba8247708c74782833b7d339-1`，日期 2026-12-07，阶段 committed；原提交 `42d078ea18ce99560562157ddf047c66bb89259a` 未推送，尚无正常交付。
- 原 DB 104914944 字节，SHA-256 `fbc4e1ed518ddd59c5c4794a45c676009c7fc374ca54f488d8f29b727e18dd6a`；前一版 DB SHA-256 `d1f879eb7317a5d7d57ba1b4e2b52c8cd2f082c5de583e2d2750317aee3bf1f0`。
- 已接受行情和规范化交易内容不变，不重新获取行情，不删减日期，不执行 VACUUM 或数据库结构迁移。旧失败 run、事务原文和原提交均保留。
- App 基于试验提交 `34311be`；runner 基于 `c662180`，均使用独立 worktree。开发主目录中的其他未推送提交不并入发布。

## 生产快照合同

运行文件继续使用 `data/sqlite/tang_strategy_live_extended.db`，从 Git 跟踪中移除并加入忽略。Git 跟踪 `data/sqlite/snapshot.json`。

新增生产清单 v2，固定仓库，绑定日期、构建基线提交、完整 DB 和 gzip 的长度/哈希、内容命名的 Release 标签与附件名，以及真实 release ID 和 asset ID。试验 v1 仍可读取，生产路径只接受 v2。清单是信任锚；不使用 latest 或任意 URL，不把下载到的远端清单作为可信输入。

发布 helper：从已接受 DB 打包，创建或复用按 DB 哈希命名的 Release 草稿；附件禁止覆盖；逐字节下载回验后发布为非 latest 的正式 Release，再输出可提交清单。重复执行核验已有对象后复用；同名异内容、缺失、权限错误或不完整上传均停止，不静默覆盖。Release target 是已存在的基线代码提交，不伪称其包含本次 DB。

下载 helper：通过固定仓库和 asset ID 下载，核对 release/tag/asset 元数据和 published 状态，再以已验证的本地清单恢复。采用已有的长度限制、双重哈希、SQLite 完整性/外键/双标的日期校验和不覆盖安装。缓存 DB 只在哈希符合清单时复用；不得把未知本地 DB 覆盖掉。

Pages 和 PR 后端检查在导出/测试前下载对应快照；开发文档和本地验收入口说明缺失 DB 时的显式恢复命令。后端默认运行 DB 路径必须在连接前拒绝缺失清单、缺失 DB 或符号链接，在 init_db 初始化前核对清单和 DB 的长度/哈希；禁止 sqlite3.connect 悄悄创建空的默认 DB。显式指定的隔离测试/候选 DB 路径继续允许受控创建。哈希约束位于启动/初始化边界，不阻止进程内既有候选接受与管理写入。构建来源记录增加清单与 DB 哈希；runner 对新事务同时核验代码提交、清单哈希和 DB 哈希。旧版本页面/事务继续按旧 schema 验证。

## 发布器衔接

新增事务 schema v3，保留 v1/v2 原义，v3 记录清单安装前后哈希和可选的迁移来源证据。市场来源仍独立记录，MCP 显式恢复边界保留，不得因 schema 升级丢失。

新交易日实际 Git 路径为快照清单及发生变化的交易内容；DB 虽被忽略，原有前后字节哈希、漂移检查、pair receipt 和候选接受仍须执行。新增 snapshot_ready 阶段：本地数据接受后上传/回验并安装清单，之后才提交和 push。崩溃后依赖持久哈希识别未安装、已安装未记账或已提交的恢复点；不得重跑已接受的行情导入。仅交易文字变化而 DB 不变时复用既有快照。

Git preflight 检查清单与本地 DB 一致；快进后仅可把已知旧清单对应的缓存替换为新快照，未知漂移须停止。全新检出可显式下载。`local_acceptance.py` 从归档清单取得匹配 DB：优先复用哈希完全匹配的本地缓存，必要时下载该版本，禁止使用不同版本的当前 DB。

## 当前失败事务的迁移与部署顺序

1. 完成本地实现、相应故障测试与独立实施评审。记录待部署的 app 和 runner 提交，确认发布器及 Pages 空闲。
2. 禁用固定 cron，保存原声明和授权凭证，持有现有 publisher lease。备份失败事务两份原文、其接受回执和原 DB；建立保留 `42d078e` 的本地恢复引用。
3. 发布 12 月 4 日和 12 月 7 日两个原样快照。建立代码迁移提交 A（去除 Git DB，清单先指向 12 月 4 日基线）；建立数据提交 B（仅更新清单为 12 月 7 日，保留原 Tang-Publish-Unit 身份）。A、B 都不能含原超限提交作为祖先；main 仍只允许快进。先在 cron disabled、发布器空闲且操作 lease 已释放时把 A 快进推送到 main，等 A 的 Pages 成功并验证 12 月 4 日快照来源；这是实际 Actions 身份下载验证。然后重新取得操作 lease，安装 B 和迁移事务。恢复 runner 推送 B 时 origin/main 必须已经等于 A，保留原 git_remote_race 检查，不放宽父提交规则。
4. 受限迁移函数验证原事务是 committed、未 push、未交付，验证原提交/父提交/DB/内容哈希与操作者指定值一致；验证 B 的父提交是 A、路径集合正确、清单和实际 DB 的哈希一致。先写不可变迁移前副本和迁移回执，再把当前事务显式升级为 v3，记录原 manifest 摘要、原提交、新提交及清单绑定。失败 run 保持失败记录，不伪装其当时已成功。
5. 将干净生产 checkout 对齐到已审核的新提交，同时保留原 DB 字节和原提交恢复引用。按既有流程重新绑定 runner 的代码树与唯一 config-only 后继提交，保留所有历史授权边界。迁移各步骤可凭原文和回执核对，不依赖手工猜测。
6. 完成安装后，在仍持有操作 lease 且 circuit open 时恢复原 enabled cron 声明，并验证现有 production authority（其 enabled=true 检查保持不变）。记录本次恢复的 circuit 复位回执；在受 lease 保护的移交点复位 circuit，释放操作 lease后立即运行既有生产恢复命令，让 B 普通推送、Pages 构建、来源核验、SPY/QQQ 页面验收、summary → SPY 文本和截图 → QQQ 文本和截图的交付与回读完成。任何并发 cron 必须竞争同一 lease，不能并行发布；任一后续失败重新保持暂停。
7. 成功后确认事务 finalized、没有重复交付，确认原 cron enabled 声明保持一致，运行 self-test/authority 检查。留存实际 commit、workflow 和 message IDs。

## 验证与完成条件

- helper：真实 12/4 与 12/7 快照上传、回验、正式发布；错误哈希/ID/仓库/标签/草稿/内容冲突/超长流拒绝，重复调用复用同一附件。
- runner：v1/v2 不变，v3 普通 TV 与显式 MCP、canonical-only、忽略 DB 的漂移、清单安装崩溃恢复、上传后未提交、提交后未 push、安全迁移重复执行与错误前提拒绝。
- 来源记录：旧 schema 回归，新 schema 缺失或 DB/清单哈希不符拒绝；本地截图回退使用正确快照。
- 项目规定的后端、前端和治理验证；下载 DB 的完整性、历史日期保全与 2026-07-17 回归。实际 Actions 身份下载成功，目标日期双标的网页通过现有 hosted 验收。
- 所有接受数据 SHA-256 保持原值；生产新 Git 提交不含超过 100 MiB 的 blob。远端 Git、Pages 与 Discord 全部取得真实回执后才声明补发成功。

失败时保留原文、快照和已完成步骤证据，保持 cron 暂停或 circuit open；不能通过删除历史行情、重置交付回执或强推 main 恢复。未被替代的正式快照不得清理。

## 部署前验收

独立实施评审 accept/high；runner 277、backend 99、快照 22、治理 14、frontend 77 项通过。正式基线 Release `473182776` 与 12 月 7 日 Release `473184169` 已真实上传、下载回验并发布，原 DB 字节保持不变。GitHub API 的两次 EOF 在同名对象重试中恢复，没有覆盖附件。后续仍须完成 A/B 快进、Actions、网页和 Discord 回读。
