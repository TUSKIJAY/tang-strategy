# Release 快照试验实施独立评审

- Review target: `docs/exec-plans/completed/2026-12-08-tang-strategy-release-snapshot-trial-plan.md`
- Review target revision: `v1-proposed-2026-12-08`
- Review target commit: `0853b1650f7113b6a685c26b206aa98da35b52df`
- Review type: implementation
- Reviewer ID: `/root/review_release_trial`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立阅读工具实现, 测试和运维说明; 复跑 12 项测试并补充本地失败清理探测; 独立计算真实下载附件及解压流哈希, 读取四个静态导出文件; 审阅已提交的远端, 构建和生产保护回执; 确认清理路径已不存在. 本评审上下文未参与产品实现, 未执行远端调用或改动生产状态.
- Verdict: accept
- Confidence: high

**审核对象**: `2026-12-08-tang-strategy-release-snapshot-trial-plan.md` 的实施结果, 提交 `0853b1650f7113b6a685c26b206aa98da35b52df`.

## 整体判断

**裁决**: accept

**置信度**: high

## 总体评价

有界试验达到批准的目标. 打包, 真实草稿附件传输, 恢复校验和现有静态构建形成完整证据链, 压缩前后长度及内容均有独立校验. 代码通过预期源哈希约束复制结果, 拒绝 SQLite 边车和输入漂移; 恢复采用受限流式解压, 完整校验后才原子创建目标. 失败案例和竞争目标文件均得到实测覆盖.

实现未接入默认生产数据路径. 清单和运维说明区分本地 DB 来源提交与远端 Release target, 明确本机认证下载的验证范围. [验收记录](./evidence/acceptance.json) 保留 `production_migrated=false` 与 `production_run_recovered=false`, 与本次实际范围一致.

## 已验证项

- **实现与提交一致.** 已逐行检查 `scripts/tang_db_snapshot.py`, 阅读配套测试及运维说明; 最终提交中的这三份文件与已审阅版本没有差异.
- **数据安全与失败清理.** 12 项 focused tests 独立复跑通过, 并将 ResourceWarning 提升为错误. 补充构造了压缩尾部截断, 保留 SQLite 头但破坏内部页面, 以及已有打包目录三种情况: 前两项均拒绝且无目标或临时文件残留, 后者保留原文件. 这些额外探测只使用自动清理的临时目录.
- **确定性和不覆盖.** gzip 显式使用空文件名, 固定时间戳和压缩级别; 测试在不同输出目录比较完整字节并检查文件名标志. 恢复先校验长度, 哈希, 完整性, 外键和目标双标的, 再以同目录硬链接发布, 竞争进程先创建的目标不会被覆盖.
- **真实附件逐字节验证.** 清理前独立确认下载清单与本地可信清单逐字节相同. 下载 gzip 为 `33990441` 字节, SHA-256 为 `e92730ab52afe06178eabcd5d12a25b018a76f8e65b1525eba6747062df68c94`; 流式解压得到 `104914944` 字节, SHA-256 为 `fbc4e1ed518ddd59c5c4794a45c676009c7fc374ca54f488d8f29b727e18dd6a`.
- **草稿回执.** 执行者保存的查询结果记录 Release `473148830`, manifest asset `848346423`, gzip asset `848346424`, `draft=true`, 两附件状态均为 `uploaded`. 远端 target 为 `7521714c7351114d196f0172ed42f12b3adb1e55`, DB 来源为 `42d078ea18ce99560562157ddf047c66bb89259a`. 最终验收记录说明下载后再次检查了草稿状态.
- **导出与构建.** [导出日志](./evidence/static-export.txt) 记录 250 个 market-day 条目和 9 个策略; [构建日志](./evidence/static-build.txt) 记录静态构建成功; [前端测试日志](./evidence/frontend-tests.txt) 为 77/77. 清理前独立读取 SPY/QQQ 的 2026-12-07 和 2026-07-17 四个 JSON, 1m/5m 数量分别为 `851/191`, `944/192`, `868/192`, `960/192`, 与验收记录中的运行时数量一致.
- **生产保护与收尾.** 验收记录提供生产 DB, circuit, cursor, 原事务 manifest 及 deployment 的前后相同哈希, publisher 原 HEAD 与干净状态, circuit 仍为 open. 评审独立确认 `output/release-snapshot-trial`, `frontend/public/reviews`, `frontend/dist` 三处试验产物已不存在. 草稿和紧凑文本证据保留.

## 问题清单

### 严重问题

- 无.

### 中等问题

- 无.

### 轻微问题

- 无需阻止交付的遗留项. 设计评审提出的 gzip 头信息和草稿/提交身份回执要求均已落实.

## 未验证项

- 评审未独立执行远端查询或上传; 远端操作依据执行者提交的真实回执, 下载内容另经独立本地复算.
- 评审未直接重算生产路径上的文件哈希; 生产不变性依据执行者前后核验回执及实现边界检查.
- 未进行浏览器视觉验收. 本次批准的成功标准是附件往返, 数据恢复, 静态导出和构建, 不涉及前端行为修改.
- Actions 身份, 匿名下载, 长期附件保留和正式发布器切换尚未验证, 不在本次 accept 范围内.

## 裁决理由

批准的试验步骤已经执行, 核心传输完整性可独立复核, 失败处理和既有目标保护通过测试, 构建与清理证据齐全. 未发现需要返工的实质问题, 因此接受本次实施. 该裁决只支持计划按本次试验范围收尾, 不表示生产迁移完成, 不授权推送, Pages 发布, 失败事务恢复或解除保护性暂停.
