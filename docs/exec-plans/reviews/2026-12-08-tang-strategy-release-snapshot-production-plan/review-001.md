# Releases 正式接入与补发方案独立评审

- Review target: `docs/exec-plans/active/2026-12-08-tang-strategy-release-snapshot-production-plan.md`
- Review target revision: `v2-proposed-2026-12-08`
- Review type: design
- Reviewer ID: `/root/review_release_trial`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立阅读应用仓库启动合同, operating-modes, v2 方案, Pages/PR 工作流, DB 初始化入口和构建来源脚本; 阅读发布器 transaction, production, local_acceptance, activation, phase5_guards, tang_publish 及 state_store 中相关检查和恢复路径. 本评审上下文未起草被审方案, 未修改实现或生产状态, 未执行远端调用.
- Verdict: approve
- Confidence: high

**审核对象**: `2026-12-08-tang-strategy-release-snapshot-production-plan.md`, revision `v2-proposed-2026-12-08`.

## 整体判断

**裁决**: approve

**置信度**: high

## 总体评价

v2 方案具备可执行的迁移顺序. 代码提交 A 保持 12 月 4 日数据基线, 数据提交 B 独立表达 12 月 7 日发布单元; 原超限提交只保存在本地恢复引用和迁移证据中. A 先推送并完成真实构建身份验证, 随后 B 仍经过现有 expected_parent 和远端竞争检查, 不需要放宽普通发布规则.

旧事务通过受限迁移显式升级, 原文和失败 run 保留, 数据与交付身份不重造. 快照清单成为受版本控制的信任锚, 本地运行 DB 仍需字节哈希保护. 方案同时覆盖忽略 DB 后的缺失检测, snapshot_ready 恢复点, MCP 原有边界, 构建来源绑定和 cron/lease/授权衔接, 未以存储迁移为由削弱现有发布验收.

## 核验范围与结论

- **A/B 与远端基线.** 当前 `transaction.push_transaction` 要求远端等于事务父提交, 否则拒绝. v2 明确先推 A, 等待其 Pages 和 12 月 4 日来源验证, 再迁移并恢复 B. `B.parent=A`, 远端 `origin/main=A`, 保留原 `git_remote_race` 判断, 解决了直接把两提交链交给旧恢复路径的执行障碍.
- **旧事务迁移.** 迁移前必须证明 committed, 未 push, 无交付, 原提交/父提交/DB/内容与指定值一致; 迁移后验证 B 的父提交与路径集合, 保留原 Tang-Publish-Unit. 原文副本与迁移回执先落盘, 当前事务再变为 v3. 原失败 run 不改写成成功, 新成功由新的恢复回执说明.
- **默认 DB 缺失.** 当前后端 startup 调用 `init_db`, 其连接会创建不存在的文件. v2 已要求默认运行路径在连接前拒绝缺失清单, 缺失 DB 或符号链接, 并在初始化前核验长度与哈希. 隔离候选/测试路径允许受控创建, 进程内接受写入不受全局只读限制, 与现有候选接受机制兼容.
- **快照完整性与重试.** 固定仓库, 内容标签, 真实 Release/asset ID 和双重长度/哈希绑定避免依赖 latest 或远端自报清单. 已有对象仅在核验相同内容后复用, 不覆盖冲突或不完整附件. 已接受 DB 的上传和清单安装发生在提交前; snapshot_ready 与持久清单哈希负责恢复, 不重新获取已接受行情.
- **schema v3 和市场来源.** 当前多个分支以 `schema_version == 2` 判断 MCP: 包校验, provider 选择, pair receipt 绑定, 显式恢复输入相等检查和交付来源说明. v2 方案明确市场来源独立于事务版本, 并要求 v3 TV/MCP 与 v1/v2 回归, 防止升级后跳过这些检查.
- **构建与截图来源.** 当前 Pages 只从 Git DB 导出, `local_acceptance.py` 也直接从归档取 DB. 方案同时改造两条路径, 绑定归档清单和对应 DB, 校验代码/清单/DB 三项来源, 旧 schema 保持原义. 未匹配的当前缓存不可作为历史版本输入.
- **部署授权.** `activation.verify_config_only_descendant` 要求绑定代码提交之后恰好一个 config-only 提交; `validate_production_authority` 要求原 cron enabled=true. v2 保留这些检查, 在持有操作 lease 且 circuit open 时恢复原 cron, 完成授权核验后记录 circuit 复位并移交同一互斥机制. 推 A 时释放操作 lease, cron 保持 disabled, 等待 Pages 后重新取得 lease, 与应用推送前的空闲检查一致.

## 问题清单

### 严重问题

- 无未解决的设计阻断项. A/B 远端基线, 默认 DB 缺失和 enabled-cron 恢复前提均已在 v2 给出具体处理顺序.

### 中等问题

- 无.

### 轻微问题

- 无. 授权章节的 cron 概括已与部署第 6 步对齐: 安装时禁用, 在 lease 与 circuit 保护下于恢复前重新启用, 成功后确认原声明仍一致.

## 未验证项

- 新实现和故障测试尚未审查. 实施评审须验证 snapshot_ready 前后与提交前后的恢复点, 所有原 schema v2 MCP 分支, 以及迁移时两份冗余 manifest 写入之间发生中断的可证明恢复; 未知混合状态必须停止, 不从主/备中任意选一份.
- 当前远端 main, Pages 空闲状态, lease, 原事务和 DB 哈希未由本评审重新访问生产核验. 这些是部署时必须重新确认的易变前提.
- 正式 Release 的重复调用, 实际 Actions 身份下载, A/B 的真实推送与来源, 页面验收, Discord 顺序交付和回读仍须以执行回执证明.

## 裁决理由

方案已将发现的执行障碍落实为具体顺序和检查, 原有数据, Git, 授权与交付保护继续成立, cron 概括与具体部署顺序也已一致. 因此对 v2 裁决 approve. 本结论支持按现有用户指令推进已选定范围, 不能替代实施评审或远端成功回执; 仅在真实补发链路全部完成后才能声明 12 月 7 日恢复成功.
