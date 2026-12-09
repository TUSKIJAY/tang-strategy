# MCP 既定交易窗口恢复方案独立评审

- Review target: `docs/exec-plans/proposed/2026-12-09-tang-strategy-mcp-session-window-recovery-plan.md`
- Review target revision: `v1-proposed-2026-12-09`
- Review type: design
- Reviewer ID: `/root/review_git_transport`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立阅读应用启动合同、operating-modes、方案、ibkr_mcp.py 的全行验证/窗口筛选/RTH/跨粒度/原始包校验和现有测试；基线为 08409791e50500d26de72a4bbbc932e2d91d484c。本评审未起草方案，未改实现，未执行导入、联网或变更生产。
- Verdict: approve
- Confidence: high

**审核对象**：`2026-12-09-tang-strategy-mcp-session-window-recovery-plan.md`，revision `v1-proposed-2026-12-09`。

## 整体判断

**裁决**：approve。**置信度**：high。

## 总体评价

方案恢复了现有 `session_window` 已声明的纽约时间 `[04:00, 20:00)` 范围。当前 `_rows` 已在排除其他日期前检查全部行的时间对齐、全局严格顺序及 OHLCV；允许额外有效夜盘行通过同样验证后被计数排除，与现有跨日期筛选一致。原始响应及哈希不变，窗内数据仍接受原有质量检查，因此没有降低数据质量要求。

实施须保持四个边界：04:00 包含、20:00 排除；被排除行同样拒绝非法数值、重复及乱序；每个标的与粒度的保留数加排除数可对应原始行数；RTH 缺口、原生 5m 不一致和不能解释的零成交量差异继续失败。计划中的测试和隔离候选 DB 验证已覆盖这些要求。

## 问题清单

### 严重问题

- 无。

### 中等问题

- 无。

### 轻微问题

- “Observed blocker” 将当前失败概括为 TradingView readiness 失败。协调者提供的最终状态是 readiness 第三次成功，而实际 pair fetch 随后 TLS 失败。生命周期更新时宜修正表述，避免把预检成功误认为实际取数成功；不影响本设计裁决。

## 未验证项

- 尚无本次实现验收。必须使用实际 helper 验证未经修改的四响应包，并完成计划规定的负例、完整后端检查和隔离数据库接受验证；协调者提供的 960/192、390/78 及比较通过记录不是本评审重新执行的结果。
- 生产 run、lease、circuit、远端与 Pages 状态未由本评审重新核验。正式执行前需按计划复查，保留来源绑定、候选 DB、历史完整性、Release、Pages、截图及 Discord 顺序回读门槛。

## 裁决理由

额外时段的有效数据可以被显式范围选择排除，但不能绕过源数据验证，也不能补齐或改写窗内价格。方案对此及后续完整发布验证均有明确约束，支持按已有用户授权进入实施；本设计批准不等同于实现验收或补发成功。
