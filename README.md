# Luddite Arcade

Playable browser showcase comparing **Opinionated AI (OAI)** on-demand CLI skill packs against **Traditional flat preloaded skills** across single-file HTML5 and Three.js arcade games built in Game Vibes Studio during Round 5.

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
