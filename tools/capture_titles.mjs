#!/usr/bin/env node
/**
 * Serve site/ locally, launch headless Chromium via CDP, verify every game loads
 * cleanly without runtime or 404 errors, and capture 1280x720 title screen JPEGs.
 */
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const SITE_DIR = path.join(ROOT, "site");
const GAMES_JSON = path.join(SITE_DIR, "data", "games.json");
const TITLES_DIR = path.join(SITE_DIR, "assets", "titles");
const CHROMIUM_BIN = "/usr/bin/chromium";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".jpg": "image/jpeg",
  ".png": "image/png",
};

const TOKYO_PALETTE = {
  mode: "dark",
  background: "#1a1b26", foreground: "#c0caf5", accent: "#7aa2f7", muted: "#414868",
  red: "#f7768e", green: "#9ece6a", yellow: "#e0af68", blue: "#7aa2f7",
  magenta: "#bb9af7", cyan: "#7dcfff", orange: "#ff9e64",
};

function parseArgs(argv) {
  const out = { previewIndex: "", slugFilter: "" };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--screenshot-index" && argv[i + 1]) out.previewIndex = argv[++i];
    else if (argv[i] === "--slug" && argv[i + 1]) out.slugFilter = argv[++i];
  }
  return out;
}

function startStaticServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const reqPath = decodeURIComponent((req.url || "/").split("?")[0]);
      const rel = reqPath === "/" ? "index.html" : reqPath.replace(/^\/+/, "");
      const abs = path.resolve(SITE_DIR, rel);
      if (!abs.startsWith(SITE_DIR + path.sep) && abs !== SITE_DIR) {
        res.writeHead(403);
        res.end("Forbidden");
        return;
      }
      if (rel === "favicon.ico") {
        res.writeHead(204);
        res.end();
        return;
      }
      if (!fs.existsSync(abs) || fs.statSync(abs).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(abs).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(abs).pipe(res);
    });
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, origin: `http://127.0.0.1:${addr.port}` });
    });
  });
}

async function launchChromium(userDataDir) {
  const args = [
    "--headless=new",
    "--no-sandbox",
    "--disable-gpu-sandbox",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--window-size=1280,720",
    "--remote-debugging-port=0",
    `--user-data-dir=${userDataDir}`,
    "--mute-audio",
    "about:blank",
  ];
  const proc = spawn(CHROMIUM_BIN, args, { stdio: ["ignore", "pipe", "pipe"] });
  let stderr = "";
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`Chromium CDP timeout: ${stderr}`)), 15000);
    proc.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
      const m = stderr.match(/DevTools listening on ws:\/\/[^:]+:(\d+)\//);
      if (m) {
        clearTimeout(timer);
        resolve(Number(m[1]));
      }
    });
    proc.on("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`Chromium exited (${code}): ${stderr}`));
    });
  });
  return { proc, port };
}

class CdpSession {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.events = [];
    this.ready = new Promise((resolve, reject) => {
      this.ws.addEventListener("open", resolve, { once: true });
      this.ws.addEventListener("error", reject, { once: true });
    });
    this.ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(JSON.stringify(msg.error)));
        else resolve(msg.result || {});
      } else if (msg.method) {
        this.events.push(msg);
      }
    });
  }
  async connect() {
    await this.ready;
    await this.call("Page.enable");
    await this.call("Runtime.enable");
    await this.call("Network.enable");
    await this.call("Emulation.setDeviceMetricsOverride", {
      width: 1280,
      height: 720,
      deviceScaleFactor: 1,
      mobile: false,
    });
  }
  call(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  clearEvents() {
    this.events.length = 0;
  }
  close() {
    this.ws.close();
  }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function captureUrl(cdp, url, outPath, waitMs = 1500, fullPage = false) {
  cdp.clearEvents();
  await cdp.call("Page.navigate", { url: "about:blank" });
  await sleep(100);
  cdp.clearEvents();
  await cdp.call("Page.navigate", { url });
  await sleep(waitMs);

  const exceptions = cdp.events
    .filter((e) => e.method === "Runtime.exceptionThrown")
    .map((e) => e.params?.exceptionDetails?.text || "Runtime exception");
  const badResponses = cdp.events
    .filter((e) => e.method === "Network.responseReceived" && e.params?.response?.status >= 400)
    .map((e) => `${e.params.response.status} ${e.params.response.url}`);
  const failedReqs = cdp.events
    .filter((e) => e.method === "Network.loadingFailed")
    .map((e) => `${e.params?.errorText || "failed"}`);

  const shotOpts = { format: "jpeg", quality: 86 };
  if (fullPage) {
    const metrics = await cdp.call("Page.getLayoutMetrics");
    const width = Math.min(1440, Math.ceil(metrics.contentSize.width));
    const height = Math.min(4800, Math.ceil(metrics.contentSize.height));
    shotOpts.clip = { x: 0, y: 0, width, height, scale: 1 };
    shotOpts.captureBeyondViewport = true;
  }
  const { data } = await cdp.call("Page.captureScreenshot", shotOpts);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, Buffer.from(data, "base64"));

  return { exceptions, badResponses, failedReqs };
}

async function main() {
  const args = parseArgs(process.argv);
  const dataset = JSON.parse(fs.readFileSync(GAMES_JSON, "utf-8"));
  const { server, origin } = await startStaticServer();
  const scratchBase = path.join(os.homedir(), "Scratchpad", "gemini");
  const tmpRoot = fs.existsSync(scratchBase) ? scratchBase : os.tmpdir();
  const userDataDir = fs.mkdtempSync(path.join(tmpRoot, "luddite-arcade-cdp-"));
  const { proc, port } = await launchChromium(userDataDir);

  try {
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const pageTarget = targets.find((t) => t.type === "page");
    if (!pageTarget) throw new Error("No Chromium page target");

    const cdp = new CdpSession(pageTarget.webSocketDebuggerUrl);
    await cdp.connect();

    const paletteHash = "palette=" + encodeURIComponent(JSON.stringify(TOKYO_PALETTE));
    const failures = [];
    let count = 0;

    for (const g of dataset.games) {
      if (args.slugFilter && g.slug !== args.slugFilter) continue;
      for (const arm of ["oai", "stock"]) {
        const url = `${origin}/games/${g.slug}-${arm}/index.html#${paletteHash}`;
        const outPath = path.join(TITLES_DIR, `${g.slug}-${arm}.jpg`);
        const res = await captureUrl(cdp, url, outPath, 1400, false);
        count++;
        if (res.exceptions.length || res.badResponses.length || res.failedReqs.length) {
          failures.push({ game: `${g.slug}-${arm}`, ...res });
        }
      }
    }

    if (args.previewIndex) {
      const res = await captureUrl(cdp, `${origin}/index.html`, path.resolve(args.previewIndex), 900, true);
      if (res.exceptions.length || res.badResponses.length || res.failedReqs.length) {
        failures.push({ game: "index.html", ...res });
      }
    }

    cdp.close();
    console.log(JSON.stringify({ ok: failures.length === 0, captured: count, failures }, null, 2));
    if (failures.length) process.exitCode = 1;
  } finally {
    proc.kill("SIGKILL");
    server.close();
    fs.rmSync(userDataDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
