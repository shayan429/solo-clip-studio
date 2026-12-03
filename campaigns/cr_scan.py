"""Find Content Rewards campaigns worth clipping for ONE YouTube Shorts channel (public API, no login).

    python campaigns/cr_scan.py                       # niche from config.toml, writes campaigns/scan_<date>.md
    python campaigns/cr_scan.py --niche "gta,grand theft auto" --min-left 1000 --platform youtube
    python campaigns/cr_scan.py --detail <campaign-id>   # one campaign: rules text, payouts, budget, reference count

Keeps only CPM campaigns that pay on your platform, are not paused, have money left, and match your niche words.
Skips pools by default (a pool splits a fixed sum between ALL clippers; small channels rarely earn there), gambling,
crypto, vape and adult brands. Ranks by: rate x budget left x (few creators so far) x verified organizer.
The scan is information only: joining a campaign is a separate step in the browser (see docs/CONTENT_REWARDS.md).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
API = "https://contentrewards.com/api/campaign/campaigns"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) solo-clip-studio/1.0"}
BANNED = re.compile(r"casino|gambl|\bbet\b|betting|poker|slots?\b|crypto|coin\b|memecoin|trading|forex|1win|stake\b|"
                    r"puffco|vape|nicotine|cbd|onlyfans|adult|nsfw", re.I)


def get(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read().decode())


def discover(max_pages: int = 80) -> list[dict]:
    out, cursor = [], None
    for _ in range(max_pages):
        q = {"sortBy": "trending", **({"cursor": cursor} if cursor else {})}
        d = get(f"{API}/discover?{urllib.parse.urlencode(q)}")
        out += d.get("data", [])
        cursor = (d.get("pagination") or {}).get("nextCursor")
        if not cursor or not d.get("data"):
            break
        time.sleep(0.4)
    return out


def payout(c: dict, platform: str) -> dict | None:
    for p in c.get("payouts", []) or []:
        if p.get("platform") == platform:
            return p
    return None


def config() -> dict:
    p = ROOT / "config.toml"
    return tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def detail(cid: str) -> None:
    d = get(f"{API}/{cid}").get("data", {})
    m, conf = d.get("metrics") or {}, d.get("configuration") or {}
    print(f"# {d.get('name')}  ({(d.get('organization') or {}).get('name')}, verified="
          f"{(d.get('organization') or {}).get('verified')})")
    print(f"status {d.get('status')} | type {d.get('type')} | launch {str(d.get('launchDate'))[:10]}")
    print(f"budget ${(conf.get('budget') or d.get('budgetCents') or 0) / 100:,.0f} | spent ${m.get('budgetSpentCents', 0) / 100:,.0f}"
          f" | creators {m.get('creatorCount')} | approved clips {m.get('approvedSubmissionCount')}")
    for p in conf.get("payoutModel") or []:
        print(f"  {p.get('platform')}: ${p.get('rate', 0) / 100:.2f}/1K, min ${p.get('minPayout', 0) / 100:.2f}, "
              f"max ${p.get('maxPayout', 0) / 100:.2f}")
    print(f"pre-approval {((conf.get('requirement') or {}).get('preApproval'))} | references "
          f"{(d.get('briefCounts') or {}).get('references')} (visible after joining)")
    print("\n" + (d.get("description") or "").strip())


def main() -> None:
    cfg = config().get("campaigns", {})
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", default=",".join(cfg.get("niche_words", ["gta", "grand theft auto"])))
    ap.add_argument("--platform", default=cfg.get("platform", "youtube"))
    ap.add_argument("--min-left", type=float, default=cfg.get("min_budget_left", 1000))
    ap.add_argument("--pools", action="store_true", default=cfg.get("allow_pools", False))
    ap.add_argument("--detail", default="")
    a = ap.parse_args()
    if a.detail:
        return detail(a.detail)
    words = [w.strip().lower() for w in a.niche.split(",") if w.strip()]
    rows = []
    for c in discover():
        text = f"{c.get('name', '')} {c.get('description') or ''}"
        if c.get("status") != "active" or BANNED.search(text) or not any(w in text.lower() for w in words):
            continue
        p = payout(c, a.platform)
        if not p or (p.get("payoutType") == "pool" and not a.pools):
            continue
        m = c.get("metrics") or {}
        left = (c.get("budgetCents", 0) - m.get("budgetSpentCents", 0)) / 100
        if left < a.min_left:
            continue
        rate = (p.get("rateCents") or 0) / 100
        creators = m.get("approvedSubmissionCount", 0) or 0
        verified = bool(c.get("organizationVerified"))
        score = rate * min(left, 20000) / 1000 / (1 + creators / 50) * (1.3 if verified else 1.0)
        rows.append({"id": c["id"], "name": c.get("name"), "org": c.get("organizationName"), "verified": verified,
                     "type": p.get("payoutType"), "rate": rate, "min": (p.get("minPayoutCents") or 0) / 100,
                     "left": round(left), "approved_clips": creators, "score": round(score, 2),
                     "app": bool(c.get("requiresApplication")),
                     "url": f"https://contentrewards.com/c/campaigns/{c['id']}"})
    rows.sort(key=lambda r: -r["score"])
    day = dt.date.today().isoformat()
    lines = [f"# Content Rewards scan {day} ({a.platform}, niche: {', '.join(words)})", "",
             "| # | Campaign | Org | $/1K | Min | Left | Clips so far | Verified | Apply | Link |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['name']} | {r['org']} | {r['rate']:.2f} | {r['min']:.2f} | ${r['left']:,} | "
                     f"{r['approved_clips']} | {'yes' if r['verified'] else 'no'} | {'yes' if r['app'] else 'no'} | {r['url']} |")
    out = ROOT / "campaigns" / f"scan_{day}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "campaigns" / f"scan_{day}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(lines[:14]))
    print(f"\n{len(rows)} campaigns -> {out}")


if __name__ == "__main__":
    main()
