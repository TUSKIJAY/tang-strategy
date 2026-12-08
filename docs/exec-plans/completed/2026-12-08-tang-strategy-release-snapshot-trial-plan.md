# Tang Strategy Releases 数据库快照试验

- Lifecycle schema: `operating-modes-v1`
- Status: Completed
- Plan slug: `2026-12-08-tang-strategy-release-snapshot-trial-plan`
- Revision: `v1-proposed-2026-12-08`
- Design reviews: `review-001.md`
- Latest design verdict: approve
- Review independence: attested
- Activation evidence: `user-instruction:2026-12-08-try-releases-snapshot`
- Current phase: none
- Phase state: none
- Phase entry gate: closed
- Next gate: closed
- Implementation review: `docs/exec-plans/reviews/2026-12-08-tang-strategy-release-snapshot-trial-plan/implementation-review-001.md@accept`
- Final disposition: Completed
- Verified implementation commit: `0853b1650f7113b6a685c26b206aa98da35b52df`
- Lifecycle reconciliation commit: containing closeout commit

## 请求与边界

用户选中了“数据库快照放到 GitHub Releases，仓库保存版本和校验值，构建时下载、校验、解压”的方案，并要求“要不试试这个？”。本计划把这项授权落实为一次真实的草稿 Release 上传、下载、数据库校验和本地网页构建试验。设计通过后，以本次用户指令激活并执行这项试验。

本次不切换生产。生产迁移涉及 OpenClaw 的数据库哈希、事务路径集合、提交身份、启用凭证和失败恢复；这些变更须以试验结果形成具体切换方案后单独授权。不修改生产 DB、失败事务、cron、熔断状态和 Discord 内容，不推送分支、不创建 PR、不发布 Pages。

开发基线为远端 main `7521714c7351114d196f0172ed42f12b3adb1e55` 的独立 worktree。保留开发主目录中的未推送提交与 output 文件。

## 事实

- 12 月 7 日事务停在 committed；本地提交 `42d078ea18ce99560562157ddf047c66bb89259a` 未推送。
- 当前 DB 为 104914944 字节，SHA-256 为 `fbc4e1ed518ddd59c5c4794a45c676009c7fc374ca54f488d8f29b727e18dd6a`。
- GitHub 拒绝普通 Git 中超过 100 MiB 的文件。
- 当前 Pages 工作流从 DB 导出 JSON，再构建静态网站。试验复用相同导出命令和构建命令。
- 当前 runner 的失败事务、数据库哈希和提交身份均为持久证据，不得通过直接改写这些证据伪装恢复。

## 实现

增加一个仅使用 Python 标准库的显式命令行工具及必要测试。工具不接入默认发布路径。

1. `pack`：只读打开固定的已接受 DB，拒绝 WAL/journal 边车文件和输入漂移。将字节复制到隔离目录并验证 SQLite 完整性、外键以及 SPY/QQQ 目标日期，然后用固定 gzip 时间戳压缩。输出清单绑定仓库、日期、来源本地提交、完整 DB 和压缩包的 SHA-256 与长度，以及由内容哈希生成的附件名和试验 Release 标签。
2. `restore`：接受本地可信清单和下载的附件。拒绝未知字段、非法格式、错误仓库、路径穿越、长度或哈希不一致。流式解压到同目录临时文件，并以清单长度限制解压量；完成 DB 哈希、完整性、外键及日期检查后才创建目标文件。默认拒绝覆盖既有目标。失败清理临时文件。
3. 远端试验由已配置的 `gh` CLI 完成：在 `TUSKIJAY/tang-strategy` 创建一个明确标记试验的 draft release，target 固定到已存在的远端基线。上传压缩 DB 与清单；不覆盖已有附件；重新查询 release/asset ID，通过该 ID 下载到新的隔离目录。Release 保持 draft，保留供用户检查。
4. 使用下载恢复的 DB 副本，通过 `TANG_DB_PATH` 导出最新 250 个 market-day 条目和 v3/v4/v5 策略，再执行现有静态构建。核对 2026-12-07 的 SPY/QQQ 和 2026-07-17 的历史回归数据。导出工具会初始化数据库，因此所有导出和运行验收均只使用恢复副本。
5. 保存紧凑 JSON 验收证据与一页运维说明，列出后续生产切换需要修改的具体模块和当前未推送事务的处理顺序。删除本次临时 DB、下载附件和生成网站；保留草稿 Release 和文本证据。

## 验证

- gzip 往返后 DB 的逐字节 SHA-256 相同；源 DB 哈希前后不变。
- 错误压缩包、错误清单、过长解压流、错误日期、损坏 SQLite、外键失败和已有目标均拒绝，且没有被当作成功安装的文件。
- 同一输入打包两次获得相同附件哈希，清单不得包含机器路径或凭据。
- 真实 Release ID、asset ID、下载长度和哈希写入验收记录；说明草稿下载使用本机身份，不冒充 GitHub Actions 或匿名下载验证。
- 现有静态导出和构建通过；目标双标的与历史回归条目可读取，1m/5m K 线非空。
- 运行项目要求的治理检查和针对新增工具的测试，必要的前端构建验证。独立实施评审后交付。

## 收尾与后续生产切换

这项试验完成的含义是 Releases 附件经过真实往返，并能作为现有静态导出的输入；不意味着生产已经迁移或 12 月 7 日已经补发。

正式切换必须在已有发布器互斥锁下进行：保全失败事务和原提交；为接受的 DB 上传并核验快照；以新清单提交取代未推送的大 DB 提交，不能把超限提交作为祖先推送；按新事务版本协调 DB 哈希与清单身份；更新构建下载步骤、Git 路径白名单和 runner 授权绑定；最后验证 Pages 与交付回读。未经该项明确授权，不执行此段。

## 执行状态

- phase-1：独立设计结论 approve；按用户本次“要不试试这个？”执行上述有界试验。生产切换仍在范围之外。

## 已取得的试验证据

真实草稿 Release 473148830 往返通过；还原 DB 的逐字节哈希与来源一致。导出 250 个行情条目、9 个策略，静态构建通过；最新日与历史回归日双标的 runtime/static K 线数量一致。12 项快照测试、14 项治理测试、77 项前端测试通过。生产 DB、事务、cursor、circuit 和部署配置哈希保持一致，临时大文件与站点产物已清理。

- [验收 JSON](../reviews/2026-12-08-tang-strategy-release-snapshot-trial-plan/evidence/acceptance.json)
- [操作与后续切换说明](../../release-snapshot-trial.md)

## 最终结论

独立实施评审 implementation-review-001 为 accept/high。该计划按有界试验范围 Completed；真实 Release 往返和本地构建通过。生产迁移、Actions 下载身份验证和 12 月 7 日补发尚未执行。
