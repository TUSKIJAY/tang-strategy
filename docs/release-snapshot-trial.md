# Releases 数据库快照试验

本工具验证完整 SQLite 经压缩、Release 附件传输和恢复后能否继续供现有网页导出使用。它是显式调用的试验工具，不改变默认数据库来源或每日发布器。

## 使用方式

在仓库根目录使用既有项目 Python 环境。先确认生产发布器空闲、数据库没有 WAL/journal 边车文件，并从已接受的事务取得数据库 SHA-256 和来源提交。

```sh
<project-python> scripts/tang_db_snapshot.py pack \
  --source <accepted-database.db> \
  --output <new-package-directory> \
  --trade-date <YYYY-MM-DD> \
  --source-commit <40-character-commit-sha> \
  --expected-sha256 <64-character-database-sha256>
```

输出为 `snapshot.json` 和以完整 DB 哈希命名的 `.db.gz`。清单固定仓库为 `TUSKIJAY/tang-strategy`，标签以 `db-trial-` 开头。gzip 不包含文件名，mtime 为零；清单同时校验压缩前后长度和哈希。

真实试验通过 `gh release create` 的 `--draft --prerelease --latest=false` 创建草稿，显式指定已经存在于远端的 target 提交。数据库来源提交可能尚未推送；它与 Release 的远端 target 必须分别记录，不能声称 target 本身包含这份 DB。上传不得使用覆盖已有附件的选项。

查询 Release 后记录 `draft=true`、release ID、asset ID 和长度，再按 asset ID 下载附件到新的目录。草稿下载需要有权限的身份。本机身份成功不证明 GitHub Actions 身份或匿名下载已经通过。

```sh
<project-python> scripts/tang_db_snapshot.py restore \
  --manifest <trusted-local-snapshot.json> \
  --archive <downloaded-archive.db.gz> \
  --target <new-restored-database.db>
```

必须使用本地可信清单作为信任锚。远端清单可用于逐字节对照，但不能仅凭“清单和 DB 一起下载成功”认定内容可信。恢复会检查 SQLite 完整性、外键和目标 SPY/QQQ extended-session 日期，校验通过后原子创建目标；既有文件不会被覆盖。

导出前记录恢复文件哈希，然后在启动 Python **之前**设置 `TANG_DB_PATH` 为恢复副本的绝对路径。导出脚本会调用数据库初始化，所以不得把生产文件传给试验导出。

```sh
TANG_DB_PATH=<restored-database-absolute-path> PYTHONPATH=backend \
  <project-python> backend/scripts/export_static_reviews.py \
  --output frontend/public/reviews --limit 250 --strategy-families v3,v4,v5
VITE_STATIC_REVIEWS=true npm --prefix frontend run build:static-reviews
```

`--limit 250` 指 market-day 条目，双标的通常对应 125 个日期。本次源 DB 保留各 145 个日期；导出窗口之外的数据仍保留在完整快照中。

## 验证命令

```sh
<project-python> -m unittest scripts.tests.test_db_snapshot
```

真实试验结果见本计划目录的验收 JSON。数据库和大附件只留在 Release 草稿，临时恢复 DB 与网站产物在试验结束后清理；Git 只记录工具、测试、说明和文本证据。

## 正式切换还需要完成的修改

1. **仓库与构建**：新增受版本控制的快照清单，以固定 release/asset 身份和双重 SHA-256 获取 DB；在导出前恢复并验证。停止跟踪运行 DB，保留本地运行路径。更新开发、CI 和本地验收启动入口，避免干净检出没有 DB。
2. **每日发布器**：`transaction.py` 的路径集合改为快照清单及实际变化的交易内容；保留 DB 的接受哈希和漂移检查。`production.py` 在 Git 提交前完成上传与下载回验，失败恢复能识别上传已完成但 Git 提交尚未完成的情况。历史 v1/v2 事务保持可读，不能默默改变其含义。
3. **版本关联**：`write-build-provenance.py` 除代码提交外记录快照清单和数据库哈希。`local_acceptance.py` 当前从 `git archive` 获取 DB，需要改为取对应清单的已验证快照。调整相应验收和 runner 的代码授权绑定。
4. **12 月 7 日失败恢复**：备份并保全原失败记录与原提交；确保远端仍在预期父提交；在独立候选分支生成新的迁移和数据提交，不能让含超大 DB 的未推送提交进入新提交的祖先链；明确记录原事务被哪笔迁移事务取代。完成真实构建和页面验收后，才恢复交付与熔断状态。
5. **身份与保留**：正式快照须通过将实际使用的构建身份验证下载权限。草稿不是长期生产状态；正式附件的可访问性、可重复下载、重试行为和保留策略均要成为发布合同。任何清理都不能删除仍被已发布提交引用的快照。

这五项属于后续生产迁移，不属于本次草稿往返成功的声明。应继续保留当前保护性暂停，直到生产迁移和恢复通过验收。
