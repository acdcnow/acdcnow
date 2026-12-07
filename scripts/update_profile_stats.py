#!/usr/bin/env python3
"""Refresh stats/stats.json, which feeds the live badges in README.md.

Runs unauthenticated locally or with GITHUB_TOKEN in GitHub Actions.
The file is only rewritten when a value actually changed, so scheduled
runs do not create empty commits.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "acdcnow")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
OUT = Path(__file__).resolve().parent.parent / "stats" / "stats.json"


def api(path: str, **params):
    url = f"https://api.github.com{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{USER}-profile-stats",
        },
    )
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def search_count(query: str) -> int:
    return api("/search/issues", q=query, per_page=1)["total_count"]


def collect() -> dict:
    user = api(f"/users/{USER}")
    repos = api(f"/users/{USER}/repos", per_page=100, type="owner")
    repos = [r for r in repos if not r["archived"]]
    return {
        "schemaVersion": 1,
        "total_stars": sum(r["stargazers_count"] for r in repos),
        "total_forks": sum(r["forks_count"] for r in repos),
        "followers": user["followers"],
        "public_repos": user["public_repos"],
        "open_issues": search_count(f"user:{USER} is:issue is:open"),
        "prs_authored": search_count(f"author:{USER} is:pr"),
        "prs_merged": search_count(f"author:{USER} is:pr is:merged"),
        "issues_authored": search_count(f"author:{USER} is:issue"),
    }


def main() -> int:
    stats = collect()
    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            previous = {}
    if all(previous.get(key) == value for key, value in stats.items()):
        print("Stats unchanged:", stats)
        return 0
    stats["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print("Stats updated:", stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
