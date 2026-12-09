# MCP 既定交易窗口恢复实施评审

- Review target: `docs/exec-plans/active/2026-12-09-tang-strategy-mcp-session-window-recovery-plan.md`
- Review target revision: `v1-proposed-2026-12-09`
- Review type: implementation
- Reviewer ID: `/root/review_git_transport`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立检查三文件差异，复跑完整后端 102 项测试，使用实际四响应包验证 parser/payload、原始哈希和行数对应，补测 16 个同日窗外非法行；审阅协调者的隔离候选验收脚本及回执。本评审未参与实现、未执行生产导入、未联网或变更生产。
- Verdict: accept
- Confidence: high

**审核对象**：上述方案的部署前实现，提交 `e330927ba94937d080051465ec8bcb971a029864`。以下 SHA-256 在测试前后相同。

| 文件 | SHA-256 |
| --- | --- |
| `backend/app/services/ibkr_mcp.py` | `668206b7e120711d0e507f2e263d948e43f007a41e0f420126da4203e00b38c0` |
| `backend/tests/test_ibkr_mcp.py` | `6803a9eae6ae2edac390625890c8da1ab198c2cc52204d4ac6852ef8b3988b80` |
| `docs/ibkr-mcp-manual-recovery.md` | `2a85ca87328df9533bb826c1cc06edcfd503ce38502c3e207202645601a48fef` |

## 整体判断

**裁决**：accept。**置信度**：high。没有部署前阻断项；可进入已批准方案的部署与实际补发验证阶段。

## 总体评价

实现只将通过原验证的目标日窗外行计数排除，并把每个标的、每种粒度的排除总数加入现有 MCP diagnostics。全行数值、OHLC、时间对齐和严格顺序检查仍发生在筛选前；04:00 包含，20:00 排除。RTH、原生 5m 比较、零成交量处理、VWAP、原始包身份和下游接受路径没有修改。

## 已验证项

- **完整测试**：以 `/Users/neowang/Code/tang-strategy-github/backend/.venv/bin/python`，在工作树 backend 目录运行 `-m unittest discover -s tests -p 'test_*.py'`，显式绑定隔离 DB，102/102 通过，耗时 56.772 秒。新增测试覆盖窗口边界、原始字节不变、排除计数、非法数值/时间/顺序、RTH 缺口及原生 5m 不一致。另对双标的、双粒度、同日开盘前及 20:00 行的负成交量与非法 OHLC 做 16 个独立负例，全部拒绝。
- **真实包复验**：独立调用实际 `load_package` 和 `build_payload`，manifest SHA-256 为 `242bf211d4e97893f73262c097217fd1013818c03aebec9b421ad52f82f3e3c2`；前后所有包文件哈希一致。双标的各保留 960/192 行，RTH 为 390/78。SPY 1m/5m 原始行数分别为 1651/331、排除 691/139；QQQ 分别为 1646/330、排除 686/138。四组原始数均等于保留数加排除数。
- **真实质量诊断**：两标的 `positive_volume_comparison` 都保留 `warn`，来自既有允许并披露的全零 5m 桶；SPY 为 17:20、17:50，QQQ 为 05:25、06:20。不能解释的差异仍拒绝，原生价格没有被重算覆盖。本结论不把这些诊断表述为全部无警告。
- **候选数据库证据**：审阅 `verify-mcp-candidate.py` 和 `mcp-candidate-acceptance.json`。脚本在临时 DB 调用实际 `accept_package`，逐日比较 290 个历史 market-day 摘要，验证两个新日期条目、SQLite integrity/FK、July 17 SPY 868/192 行以及新日期各 960/192 行组装；末尾核对生产 DB 和原始包未变后才写成功回执。回执 SHA-256 为 `347ab5749f1dee19ffd6a873c1ddcb60729027b21a373a874e43cfae51e4d7af`，记录生产 DB 为 `fbc4e1ed518ddd59c5c4794a45c676009c7fc374ca54f488d8f29b727e18dd6a`。此项为独立审阅协调者的执行证据，未由评审再次导入。
- **差异检查**：产品提交 `git diff HEAD^ HEAD --check` 通过；三文件外没有产品代码变更。

## 问题清单

### 严重问题

- 无。

### 中等问题

- 无。

### 轻微问题

- 无。本次设计评审指出的 TradingView readiness 与实际 pair fetch 区分已在 Active 方案修正。

## 未验证项

- 本评审未执行部署、远端推送、Release、Pages 或 Discord 交付，未重新探测生产 lease、circuit、cron 和远端状态。执行者仍须按方案核验当前状态及发布完整链路；本结论不能替代生产成功回执。
- 协调者报告治理单测 14 项通过；本评审没有重复该组检查，也未运行未受本次修改影响的前端测试。

## 裁决理由

实际实现符合已批准范围，全部源行验证和窗内质量门槛保留；独立测试、真实包核验及隔离候选证据互相一致。因此接受此提交进入部署验证，计划在实际补发成功前继续保持 Active。
