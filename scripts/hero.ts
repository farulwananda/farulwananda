/**
 * Films the islands of the portfolio for the top of the profile:
 * assets/hero-<season>-<light|dark>.webp, and a still of each for whoever wants no motion.
 *
 * Only needed when the islands themselves change. Needs Chrome, Bun, and the tools of `brew install webp`.
 * Usage: bun scripts/hero.ts [address] [season ...]
 */
import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const [address = "https://farulwananda.my.id/", ...wanted] = process.argv.slice(2);
/** By the first month in which the portfolio shows each. */
const SEASONS = { spring: 2, summer: 5, autumn: 8, winter: 0 };
/** As wide as a card, see `common.py`. */
const WIDTH = 954;
const HEIGHT = 430;
const FPS = 8;
/** Two quarter turns of the mill, which looks the same after each, so that the end meets the beginning. */
const FRAMES = Math.round(2 * Math.PI * FPS);

/** Nothing moves by itself: `__step` is the clock. The random numbers keep it dry. */
const script = (month: number, hour: number) => `
  Date.prototype.getUTCMonth = () => ${month};
  Date.prototype.getHours = () => ${hour};
  Math.random = () => 0.99;
  let now = 0, waiting = new Map(), id = 0;
  performance.now = () => now;
  requestAnimationFrame = (call) => (waiting.set(++id, call), id);
  cancelAnimationFrame = (one) => waiting.delete(one);
  window.__step = (ms) => {
    now += ms;
    const calls = [...waiting.values()];
    waiting = new Map();
    for (const call of calls) call(now);
  };`;

/** Only the islands and the name, in the frame of the other cards. */
const css = `
  html { background: none !important; }
  main { height: ${HEIGHT - 10}px; margin: 5px; padding: 6px; background: var(--night); clip-path: var(--cut); }
  main > :not(.world), .world > :not(canvas, .world-title) { display: none !important; }
  .world { height: 100% !important; min-height: 0 !important; clip-path: var(--cut); }
  .world-title { top: 30px !important; left: 32px !important; }
  .world-title h1 { font-size: 48px !important; }
  .world-title p { margin-top: 10px !important; font-size: 16px !important; }`;

async function film(season: keyof typeof SEASONS, scheme: "light" | "dark") {
  const folder = mkdtempSync(join(tmpdir(), "hero-"));
  const port = 9500 + Math.floor(Math.random() * 400);
  const chrome = Bun.spawn([CHROME, "--headless", `--user-data-dir=${folder}/chrome`, `--remote-debugging-port=${port}`, "--hide-scrollbars", "about:blank"], { stdout: "ignore", stderr: "ignore" });
  try {
    let page: { webSocketDebuggerUrl: string } | undefined;
    for (let i = 0; i < 80 && !page; i++) {
      await Bun.sleep(120);
      page = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" }).then((answer) => answer.json() as never, () => undefined);
    }
    const socket = new WebSocket(page!.webSocketDebuggerUrl);
    await new Promise((done) => (socket.onopen = done));
    const waiting = new Map<number, (result: any) => void>();
    let id = 0;
    socket.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      waiting.get(message.id)?.(message.result);
    };
    const send = (method: string, params = {}) => new Promise<any>((done) => (waiting.set(++id, done), socket.send(JSON.stringify({ id, method, params }))));
    const run = (expression: string) => send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });

    await send("Page.enable");
    await send("Emulation.setDeviceMetricsOverride", { width: WIDTH, height: HEIGHT, deviceScaleFactor: 2, mobile: false });
    await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });
    await send("Page.addScriptToEvaluateOnNewDocument", { source: script(SEASONS[season], scheme === "dark" ? 20 : 11) });
    await send("Page.navigate", { url: address });
    await Bun.sleep(2500);
    await run(`document.head.append(Object.assign(document.createElement("style"), { textContent: ${JSON.stringify(css)} }))`);
    await Bun.sleep(400);
    // Until the view has found its place and the cat has sat down.
    await run("for (let i = 0; i < 90; i++) __step(50)");
    for (let i = 0; i < FRAMES; i++) {
      // The world takes steps of 50 ms at most.
      await run(`for (let i = 0; i < 5; i++) __step(${1000 / FPS / 5})`);
      const { data } = await send("Page.captureScreenshot", { format: "png" });
      await Bun.write(`${folder}/${String(i).padStart(3, "0")}.png`, Buffer.from(data, "base64"));
    }
    const out = `assets/hero-${season}-${scheme}`;
    const frames = Array.from({ length: FRAMES }, (_, i) => `${folder}/${String(i).padStart(3, "0")}.png`);
    await Bun.$`img2webp -loop 0 -min_size -lossless -m 6 -d ${1000 / FPS} ${frames} -o ${out}.webp`.quiet();
    await Bun.$`cwebp -quiet -lossless -m 6 ${frames[0]} -o ${out}-still.webp`;
    console.log(out, `${Math.round(Bun.file(`${out}.webp`).size / 1024)} KB`);
  } finally {
    chrome.kill();
    await chrome.exited;
    rmSync(folder, { recursive: true, force: true });
  }
}

mkdirSync("assets", { recursive: true });
const seasons = (Object.keys(SEASONS) as (keyof typeof SEASONS)[]).filter((season) => wanted.length === 0 || wanted.includes(season));
for (const season of seasons) await Promise.all([film(season, "light"), film(season, "dark")]);
