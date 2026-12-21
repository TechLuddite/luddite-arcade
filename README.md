# Luddite Arcade

Playable browser showcase comparing **Opinionated AI (OAI)** on-demand CLI skill packs (`10` indexed skills, ~`5.5k` skill tokens) against **Traditional flat preloaded skills** (`49` preloaded skills, ~`73.4k` skill tokens) across `20` single-file HTML5 and Three.js arcade games (`40` playable builds) created in Game Vibes Studio during Round 5 (`R5`).

## Round 5 Summary (20 Games, 40 Turns)

- **Opinionated AI (OAI)**: `26,250,764` total tokens, `9,754.1s` build time, `500/500` total grade, `60.5` avg FPS, `0` runtime errors, `128` skill CLI calls, `17,328` total HTML lines.
- **Traditional Flat Skills**: `29,711,605` total tokens, `11,186.9s` build time, `499/500` total grade, `58.1` avg FPS, `0` runtime errors, `18,300` total HTML lines.
- **OAI vs Traditional Delta**: `-11.6%` fewer tokens (`-3,460,841`), `-12.8%` faster build time (`-1,432.8s`), `+1` quality point, `+2.4` avg FPS.

## Layout & Features

- **Side-by-Side Tall Rows**: Each game row places the **Opinionated AI** title screen and metrics on the left, the game description, Turn 1/2 prompts, and head-to-head A/B delta table in the center, and the **Traditional Skills** title screen and metrics on the right.
- **Unmodified Single-File Game Builds**: Every game build (`site/games/<slug>-oai/index.html` and `site/games/<slug>-stock/index.html`) is copied verbatim from its benchmark archive alongside shared `site/games/three.min.js`.
- **In-Browser Player (`site/play.html`)**: Click any title screen to play directly in the browser with keyboard or the HTML5 Gamepad API, switch between OAI and Traditional builds with one click, and toggle dark/light Omarchy theme palettes.

## Local Preview & Checks

```bash
python3 -B tools/build_arcade.py
node tools/capture_titles.mjs
python3 -B tools/check_arcade.py
python3 -m http.server -d site 8080
```
