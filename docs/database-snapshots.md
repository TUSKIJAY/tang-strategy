# 数据库快照

Git 保存 `data/sqlite/snapshot.json`。完整 SQLite 数据库存放在同一仓库的 GitHub Releases，运行时仍使用 `data/sqlite/tang_strategy_live_extended.db`。该运行文件被 Git 忽略，不通过 Git/LFS 推送。

## 首次运行与更新

在仓库根目录，使用项目现有 Python 环境执行：

```bash
backend/.venv/bin/python scripts/tang_db_release.py fetch
backend/.venv/bin/python scripts/tang_db_release.py verify
```

需要已授权的 `gh` 身份；GitHub Actions 使用已有的 `github.token`。下载器只访问固定仓库、清单指定的 Release/asset ID，核对版本、附件状态、长度和两层 SHA-256，并验证 SQLite 完整性、外键及 SPY/QQQ 日期。目标文件不存在时才安装；已有文件只在与清单完全一致时复用。

拉取新代码后，如果本地 DB 与新清单不同，先确认是否有尚未发布的本地数据。不要覆盖未知 DB；把确认需要保留的旧文件移到仓库外，再执行 fetch。自动发布器在快进前后进行相同的哈希核对，只替换已知旧版本缓存。默认后端启动拒绝缺失数据库、缺失清单、符号链接和校验失败，不会创建空的正式数据库。显式指定的测试/候选数据库仍可受控创建。

## 每日发布

生产发布器在 pair 接受与本地校验后自动运行 helper，进入 `snapshot_ready`，随后仅提交快照清单及变更的规范化交易内容。DB 的前后哈希、来源回执、Git 父提交和顺序交付检查继续执行。

授权手动发布时，使用实际已接受 DB 哈希和已存在的基线 Git 提交，先输出到新临时清单：

```bash
backend/.venv/bin/python scripts/tang_db_release.py publish \
  --source data/sqlite/tang_strategy_live_extended.db \
  --trade-date <YYYY-MM-DD> --base-commit <40-character-parent-sha> \
  --expected-sha256 <accepted-db-sha256> --output <new-temporary-manifest>
```

只有 helper 成功后才能把该清单安装为 `data/sqlite/snapshot.json`，运行 verify，再按 daily runbook 提交和推送。文件名与 Release 标签包含完整 DB 哈希；先上传草稿、真实下载回验，再发布为非 latest Release。重试会核验并复用同一附件，禁止 clobber。不要删除仍被 Git 清单引用的 Releases。

Pages 和 PR 后端检查都从 Git 中的清单恢复数据库。构建来源 schema v2 同时绑定代码提交、清单 SHA-256 和 DB SHA-256；发布器逐一核对后才交付。schema v1 仅供旧事务兼容。

若接入前的失败提交含超限 DB，不可直接叠加删除提交再推送；历史中的超限对象仍会被拒绝。使用已审核的迁移流程，从远端可接受的父提交建立代码迁移 A 和数据提交 B，保留原提交、事务及回执，严禁强推 main。
