#!/usr/bin/env python3
"""Seed an isolated AVIBE_HOME for the real-chat iOS build 100.1 walk."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18781)
    args = parser.parse_args()

    avibe_home = Path(os.environ["AVIBE_HOME"])
    (avibe_home / "config").mkdir(parents=True, exist_ok=True)
    (avibe_home / "state").mkdir(parents=True, exist_ok=True)

    config_payload = {
        "mode": "self_host",
        "setup_completed": True,
        "language": "en",
        "ui": {
            "setup_host": "127.0.0.1",
            "setup_port": args.port,
            "open_browser": False,
        },
    }
    (avibe_home / "config" / "config.json").write_text(
        json.dumps(config_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    from core.show_pages import ShowPageStore, show_page_dir
    from storage.db import create_sqlite_engine
    from storage.importer import ensure_sqlite_state
    from storage.models import agent_sessions, messages
    from storage.settings_service import upsert_scope

    ensure_sqlite_state()
    engine = create_sqlite_engine()

    base_ts = datetime.now(timezone.utc) - timedelta(minutes=5)
    t0 = base_ts.isoformat()
    t1 = (base_ts + timedelta(seconds=10)).isoformat()
    t2 = (base_ts + timedelta(seconds=20)).isoformat()
    t3 = (base_ts + timedelta(seconds=30)).isoformat()

    rich_agent_text = (
        "**行程确认**如下：\n\n"
        "- 明天上午，准备出发\n"
        "- 回程哪天？晚两天走\n\n"
        f"查看页面：[行程单](http://127.0.0.1:{args.port}/show/ses_walk_show/)"
    )
    # Single paragraph that wraps to 2 lines on 393 pt iPhone with `，` in the middle of line 2.
    twoline_agent_text = "我们明天上午出发去上海开会讨论新的产品计划进度安排，准备好了吗"

    try:
        with engine.begin() as conn:
            scope_id = upsert_scope(
                conn,
                platform="avibe",
                scope_type="project",
                native_id="walk_project",
                now=t0,
            )
            conn.execute(
                agent_sessions.insert().values(
                    id="ses_walk_100",
                    scope_id=scope_id,
                    agent_backend="vibey",
                    agent_variant="default",
                    session_anchor="anchor_ses_walk_100",
                    native_session_id="",
                    title="Walk Chat",
                    status="active",
                    metadata_json="{}",
                    created_at=t0,
                    updated_at=t3,
                    last_active_at=t3,
                )
            )
            conn.execute(
                agent_sessions.insert().values(
                    id="ses_walk_show",
                    scope_id=scope_id,
                    agent_backend="vibey",
                    agent_variant="default",
                    session_anchor="anchor_ses_walk_show",
                    native_session_id="",
                    title="Walk Show Page",
                    status="active",
                    metadata_json="{}",
                    created_at=t0,
                    updated_at=t0,
                    last_active_at=t0,
                )
            )
            conn.execute(
                messages.insert().values(
                    id="msg_walk_rich",
                    scope_id=scope_id,
                    session_id="ses_walk_100",
                    platform="avibe",
                    author="agent",
                    type="result",
                    source="agent",
                    content_text=rich_agent_text,
                    content_json="{}",
                    metadata_json="{}",
                    created_at=t1,
                    updated_at=t1,
                )
            )
            conn.execute(
                messages.insert().values(
                    id="msg_walk_twoline",
                    scope_id=scope_id,
                    session_id="ses_walk_100",
                    platform="avibe",
                    author="agent",
                    type="result",
                    source="agent",
                    content_text=twoline_agent_text,
                    content_json="{}",
                    metadata_json="{}",
                    created_at=t2,
                    updated_at=t2,
                )
            )
    finally:
        engine.dispose()

    # Seed static Show Page (pure index.html so it serves cleanly offline without Vite)
    page_dir = show_page_dir("ses_walk_show")
    page_dir.mkdir(parents=True, exist_ok=True)
    (page_dir / "index.html").write_text(
        "<!doctype html><html lang='zh-Hans'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Walk Show Page</title></head>"
        "<body style='font:16px -apple-system,sans-serif;padding:24px;'>"
        "<h1 id='show-title'>Walk Show Page</h1>"
        "<p>Show Page opened cleanly from chat link.</p>"
        "</body></html>\n",
        encoding="utf-8",
    )
    store = ShowPageStore()
    try:
        store.update_visibility("ses_walk_show", "private")
    finally:
        store.close()

    print(f"[seed] Seeded AVIBE_HOME={avibe_home} port={args.port}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
