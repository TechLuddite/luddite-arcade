#!/usr/bin/env python3
"""Build Luddite Arcade static site assets, game copies, metadata JSON, and index.html."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path

R5_START_ARCHIVE = "2026-12-20-144605-mech-volleyball-2099"
DEFAULT_ARCHIVES_DIR = Path.home() / "Games" / "luddite-stage-archives"
DEFAULT_IDEAS_FILE = Path.home() / "Projects" / "Private" / "luddite-stage" / "prompts" / "game-ideas.json"
ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"


def extract_meta_description(index_path: Path) -> str:
    head = index_path.read_text(encoding="utf-8", errors="replace")[:4096]
    m = re.search(
        r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)["\']',
        head,
        re.IGNORECASE,
    )
    return html.unescape(m.group(1)).strip() if m else ""


def summarize_prompt(t1_prompt: str, meta_oai: str, meta_stock: str) -> str:
    # Distill inspiration and core loop concisely without raw taglines/boilerplate.
    inspired = ""
    m_insp = re.search(r"inspired by ([^c]+?)\s+called\b", t1_prompt, re.IGNORECASE)
    if m_insp:
        inspired = f"Inspired by {m_insp.group(1).strip()}. "
    core = ""
    m_colon = re.search(r":\s*(.+?)(?:;\s*include|\.\s*$|$)", t1_prompt)
    if m_colon:
        core = m_colon.group(1).strip()
        core = re.sub(r",?\s*include full standard HTML5 Gamepad API.*$", "", core, flags=re.IGNORECASE).strip(" .;:")
        if core:
            core = core[0].upper() + core[1:] + "."
    tagline = meta_oai or meta_stock
    if core and inspired:
        return f"{inspired}{core}"
    if core and tagline:
        return f"{tagline.rstrip('.')}. {core}"
    if core:
        return core
    return tagline


def code_metrics(index_path: Path) -> dict[str, int | bool]:
    txt = index_path.read_text(encoding="utf-8", errors="replace")
    return {
        "needs_update_count": txt.count("needsUpdate"),
        "shadow_blur_count": txt.count("shadowBlur"),
        "has_audio": bool(re.search(r"AudioContext|webkitAudioContext", txt)),
        "has_gamepad": "getGamepads" in txt,
    }


def pct_delta(oai_val: float, stock_val: float) -> float:
    if stock_val <= 0:
        return 0.0
    return round(((oai_val - stock_val) / stock_val) * 100.0, 1)


def arm_payload(arm_name: str, arm_manifest: dict, index_path: Path) -> dict:
    tel = arm_manifest.get("telemetry", {})
    toks = tel.get("tokens", {})
    grades = arm_manifest.get("grades", {})
    pt = arm_manifest.get("playtest", {})
    cm = code_metrics(index_path)
    return {
        "arm": arm_name,
        "dir": f"games/{arm_manifest['_dir_slug']}",
        "index_lines": int(arm_manifest.get("index_lines", 0)),
        "grade": {
            "total": int(grades.get("total", 0)),
            "max": int(grades.get("max", 25)),
            "note": str(grades.get("note", "")),
        },
        "tokens": {
            "total": int(toks.get("total", 0)),
            "input": int(toks.get("input", 0)),
            "cached": int(toks.get("cached", 0)),
            "output": int(toks.get("output", 0)),
        },
        "duration_s": round(float(tel.get("total_duration_s", 0.0)), 1),
        "inference_calls": int(tel.get("inference_calls", 0)),
        "tool_calls": int(tel.get("tool_calls", 0)),
        "skill_cli_calls": int(tel.get("skill_cli_calls", 0)),
        "playtest": {
            "fps": round(float(pt.get("fps", 0.0)), 1),
            "cycles": int(pt.get("cycles", 0)),
            "has_error": bool(pt.get("has_error", False)),
        },
        **cm,
    }


def fmt_int(n: int | float) -> str:
    return f"{int(round(n)):,}"


def fmt_pct(v: float) -> str:
    sign = "+" if v > 0 else ""
    return f"{sign}{v:.1f}%"


def build_html(dataset: dict) -> str:
    s = dataset["summary"]
    games = dataset["games"]
    rows_html: list[str] = []

    for g in games:
        oai = g["oai"]
        stk = g["stock"]
        slug = g["slug"]
        title_esc = html.escape(g["title"])
        desc_esc = html.escape(g["description"])
        t1_esc = html.escape(g["t1_prompt"])
        t2_esc = html.escape(g["t2_prompt"])
        tok_delta = g["deltas"]["tokens_pct"]
        dur_delta = g["deltas"]["duration_pct"]
        tok_cls = "delta-good" if tok_delta < 0 else "delta-neutral"
        dur_cls = "delta-good" if dur_delta < 0 else "delta-neutral"
        line_delta = oai["index_lines"] - stk["index_lines"]
        line_delta_str = f"+{line_delta}" if line_delta > 0 else str(line_delta)

        row = f"""
      <article class="arcade-row" data-r5="{g['r5_index']}" data-tok-delta="{tok_delta}" data-title="{title_esc.lower()}" data-search="{html.escape((g['title'] + ' ' + g['description'] + ' ' + slug).lower())}">
        <section class="arm-col oai">
          <div class="arm-head">
            <span>OPINIONATED AI</span>
            <span class="arm-grade">{oai['grade']['total']}/{oai['grade']['max']}</span>
          </div>
          <a class="thumb-link" href="play.html?game={slug}&amp;arm=oai" aria-label="Play {title_esc} (Opinionated AI)">
            <img src="assets/titles/{slug}-oai.jpg" alt="{title_esc} Opinionated AI title screen">
            <span class="play-badge">PLAY OAI</span>
          </a>
          <div class="arm-foot">
            <div class="arm-metrics">
              <div class="arm-metric"><span>Tokens</span><strong>{fmt_int(oai['tokens']['total'])}</strong></div>
              <div class="arm-metric"><span>Build Time</span><strong>{oai['duration_s']:.1f}s</strong></div>
              <div class="arm-metric"><span>Lines / FPS</span><strong>{oai['index_lines']}L · {oai['playtest']['fps']:.1f}</strong></div>
            </div>
            <div class="arm-links">
              <span class="arm-note" title="{html.escape(oai['grade']['note'])}">CLI: {oai['skill_cli_calls']} · needsUpd: {oai['needs_update_count']} · blur: {oai['shadow_blur_count']}</span>
              <a class="btn-direct" href="games/{slug}-oai/index.html">Direct HTML</a>
            </div>
          </div>
        </section>

        <section class="info-col">
          <div class="game-title-row">
            <img class="game-icon" src="games/{slug}-oai/icon.svg" alt="" width="44" height="44">
            <div>
              <div class="game-kicker">ROUND 5 · GAME {g['r5_index']:02d} / {s['games_count']:02d}</div>
              <h2 class="game-title">{title_esc}</h2>
            </div>
          </div>
          <p class="game-desc">{desc_esc}</p>
          <table class="ab-table">
            <thead>
              <tr><th>Metric</th><th>OAI</th><th>Trad</th><th>Delta</th></tr>
            </thead>
            <tbody>
              <tr><td>Total Tokens</td><td>{fmt_int(oai['tokens']['total'])}</td><td>{fmt_int(stk['tokens']['total'])}</td><td class="{tok_cls}">{fmt_pct(tok_delta)}</td></tr>
              <tr><td>Build Duration</td><td>{oai['duration_s']:.1f}s</td><td>{stk['duration_s']:.1f}s</td><td class="{dur_cls}">{fmt_pct(dur_delta)}</td></tr>
              <tr><td>Lines of Code</td><td>{oai['index_lines']}</td><td>{stk['index_lines']}</td><td class="delta-neutral">{line_delta_str}</td></tr>
              <tr><td>Playtest FPS</td><td>{oai['playtest']['fps']:.1f}</td><td>{stk['playtest']['fps']:.1f}</td><td class="delta-neutral">{oai['playtest']['fps'] - stk['playtest']['fps']:+.1f}</td></tr>
              <tr><td>Grade (2 turns)</td><td>{oai['grade']['total']}/{oai['grade']['max']}</td><td>{stk['grade']['total']}/{stk['grade']['max']}</td><td class="delta-neutral">{oai['grade']['total'] - stk['grade']['total']:+d}</td></tr>
            </tbody>
          </table>
          <details class="prompts-box">
            <summary>Build Prompts (Turn 1 &amp; Turn 2)</summary>
            <p><strong>Turn 1:</strong> {t1_esc}</p>
            <p><strong>Turn 2:</strong> {t2_esc}</p>
          </details>
        </section>

        <section class="arm-col stock">
          <div class="arm-head">
            <span>TRADITIONAL SKILLS</span>
            <span class="arm-grade">{stk['grade']['total']}/{stk['grade']['max']}</span>
          </div>
          <a class="thumb-link" href="play.html?game={slug}&amp;arm=stock" aria-label="Play {title_esc} (Traditional Skills)">
            <img src="assets/titles/{slug}-stock.jpg" alt="{title_esc} Traditional Skills title screen">
            <span class="play-badge">PLAY TRADITIONAL</span>
          </a>
          <div class="arm-foot">
            <div class="arm-metrics">
              <div class="arm-metric"><span>Tokens</span><strong>{fmt_int(stk['tokens']['total'])}</strong></div>
              <div class="arm-metric"><span>Build Time</span><strong>{stk['duration_s']:.1f}s</strong></div>
              <div class="arm-metric"><span>Lines / FPS</span><strong>{stk['index_lines']}L · {stk['playtest']['fps']:.1f}</strong></div>
            </div>
            <div class="arm-links">
              <span class="arm-note" title="{html.escape(stk['grade']['note'])}">49 flat · needsUpd: {stk['needs_update_count']} · blur: {stk['shadow_blur_count']}</span>
              <a class="btn-direct" href="games/{slug}-stock/index.html">Direct HTML</a>
            </div>
          </div>
        </section>
      </article>"""
        rows_html.append(row)

    tok_save = fmt_pct(s["tokens_delta_pct"])
    dur_save = fmt_pct(s["duration_delta_pct"])

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Luddite Arcade · Round 5 A/B Showcase</title>
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<meta name="description" content="Playable browser arcade comparing Opinionated AI (OAI) vs Traditional flat skills across single-file HTML5 and Three.js games.">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
  <header class="site-header">
    <div class="container">
      <div class="hero-top">
        <div>
          <p class="brand-eyebrow">Game Vibes Studio · Round 5 Head-to-Head</p>
          <h1 class="site-title">LUDDITE ARCADE</h1>
          <p class="site-subtitle">Each game below was built from identical Turn 1 and Turn 2 prompts in two isolated harnesses: <strong>Opinionated AI (OAI)</strong> on the left using on-demand CLI skill packs (10 indexed skills, ~5.5k skill bytes) vs <strong>Traditional flat skills</strong> on the right (49 preloaded skills, ~73.4k skill tokens). Click either title screen to play directly in your browser with keyboard or Gamepad.</p>
        </div>
      </div>
      <div class="summary-strip">
        <div class="summary-card">
          <div class="label">Games Published</div>
          <div class="value">{s['games_count']} Pairs ({s['games_count'] * 2} Builds)</div>
          <div class="sub">{s['runtime_errors']} runtime errors across both arms</div>
        </div>
        <div class="summary-card">
          <div class="label">Total Tokens (OAI vs Trad)</div>
          <div class="value">{fmt_int(s['oai_tokens_total'])}</div>
          <div class="sub">{tok_save} vs {fmt_int(s['stock_tokens_total'])} Trad</div>
        </div>
        <div class="summary-card">
          <div class="label">Total Build Time</div>
          <div class="value">{s['oai_duration_s']:,.1f}s</div>
          <div class="sub">{dur_save} vs {s['stock_duration_s']:,.1f}s Trad</div>
        </div>
        <div class="summary-card">
          <div class="label">Quality Grades</div>
          <div class="value">{s['oai_grade_total']}/{s['grade_max_total']} vs {s['stock_grade_total']}/{s['grade_max_total']}</div>
          <div class="sub">Avg FPS: {s['oai_avg_fps']:.1f} OAI · {s['stock_avg_fps']:.1f} Trad</div>
        </div>
      </div>
    </div>
  </header>

  <nav class="toolbar" aria-label="Filter and sort games">
    <div class="container hero-top" style="align-items:center;">
      <div class="toolbar-group">
        <input type="search" id="search-box" placeholder="Search games, genres, mechanics…" aria-label="Search games">
        <select id="sort-select" aria-label="Sort games">
          <option value="r5">Sort: Round 5 Order (1 → {s['games_count']})</option>
          <option value="savings">Sort: Biggest OAI Token Savings</option>
          <option value="az">Sort: Title A → Z</option>
        </select>
      </div>
      <div class="toolbar-count" id="visible-count">Showing {s['games_count']} of {s['games_count']} games</div>
    </div>
  </nav>

  <main class="container">
    <section class="arcade-list" id="arcade-list">
{"".join(rows_html)}
    </section>
  </main>

  <footer class="site-footer">
    Luddite Arcade · Unmodified single-file HTML5 &amp; Three.js game builds from Round 5 · Supports Keyboard &amp; HTML5 Gamepad API
  </footer>

  <script>
  const list = document.getElementById("arcade-list");
  const rows = Array.from(list.querySelectorAll(".arcade-row"));
  const searchBox = document.getElementById("search-box");
  const sortSelect = document.getElementById("sort-select");
  const countEl = document.getElementById("visible-count");

  function applyFilterAndSort() {{
    const q = (searchBox.value || "").trim().toLowerCase();
    const mode = sortSelect.value;

    const sorted = rows.slice().sort((a, b) => {{
      if (mode === "savings") return parseFloat(a.dataset.tokDelta) - parseFloat(b.dataset.tokDelta);
      if (mode === "az") return a.dataset.title.localeCompare(b.dataset.title);
      return parseInt(a.dataset.r5, 10) - parseInt(b.dataset.r5, 10);
    }});

    let shown = 0;
    for (const row of sorted) {{
      const match = !q || row.dataset.search.includes(q);
      row.style.display = match ? "" : "none";
      if (match) shown++;
      list.appendChild(row);
    }}
    countEl.textContent = "Showing " + shown + " of " + rows.length + " games";
  }}

  searchBox.addEventListener("input", applyFilterAndSort);
  sortSelect.addEventListener("change", applyFilterAndSort);
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archives-dir", type=Path, default=DEFAULT_ARCHIVES_DIR)
    parser.add_argument("--ideas-file", type=Path, default=DEFAULT_IDEAS_FILE)
    args = parser.parse_args()

    ideas_data = json.loads(args.ideas_file.read_text(encoding="utf-8"))
    ideas_by_title = {item["title"].strip().lower(): item for item in ideas_data["ideas"]}

    archive_dirs = sorted(
        d for d in args.archives_dir.iterdir()
        if d.is_dir() and d.name >= R5_START_ARCHIVE
    )
    if not archive_dirs:
        raise SystemExit(f"No R5 archives found under {args.archives_dir}")

    games_dir = SITE_DIR / "games"
    games_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale per-game dirs (keep three.min.js intact)
    for child in games_dir.iterdir():
        if child.is_dir():
            shutil.rmtree(child)

    entries: list[dict] = []
    for idx, adir in enumerate(archive_dirs, start=1):
        manifest = json.loads((adir / "manifest.json").read_text(encoding="utf-8"))
        slug = manifest["slug"]
        title = manifest["run"]["project"]
        idea = ideas_by_title.get(title.strip().lower(), {})
        prompts = {p["turn"]: p["text"] for p in idea.get("prompts", [])}
        t1_prompt = prompts.get(1, "")
        t2_prompt = prompts.get(2, "")

        # Copy unmodified game files for both arms
        oai_src = adir / "arms" / "opinionated"
        stk_src = adir / "arms" / "stock"
        oai_dst = games_dir / f"{slug}-oai"
        stk_dst = games_dir / f"{slug}-stock"
        oai_dst.mkdir(parents=True, exist_ok=True)
        stk_dst.mkdir(parents=True, exist_ok=True)
        for fname in ("index.html", "icon.svg"):
            shutil.copy2(oai_src / fname, oai_dst / fname)
            shutil.copy2(stk_src / fname, stk_dst / fname)

        oai_manifest = dict(manifest["arms"]["opinionated"], _dir_slug=f"{slug}-oai")
        stk_manifest = dict(manifest["arms"]["stock"], _dir_slug=f"{slug}-stock")
        oai_data = arm_payload("oai", oai_manifest, oai_dst / "index.html")
        stk_data = arm_payload("stock", stk_manifest, stk_dst / "index.html")

        meta_oai = extract_meta_description(oai_dst / "index.html")
        meta_stock = extract_meta_description(stk_dst / "index.html")
        description = summarize_prompt(t1_prompt, meta_oai, meta_stock)

        entries.append({
            "r5_index": idx,
            "idea_id": idea.get("id"),
            "slug": slug,
            "title": title,
            "description": description,
            "tagline_oai": meta_oai,
            "tagline_stock": meta_stock,
            "t1_prompt": t1_prompt,
            "t2_prompt": t2_prompt,
            "oai": oai_data,
            "stock": stk_data,
            "deltas": {
                "tokens_pct": pct_delta(oai_data["tokens"]["total"], stk_data["tokens"]["total"]),
                "duration_pct": pct_delta(oai_data["duration_s"], stk_data["duration_s"]),
            },
        })

    n = len(entries)
    oai_tok_sum = sum(e["oai"]["tokens"]["total"] for e in entries)
    stk_tok_sum = sum(e["stock"]["tokens"]["total"] for e in entries)
    oai_dur_sum = round(sum(e["oai"]["duration_s"] for e in entries), 1)
    stk_dur_sum = round(sum(e["stock"]["duration_s"] for e in entries), 1)
    oai_grade_sum = sum(e["oai"]["grade"]["total"] for e in entries)
    stk_grade_sum = sum(e["stock"]["grade"]["total"] for e in entries)
    grade_max_sum = sum(e["oai"]["grade"]["max"] for e in entries)
    oai_avg_fps = round(sum(e["oai"]["playtest"]["fps"] for e in entries) / n, 1)
    stk_avg_fps = round(sum(e["stock"]["playtest"]["fps"] for e in entries) / n, 1)
    runtime_errors = sum(
        int(bool(e["oai"]["playtest"]["has_error"])) + int(bool(e["stock"]["playtest"]["has_error"]))
        for e in entries
    )

    dataset = {
        "round": "R5",
        "summary": {
            "games_count": n,
            "oai_tokens_total": oai_tok_sum,
            "stock_tokens_total": stk_tok_sum,
            "tokens_delta_pct": pct_delta(oai_tok_sum, stk_tok_sum),
            "oai_duration_s": oai_dur_sum,
            "stock_duration_s": stk_dur_sum,
            "duration_delta_pct": pct_delta(oai_dur_sum, stk_dur_sum),
            "oai_grade_total": oai_grade_sum,
            "stock_grade_total": stk_grade_sum,
            "grade_max_total": grade_max_sum,
            "oai_avg_fps": oai_avg_fps,
            "stock_avg_fps": stk_avg_fps,
            "runtime_errors": runtime_errors,
        },
        "games": entries,
    }

    (SITE_DIR / "data").mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "data" / "games.json").write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    (SITE_DIR / "index.html").write_text(build_html(dataset), encoding="utf-8")
    print(f"Built arcade: {n} games ({n * 2} playable builds), OAI tokens={oai_tok_sum:,} ({pct_delta(oai_tok_sum, stk_tok_sum):+.1f}%) vs Trad={stk_tok_sum:,}")


if __name__ == "__main__":
    main()
