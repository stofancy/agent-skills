---
name: zcode-session-rename
description: 重命名当前 ZCode 会话标题。用户说“重命名此会话”“改一下会话标题”“标题不对/换个标题”“rename this session”时使用。适用于 Linux 上的 ZCode 3.16.3，直接修改本地 SQLite 会话索引。
metadata:
  verifiedAt: "2026-10-23"
  note: "在 ZCode 3.16.3 / Linux 上验证：session 表位于 ~/.zcode/cli/db/db.sqlite，title_source 支持 custom。"
---

# 重命名 ZCode 会话标题

## 修改标题

适用于 Linux 上的 ZCode 3.16.3。脚本直接修改本地 SQLite 数据库，先确认版本和目标会话。使用其他版本时先核对表结构。以下命令在技能目录执行。

```bash
python3 rename_session.py --show
python3 rename_session.py --list
```

脚本从父进程寻找当前会话 ID。找不到时用 `--list` 查看当前工作目录的交互会话。若无法确定目标，先问用户。核对 ID 和旧标题后，将示例中的 `SESSION_ID` 替换为实际 ID。

```bash
python3 rename_session.py --session-id "$SESSION_ID" --dry-run "新标题"
python3 rename_session.py --session-id "$SESSION_ID" "新标题"
python3 rename_session.py --session-id "$SESSION_ID" --show
```

## 实现事实

- 数据库：`~/.zcode/cli/db/db.sqlite`（由 `ZCODE_DATA_BASE_DIR` 推导）
- 表：`session`
- 关键列：`id`、`title`、`title_source`、`directory`、`task_type`、`time_updated`、`time_title_updated`
- 更新语句：

```sql
UPDATE session
SET title = ?, title_source = 'custom',
    time_title_updated = ?, time_updated = ?
WHERE id = ?;
```

`title_source` 取值：`default` / `first_input` / `generated` / `custom`。必须设为 `custom`，否则下一次自动提取会覆盖标题。

## 注意事项

1. 只改主会话（`session_...`），不要改 `sess_subagent_...`。
2. 数据库是 WAL 模式，脚本已设置 `timeout=8`；仍可能遇到短暂锁，重试一次即可。
3. 改完后界面若仍显示旧标题，切换会话或刷新会话列表；数据已经落库。
4. 脚本会打印旧标题，便于回滚。
5. 不要运行 `zcode --help` 探测命令：`/usr/bin/zcode` 是 Electron 客户端启动器，会拉起 GUI，不是 CLI 帮助。
