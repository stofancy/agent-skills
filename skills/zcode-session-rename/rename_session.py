#!/usr/bin/env python3
"""Rename the current ZCode session title in the local tasks index DB."""

import argparse
import os
import re
import sqlite3
import sys
import time

DATA_BASE = os.environ.get("ZCODE_DATA_BASE_DIR", os.path.expanduser("~"))
DB_DEFAULT = os.path.join(DATA_BASE, ".zcode", "cli", "db", "db.sqlite")


def session_from_ancestry():
    """The Bash tool wrapper's command line embeds .../bash-startup/session_<id>/."""
    pid = os.getppid()
    for _ in range(10):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as fh:
                cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "ignore")
        except OSError:
            return None
        match = re.search(r"session_([0-9a-f]{32})", cmd)
        if match:
            return "session_" + match.group(1)
        try:
            with open(f"/proc/{pid}/stat") as fh:
                pid = int(fh.read().rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            return None
        if pid <= 1:
            return None
    return None


def recent_interactive(con, limit=5):
    return con.execute(
        "SELECT id, title, directory, time_updated FROM session "
        "WHERE directory = ? AND task_type = 'interactive' AND id LIKE 'session_%' "
        "ORDER BY time_updated DESC LIMIT ?",
        (os.getcwd(), limit),
    ).fetchall()


def main():
    parser = argparse.ArgumentParser(description="Rename the current ZCode session title")
    parser.add_argument("title", nargs="?", help="new title")
    parser.add_argument("--session-id", help="explicit session id")
    parser.add_argument("--db", default=DB_DEFAULT)
    parser.add_argument("--show", action="store_true", help="show current session, do not update")
    parser.add_argument("--list", action="store_true", help="list recent interactive sessions")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not os.path.exists(args.db):
        sys.exit(f"db not found: {args.db}")

    con = sqlite3.connect(args.db, timeout=8)
    con.row_factory = sqlite3.Row

    if args.list:
        rows = recent_interactive(con)
        if not rows:
            sys.exit(f"no interactive session for {os.getcwd()}")
        for row in rows:
            print(f"{row['id']}\t{row['title']}\t{row['directory']}")
        return

    sid = args.session_id or session_from_ancestry()
    if not sid:
        sys.exit("cannot detect current session; use --list and pass --session-id")

    row = con.execute(
        "SELECT id, title, title_source, directory, task_type FROM session WHERE id = ?",
        (sid,),
    ).fetchone()
    if row is None:
        sys.exit(f"session not found: {sid}")
    if row["id"].startswith("sess_subagent_"):
        sys.exit("refusing to rename a subagent session")

    print(f"session: {row['id']} ({row['directory']})")
    print(f"before : {row['title']} [{row['title_source']}]")

    if args.show:
        return
    if not args.title:
        sys.exit("no new title; pass it as the first argument")

    if args.dry_run:
        print(f"after  : {args.title} [custom] (dry-run, not written)")
        return

    now = int(time.time() * 1000)
    con.execute(
        "UPDATE session SET title = ?, title_source = 'custom', "
        "time_title_updated = ?, time_updated = ? WHERE id = ?",
        (args.title, now, now, sid),
    )
    con.commit()
    print(f"after  : {args.title} [custom]")
    con.close()


if __name__ == "__main__":
    main()
