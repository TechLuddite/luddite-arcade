#!/usr/bin/env python3
"""Self-contained CI validator for site/ assets, links, metadata, and hygiene."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

FORBIDDEN_PATTERNS = [
    re.compile(r"/home/[a-zA-Z0-9_-]+"),
    re.compile(r"opsvibe\.systems", re.IGNORECASE),
    re.compile(r"172\.20\.\d+\.\d+"),
    re.compile(r"\bnexus[12]\b", re.IGNORECASE),
    re.compile(r"Generated\x20with", re.IGNORECASE),
]


def main() -> None:
    games_json = SITE / "data" / "games.json"
    assert games_json.is_file() and games_json.stat().st_size > 0, "Missing site/data/games.json"
    data = json.loads(games_json.read_text(encoding="utf-8"))
    games = data.get("games", [])
    assert len(games) > 0, "games.json contains zero games"

    for required in (
        SITE / "index.html",
        SITE / "play.html",
        SITE / "favicon.svg",
        SITE / "assets" / "style.css",
        SITE / "games" / "three.min.js",
        ROOT / "LICENSE",
        ROOT / "THIRD_PARTY_LICENSES.md",
    ):
        assert required.is_file() and required.stat().st_size > 0, f"Missing {required}"

    index_html = (SITE / "index.html").read_text(encoding="utf-8")
    for rel in re.findall(r'(?:src|href)="([^"#?]+)', index_html):
        target = (SITE / rel).resolve()
        assert target.exists(), f"Broken link in index.html: {rel}"

    for g in games:
        slug = g["slug"]
        for arm in ("oai", "stock"):
            game_dir = SITE / "games" / f"{slug}-{arm}"
            idx = game_dir / "index.html"
            ico = game_dir / "icon.svg"
            jpg = SITE / "assets" / "titles" / f"{slug}-{arm}.jpg"
            assert idx.is_file() and idx.stat().st_size > 1000, f"Missing/empty {idx}"
            assert ico.is_file() and ico.stat().st_size > 20, f"Missing/empty {ico}"
            assert jpg.is_file() and jpg.stat().st_size > 2000, f"Missing/empty {jpg}"

    for check_file in [
        ROOT / "README.md",
        ROOT / "THIRD_PARTY_LICENSES.md",
        ROOT / ".github" / "workflows" / "pages.yml",
        ROOT / "tools" / "build_arcade.py",
        ROOT / "tools" / "capture_titles.mjs",
        ROOT / "tools" / "check_arcade.py",
        SITE / "index.html",
        SITE / "play.html",
        SITE / "assets" / "style.css",
        SITE / "data" / "games.json",
    ]:
        txt = check_file.read_text(encoding="utf-8")
        for pat in FORBIDDEN_PATTERNS:
            m = pat.search(txt)
            assert m is None, f"Forbidden string {m.group(0)!r} found in {check_file.relative_to(ROOT)}"

    print(f"OK: validated {len(games)} games ({len(games) * 2} builds + titles) cleanly.")


if __name__ == "__main__":
    main()
