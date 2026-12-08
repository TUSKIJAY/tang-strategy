# Releases 正式接入实施评审 - 部署前代码

- Review target: `docs/exec-plans/active/2026-12-08-tang-strategy-release-snapshot-production-plan.md`
- Review target revision: `v2-proposed-2026-12-08`
- Review type: implementation
- Reviewer ID: `/root/review_release_trial`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立检查应用与发布器的未提交实现及错误路径, 在临时仓库复现并复核修复, 独立运行快照 22 项, 隔离状态目录中的事务 12 项及原生临时目录下的启动保护 7 项测试; 审阅执行者持久化验证记录. 本评审未参与产品实现, 未调用远端, 未改动生产状态.
- Verdict: accept
- Confidence: high

**审核对象**: `2026-12-08-tang-strategy-release-snapshot-production-plan.md` 的部署前代码实现. 应用基线为 `34311bee1a21bb23905a8cf622873f53a3a476da`, 发布器基线为 `c66218009a1f6a9e1d6279c0f17e579c1c65c131`; 本次审核覆盖这两个基线之上的当前工作区实现, 尚未绑定最终部署提交.

## 整体判断

**裁决**: accept

**置信度**: high

本结论接受部署前代码, 允许进入方案规定的部署验证阶段. 正式 Release, A/B 提交, 生产安装和补发尚未完成, 计划应继续保持 Active.

## 总体评价

实现建立了完整的快照信任链: 生产清单固定仓库和 Release/asset 身份, 发布先以真实下载校验附件和 DB, 再转为正式 Release; 恢复只接受可信本地清单, 缓存必须匹配完整字节哈希. Pages 和本地截图路径均记录并验证代码, 清单, DB 三项来源, 不把当前缓存误当作任意历史版本的数据.

发布器 v3 保留原数据接受和交付阶段, 增加 snapshot_ready 与清单前后哈希. 旧事务迁移有不可变双份原文及精确字节绑定的重放记录, 不重置旧失败记录或交付身份. 审核发现的缓存恢复, 提升时边车检查, 连续管理写入和路径别名问题均已修复并复核, 当前没有部署前阻断项.

## 已验证项

- **发布与下载.** `scripts/tang_db_release.py` 拒绝错误仓库, schema, Release/asset ID, 标签, target, 附件长度/哈希及未发布状态. 已有正式附件必须核验后复用, 不调用覆盖上传. 下载内容通过原有流式解压上限, DB 哈希, SQLite 完整性, 外键和日期检查后安装, 未知既有缓存不替换. 独立快照测试 22/22 通过.
- **缓存快进恢复.** 更新意图在 Git 前进前持久化, 下载失败保留原 HEAD 和缓存. HEAD 已前进但缓存尚未提升的中断由同一意图恢复, preflight 在普通缓存校验前处理该状态. 最终提升使用与后端一致的 `.write.lock` 和文件锁, 在锁内重新检查 HEAD, 清单, 源 DB 哈希和所有 SQLite 边车, 下载期间出现 WAL 或缺少 DB 却残留边车均在替换前拒绝. 独立事务测试 12/12 包括这些四项故障行为, 使用隔离临时状态目录.
- **启动与管理写入.** 默认运行路径始终拒绝缺失 DB/清单及符号链接, 首次初始化在既有写锁内校验快照. 进程内按规范化目标路径和清单哈希记录已验证来源, 连续合法管理导入可完成; 新进程或新清单仍需重新核验. 原始路径和解析后路径一致参与识别, 父目录别名及解析后的 DB 符号链接不能跳过保护. 独立启动保护测试 7/7 通过, 包含两次真实管理导入和全部新增路径回归.
- **v3 恢复与 MCP 边界.** 实际 Git 路径集合改为清单和变更的规范化内容, 被忽略 DB 的前后哈希仍参与恢复证明. 清单已安装但事务未记账, 已提交但未 push, 未知清单漂移和 DB 漂移分别有明确处理. MCP 包校验, provider 路由, pair receipt digest, 显式相同包恢复及来源说明均按 market_input 识别, 不因事务版本变成 3 而跳过; 原 v1/v2 读入约束保留.
- **旧事务迁移重放.** 迁移验证原 payload, 提交及父提交, 原 Git DB 与接受哈希, 当前规范化内容, B 的父提交/路径/发布单元身份及 A 的 DB 基线. 先保存两份原文和旧/新精确字节摘要, 再写当前冗余 manifest; 中断重放只接受原字节或记录绑定的新字节, 其他状态拒绝. 双份写入中间崩溃及重复调用已独立测试.
- **来源与现有发布检查.** schema v2 来源校验绑定代码提交, snapshot SHA-256 和 DB SHA-256; hosted 捕获在同一浏览器请求上下文中于截图前后核对, 本地回退从对应归档清单恢复并生成相同身份. v3 不能只凭旧 schema 的代码提交通过. 原 enabled-cron 授权, 代码树/config-only 后继约束, 普通快进和交付回读没有被放宽.
- **其余执行证据.** [验证记录](./evidence/validation.json) 和日志提供 runner 277 项, [backend 99 项](./evidence/backend-tests.txt), 快照 22 项, 治理 14 项, frontend 77 项通过, 以及 250 个 market-day 条目/9 个策略的静态导出和构建. 最终路径修复另有 [启动回归记录](./evidence/startup-revision-tests.txt) 及本次独立 7 项复验. [运行时验收记录](./evidence/assemble-acceptance.json) 覆盖 2026-07-17 与 2026-12-07 的 SPY/QQQ, 接受 DB 哈希仍为 `fbc4e1ed518ddd59c5c4794a45c676009c7fc374ca54f488d8f29b727e18dd6a`. 两个工作区 diff 检查无空白错误.

## 问题清单

### 严重问题

- 无未解决项. 缓存替换前的边车/互斥保护和默认 DB 哈希校验路径已复核.

### 中等问题

- 无未解决项. 下载失败与 HEAD/cache 中断恢复, 连续管理操作回归均已修复并通过行为测试.

### 轻微问题

- 无需阻止进入部署验证的遗留项.

## 未验证项

- 正式 12 月 4 日和 12 月 7 日 Release 的真实上传, 回验, 发布状态和重复调用结果尚待执行. 既有草稿试验不能替代这些生产回执.
- 基线 snapshot.json, 移除 Git DB 跟踪, A/B 提交及最终部署提交尚未生成. 必须核对 A/B 的准确差异, 祖先链不包含原超限提交, B 保留原发布单元, 并绑定实际 app/runner 提交.
- 实际 Actions 身份下载, A 的基线 Pages, B 的三项来源与双标的网页验收尚未执行.
- 生产双份旧事务保全, 迁移记录, runner 授权重新绑定, cron/lease/circuit 交接及 Discord 顺序交付/回读尚未执行. 本评审未直接访问这些易变生产状态.

## 裁决理由

当前代码符合已批准 v2 的部署前范围, 已证实的故障均有修复和针对性复核, 因此裁决 accept/high. 此结论不表示生产迁移或 12 月 7 日补发成功. 执行者必须继续取得正式 Release, A/B, Actions, 网页和 Discord 的真实回执, 确认事务 finalized 且无重复交付后, 再补充部署后验收与计划收尾记录.
