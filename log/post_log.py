"""One-person post log: every Short you publish, its campaign submit, and its view checks. Plain files, no server.

    python log/post_log.py add --title "..." --url https://youtube.com/shorts/ID --source "streamer / VOD / time" \
        [--campaign "Some GTA 6 Clipping Campaign"]          # also prints the Content Rewards submit deadline
    python log/post_log.py submitted <post_id> --cr-id <submission id>      # after the Content Rewards submit
    python log/post_log.py views <post_id> --views 12345 [--likes 300]      # 24 h / 72 h / 7 d checks
    python log/post_log.py list [--days 2]                                  # what went out recently
    python log/post_log.py due                                              # posts still waiting for a submit or a check

Data: data/posts.jsonl (one JSON per line) + data/STATUS.md (rebuilt after every change). data/ is git-ignored.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DATA = Path(__file__).resolve().parents[1] / "data"
LOG = DATA / "posts.jsonl"


def now() -> dt.datetime:
    return dt.datetime.now().astimezone().replace(microsecond=0)


def load() -> list[dict]:
    if not LOG.exists():
        return []
    return [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]


def save(rows: list[dict]) -> None:
    DATA.mkdir(exist_ok=True)
    LOG.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    status(rows)


def status(rows: list[dict]) -> None:
    lines = ["# Post status", "", f"Updated {now():%Y-%m-%d %H:%M}", "",
             "| Posted | Title | Campaign | CR submitted | Views (last check) | Link |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: r["posted_at"], reverse=True)[:60]:
        last = r["checks"][-1] if r.get("checks") else None
        sub = r.get("submitted_at", "")[:16] if r.get("campaign") else "n/a"
        lines.append(f"| {r['posted_at'][:16]} | {r['title']} | {r.get('campaign') or '-'} | {sub or 'NO'} | "
                     f"{last['views'] if last else '-'} | {r['url']} |")
    (DATA / "STATUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def find(rows: list[dict], pid: str) -> dict:
    hit = [r for r in rows if r["id"] == pid or r["id"].endswith(pid)]
    if len(hit) != 1:
        raise SystemExit(f"post id {pid!r}: {len(hit)} matches")
    return hit[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("add")
    a.add_argument("--title", required=True)
    a.add_argument("--url", required=True)
    a.add_argument("--source", default="")
    a.add_argument("--campaign", default="")
    a.add_argument("--notes", default="")
    a.add_argument("--posted-at", default="")
    s = sp.add_parser("submitted")
    s.add_argument("post_id")
    s.add_argument("--cr-id", default="")
    v = sp.add_parser("views")
    v.add_argument("post_id")
    v.add_argument("--views", type=int, required=True)
    v.add_argument("--likes", type=int, default=None)
    l = sp.add_parser("list")
    l.add_argument("--days", type=float, default=2)
    sp.add_parser("due")
    args = ap.parse_args()
    rows = load()

    if args.cmd == "add":
        t = dt.datetime.fromisoformat(args.posted_at).astimezone() if args.posted_at else now()
        vid = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{6,})", args.url)
        pid = f"{t:%Y%m%d-%H%M}-{vid.group(1) if vid else len(rows)}"
        rows.append({"id": pid, "posted_at": t.isoformat(), "title": args.title, "url": args.url, "source": args.source,
                     "campaign": args.campaign, "notes": args.notes, "submitted_at": "", "cr_id": "", "checks": []})
        save(rows)
        print(f"logged {pid}")
        if args.campaign:
            print(f"SUBMIT ON CONTENT REWARDS BEFORE {(t + dt.timedelta(minutes=30)):%H:%M} (30-minute window)")
    elif args.cmd == "submitted":
        r = find(rows, args.post_id)
        r["submitted_at"], r["cr_id"] = now().isoformat(), args.cr_id
        save(rows)
        print(f"submitted {r['id']}")
    elif args.cmd == "views":
        r = find(rows, args.post_id)
        r["checks"].append({"at": now().isoformat(), "views": args.views, "likes": args.likes})
        save(rows)
        print(f"{r['id']}: {args.views} views")
    elif args.cmd == "list":
        since = now() - dt.timedelta(days=args.days)
        for r in rows:
            if dt.datetime.fromisoformat(r["posted_at"]) >= since:
                print(f"{r['posted_at'][:16]}  {r['title']}  {r['url']}  {r.get('campaign') or ''}")
    elif args.cmd == "due":
        for r in rows:
            age_h = (now() - dt.datetime.fromisoformat(r["posted_at"])).total_seconds() / 3600
            if r.get("campaign") and not r.get("submitted_at") and age_h * 60 <= 30:
                print(f"SUBMIT NOW  {r['id']}  {r['url']}  ({30 - int(age_h * 60)} min left)")
            for need in (24, 72, 168):
                if age_h >= need and len(r.get("checks", [])) < [24, 72, 168].index(need) + 1:
                    print(f"VIEWS {need}h  {r['id']}  {r['url']}")
                    break


if __name__ == "__main__":
    main()
