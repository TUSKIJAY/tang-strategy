# Release 快照试验方案独立评审

- Review target: `docs/exec-plans/completed/2026-12-08-tang-strategy-release-snapshot-trial-plan.md`
- Review target revision: `v1-proposed-2026-12-08`
- Review type: design
- Reviewer ID: `/root/review_release_trial`
- Plan author ID: `/root`
- Independence declaration: attested
- Evidence method: 独立阅读方案, 启动合同, operating-modes, 验证配置, 现有 Pages 工作流, 导出脚本及数据库连接配置; 核对官方附件访问与 gzip 格式文档. 本评审上下文未参与被审版本的起草, 未执行远端变更或访问生产数据库.
- Verdict: approve
- Confidence: high

**审核对象**: `2026-12-08-tang-strategy-release-snapshot-trial-plan.md`

## 整体判断

**裁决**: approve

**置信度**: high

## 总体评价

方案适合作为有明确边界的可行性试验. 完整数据库和压缩附件分别绑定长度与 SHA-256, 恢复仅接受本地可信清单, 并在 SQLite 完整性, 外键及目标日期检查通过后创建新目标. 这些措施能把传输损坏, 输入漂移和误用附件转化为拒绝, 无需改变现有生产接受流程.

授权与证据边界清楚: 一次草稿 Release 往返和本地静态构建, 不包含生产切换或失败事务恢复. 方案明确保留原提交和生产状态, 并承认本机身份下载不等于自动构建身份验证. 现有 Pages 工作流仅由 `main` 推送或显式调度触发, 草稿试验不需要运行该工作流.

## 核验范围

- 数据完整性: 方案要求源文件前后哈希不变, 往返逐字节一致, 限制解压大小, 拒绝覆盖及清理失败临时文件. 源提交 `42d078ea18ce99560562157ddf047c66bb89259a` 与远端 Release target `7521714c7351114d196f0172ed42f12b3adb1e55` 职责不同, 不需要把未推送的大文件提交上传到 Git 历史.
- 本地不变性: `backend/scripts/export_static_reviews.py` 直接调用 `init_db()`, 后者会执行 schema 和迁移操作. `backend/app/settings.py` 在模块导入时读取 `TANG_DB_PATH`. 因此执行时须在启动 Python 进程前设置恢复副本的绝对路径; 原库只用于只读快照, 恢复哈希在导出前记录. 方案已经覆盖这一实质风险.
- 构建一致性: `.github/workflows/publish-static-reviews.yml` 使用 `--limit 250`, `--strategy-families v3,v4,v5` 和 `VITE_STATIC_REVIEWS=true` 的现有静态构建. 方案复用这些参数并检查最新双标的及历史 1m/5m 数据, 足以回答本次试验目标.
- 远端访问: 官方文档说明草稿列表仅向有 push 权限的身份返回, 附件 API 支持按 asset ID 下载. 因此本机认证下载能验证这条受限路径, 不能作为匿名访问或后续 Actions 凭据可用的证据. [Release API](https://docs.github.com/en/rest/releases/releases), [附件 API](https://docs.github.com/en/rest/releases/assets).
- 可行性: 当前约 100 MiB 的数据库低于每个 Release 附件必须小于 2 GiB 的限制. 仍须以实际压缩包长度和真实上传回执判断试验是否完成. [Release 附件限制](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases#storage-and-bandwidth-quotas).

## 问题清单

### 严重问题

- 无.

### 中等问题

- 无.

### 轻微问题

- **确定性压缩还应去掉文件名头信息.** 位置: 实现第 1 项和重复打包验证. 固定 gzip 时间戳后, 默认构造仍可能把输出文件对象的名称写进 gzip 头. 实现时显式使用空文件名与固定压缩级别, 在不同目录且临时文件名不同的两次打包之间比较附件哈希. 这是现有确定性要求的实现细节, 不要求新增设计轮次. [gzip 格式行为](https://docs.python.org/3.13/library/gzip.html#gzip.GzipFile).
- **回执补充草稿状态和两类提交身份.** 位置: 实现第 3 项及远端验证. 在上传完成和下载后查询并记录 `draft=true`, 仓库, target, Release ID 与 asset ID; 将本地 DB 来源提交和远端 target 分字段保存. 草稿附件仍可由有权限的身份修改, 因而应继续以本地可信清单和下载哈希为准, 不把资产名称或 ID 单独当作内容证明. [草稿与 target 行为](https://cli.github.com/manual/gh_release_create).

## 未验证项

- 工具尚未实现, 因此输入漂移检测, 无副作用只读打开, 解压上限, 路径拒绝, 原子安装与失败清理均须由实现测试和独立实施评审确认.
- 方案列出的生产 DB 字节数, 哈希及来源提交关系未在本次设计评审中重新计算; 执行者须记录固定源文件与来源提交的实际核验结果.
- 真实上传, 下载, 压缩率, 两次压缩一致性, 静态构建及目标数据可读性尚待执行. 本评审不是试验成功证明.
- Actions 身份下载, 正式快照可用性与生产发布器迁移不属于本次范围, 不得从本次草稿下载结果推断已通过.

## 裁决理由

未发现阻碍这一有限试验的设计缺陷. 两项轻微意见可在已列明的实现与验收步骤中解决, 不改变目标, 授权范围或生产合同. 因此裁决为 approve. 本评审不激活或执行计划; 生命周期与直接索引由协调者按现有用户指令统一处理, 实际实施结果仍需独立评审.
