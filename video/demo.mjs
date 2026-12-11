// Screen recording of the real explorer (explorer/index.html) for the video's "web" scenes.
//
// A scripted cursor clicks through the page in real time, each action waiting for its narration
// cue. Chrome's screencast delivers timestamped frames; they are resampled to a constant frame
// rate, so the clip lines up with the voice-over. The page is the committed explorer, unmodified:
// the only things injected are recording aids (a visible cursor, a caption chip, the red wipe).
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const sleep = ms => new Promise(r => setTimeout(r, Math.max(0, ms)));
const eio = x => (x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);

const OVERLAY = () => {
  const css = document.createElement("style");
  css.textContent = `
    #__cur{position:fixed;left:0;top:0;width:26px;height:26px;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px);filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
    #__rip{position:fixed;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #e4002b;z-index:2147483646;pointer-events:none;opacity:0}
    #__chip{position:fixed;right:18px;bottom:16px;z-index:2147483645;pointer-events:none;font:600 13px/1 "SF Mono",Menlo,monospace;color:#fff;background:rgba(17,17,17,.88);padding:9px 12px;border-radius:999px;display:flex;gap:8px;align-items:center}
    #__chip i{width:9px;height:9px;border-radius:50%;background:#e4002b;display:inline-block}
    #__wipe{position:fixed;inset:0;background:#e4002b;z-index:2147483647;pointer-events:none;transform:translateX(0)}`;
  document.head.appendChild(css);
  const cur = document.createElement("div"); cur.id = "__cur";
  cur.innerHTML = `<svg viewBox="0 0 26 26" width="26" height="26"><path d="M3 2 L3 21 L8 16.5 L11.5 24 L15 22.5 L11.6 15.2 L18 15.2 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
  const rip = document.createElement("div"); rip.id = "__rip";
  const chip = document.createElement("div"); chip.id = "__chip";
  chip.innerHTML = `<i></i>screen recording · explorer/index.html, generated from store/mosca.rl`;
  const wipe = document.createElement("div"); wipe.id = "__wipe";
  document.body.append(cur, rip, chip, wipe);
  addEventListener("mousemove", e => { cur.style.transform = `translate(${e.clientX - 3}px, ${e.clientY - 2}px)`; }, true);
  addEventListener("mousedown", e => {
    rip.style.left = e.clientX + "px"; rip.style.top = e.clientY + "px";
    rip.animate([{opacity: 1, transform: "scale(.4)"}, {opacity: 0, transform: "scale(1.4)"}], {duration: 450, easing: "ease-out"});
  }, true);
  window.__wipe = (from, to) => wipe.animate([{transform: `translateX(${from}%)`}, {transform: `translateX(${to}%)`}],
    {duration: 350, easing: "cubic-bezier(.65,0,.35,1)", fill: "forwards"});
  window.__scroll = (y, ms) => new Promise(res => {          // eased scroll, independent of the page's own
    const y0 = scrollY, t0 = performance.now(), e = x => (x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
    const step = now => { const p = Math.min(1, (now - t0) / ms); scrollTo(0, y0 + (y - y0) * e(p)); p < 1 ? requestAnimationFrame(step) : res(); };
    requestAnimationFrame(step);
  });
};

// The script. Times are seconds from the scene's start; strings name a narration cue.
function script(c) {
  return {
    site_hero: [
      [0.2, async d => { await d.page.evaluate(() => window.__wipe(0, 100)); }],
      [5.5, async d => { await d.page.evaluate(() => document.getElementById("__chip").animate([{opacity: 1}, {opacity: 0}], {duration: 600, fill: "forwards"})); }],
      [0.6, d => d.glide({x: 760, y: 470}, 900)],
      [c.computed - .3, d => d.hover("#headline", 1100, {dx: -.15})],
      [c.year - .4, d => d.click('#zseg button[data-z="2030"]', 600)],
      [c.year + 1.6, d => d.click('#zseg button[data-z="2035"]', 400)],
      [c.year + 3.4, d => d.click('#zseg button[data-z="2033"]', 400)],
    ],
    site_timeline: [
      [0.0, d => d.scrollTo("#exposure", 1300, 70)],
      [c.x, d => d.hover('.tl-row[data-a="customer-pii"] .track .x', 700)],
      [c.y, d => d.hover('.tl-row[data-a="customer-pii"] .track .y', 700)],
      [c.z, d => d.hover('.tl-row[data-a="customer-pii"] .track .zl', 600)],
      [c.red, d => d.hover('.tl-row[data-a="customer-pii"] .track .ov', 600)],
    ],
    site_graph: [
      [0.1, d => d.click('.tl-row[data-a="customer-pii"] .tl-name', 700)],   // the page scrolls itself to the graph
      [c.node - .2, d => d.hover("#graph-svg", 900, {dx: .12, dy: -.1})],
      [c.node + 2.4, d => d.hover("#detail", 900, {dy: -.2})],
    ],
    site_handshake: [
      [0.0, d => d.scrollTo("#fallback", 1300, 0)],
      [c.offer - .4, d => d.click("#hs-replay", 700)],
      [c.ten + .2, d => d.hover("#picker", 900, {dx: -.2})],
      [c.ten + 3.6, d => d.click('#picker .pill[data-c="accounting->astronomy-db"]', 700)],
    ],
    site_fix: [
      [0.0, d => d.scrollTo("#tabs", 1200, 90)],
      [1.4, d => d.click('#tabs button[data-t="fix"]', 600)],
      [c.count - .1, d => d.hover("#pane-fix .item::cfg:frontend-proxy", 800)],
      [c.best - .2, d => d.click("#pane-fix .item", 700)],
      [c.store - .3, d => d.scrollTo("#top", 1400, 0)],
      [c.store + 1.6, d => d.hover("#headline", 900, {dx: .1})],
    ],
  };
}

export async function recordWeb({browser, TL, out, fps, root}) {
  const web = TL.scenes.filter(s => s.kind === "web");
  if (!web.length) return null;
  const A = web[0].start, B = web[web.length - 1].end, dur = B - A;
  const page = await browser.newPage();
  await page.setViewport({width: 1440, height: 810, deviceScaleFactor: 4 / 3});
  await page.emulateMediaFeatures([{name: "prefers-color-scheme", value: "light"}, {name: "prefers-reduced-motion", value: "no-preference"}]);
  const errors = [];
  page.on("pageerror", e => errors.push(String(e)));
  await page.goto(pathToFileURL(join(root, "explorer", "index.html")).href, {waitUntil: "load"});
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(OVERLAY);
  await sleep(500);

  const st = {x: 760, y: 470};
  const d = {
    page,
    async glide(p, ms = 700) {
      const n = Math.max(6, Math.round(ms / 16)), x0 = st.x, y0 = st.y;
      for (let i = 1; i <= n; i++) { const e = eio(i / n); await page.mouse.move(x0 + (p.x - x0) * e, y0 + (p.y - y0) * e); await sleep(ms / n - 2); }
      st.x = p.x; st.y = p.y;
    },
    async box(sel) {                                    // "sel" or "sel::text" (first match containing text)
      const [css, text] = sel.split("::");
      const b = await page.$$eval(css, (es, text) => {
        const e = es.find(x => !text || x.textContent.includes(text)); if (!e) return null;
        const r = e.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height};
      }, text || "");
      if (!b || (!b.w && !b.h)) throw new Error(`not visible: ${sel}`);
      return b;
    },
    async settle() {                                    // wait until the page stops scrolling
      for (let i = 0, last = -1; i < 40; i++) { const y = await page.evaluate(() => scrollY); if (y === last) return; last = y; await sleep(60); }
    },
    async hover(sel, ms = 700, {dx = 0, dy = 0} = {}) {
      const b = await d.box(sel);
      await d.glide({x: Math.min(1420, Math.max(20, b.x + b.w * (.5 + dx))), y: Math.min(790, Math.max(20, b.y + b.h * (.5 + dy)))}, ms);
    },
    async click(sel, ms = 700) { await d.settle(); await d.hover(sel, ms); await d.settle(); await d.hover(sel, 120); await page.mouse.down(); await sleep(70); await page.mouse.up(); },
    async scrollTo(sel, ms, offset = 0) {
      const y = await page.$eval(sel, (e, o) => e.getBoundingClientRect().top + scrollY - o, offset);
      await page.evaluate((y, ms) => window.__scroll(y, ms), y, ms);
    },
  };
  await page.mouse.move(st.x, st.y);

  // timeline of actions, absolute seconds from the clip start
  const acts = [];
  for (const s of web) for (const [t, fn] of (script(s.cues)[s.id] || [])) acts.push([s.start - A + t, fn, s.id]);
  acts.push([dur - .38, async () => { await page.evaluate(() => window.__wipe(-100, 0)); }, "end"]);
  acts.sort((a, b) => a[0] - b[0]);

  const dir = join(out, "web"); rmSync(dir, {recursive: true, force: true}); mkdirSync(dir, {recursive: true});
  const frames = [];
  const cdp = await page.createCDPSession();
  cdp.on("Page.screencastFrame", f => {
    const file = join(dir, `${String(frames.length).padStart(5, "0")}.jpg`);
    writeFileSync(file, Buffer.from(f.data, "base64"));
    frames.push({ts: f.metadata.timestamp, file});
    cdp.send("Page.screencastFrameAck", {sessionId: f.sessionId}).catch(() => {});
  });
  await cdp.send("Page.startScreencast", {format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1});
  await sleep(300);
  const t0 = Date.now() / 1000;
  for (const [t, fn, id] of acts) {
    await sleep((t0 + t) * 1000 - Date.now());
    const late = Date.now() / 1000 - t0 - t;
    if (late > .25) console.log(`  late by ${late.toFixed(2)} s: ${id} @ ${t.toFixed(2)}`);
    try { await fn(d); } catch (e) { console.log(`  WARNING ${id} @ ${t.toFixed(2)}: ${e.message}`); }
  }
  await sleep((t0 + dur + .3) * 1000 - Date.now());
  await cdp.send("Page.stopScreencast");
  await page.close();
  if (errors.length) throw new Error("explorer page errors:\n" + errors.join("\n"));
  console.log(`recorded ${frames.length} screencast frames over ${dur.toFixed(2)} s`);
  return {frames, t0, dur, A, B};
}

// Resample the timestamped frames to a constant frame rate → out/web.mp4.
export async function encodeWeb(rec, {ffmpeg, out, fps}) {
  const file = join(out, "web.mp4");
  const enc = spawn(ffmpeg, ["-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-",
    "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "18", file], {stdio: ["pipe", "inherit", "inherit"]});
  const done = new Promise((res, rej) => enc.on("close", c => (c ? rej(new Error(`ffmpeg exited ${c}`)) : res())));
  const n = Math.round(rec.dur * fps);
  let k = 0;
  for (let i = 0; i < n; i++) {
    const t = rec.t0 + i / fps;
    while (k + 1 < rec.frames.length && rec.frames[k + 1].ts <= t) k++;
    if (!enc.stdin.write(readFileSync(rec.frames[k].file))) await new Promise(r => enc.stdin.once("drain", r));
  }
  enc.stdin.end(); await done;
  return file;
}
