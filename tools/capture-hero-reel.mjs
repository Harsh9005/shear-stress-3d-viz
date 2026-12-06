// capture-hero-reel.mjs — captures a high-resolution, 3-act landing-page hero reel
// using hardware Metal WebGL (falling back to SwiftShader if unavailable).
//
// Act 1: Full-body 74-vessel healthy baseline with high-density flowing particles & smooth arc orbit
// Act 2: Carotid stenosis throat Simulation Lab (vertex pinch + live constricted flow profile)
// Act 3: 3D PEGylated nanocarrier burst rupture at >1000 dyne/cm² stenotic hotspot
//
// Usage:
//   node tools/capture-hero-reel.mjs --url http://localhost:8131/ --out-dir /tmp/hl_hero_reel
import puppeteer from 'puppeteer-core';
import { mkdirSync, rmSync } from 'fs';
import { join } from 'path';

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

function arg(name, def) {
  const i = process.argv.indexOf('--' + name);
  if (i === -1) return def;
  const v = process.argv[i + 1];
  return (v && !v.startsWith('--')) ? v : true;
}

const url = arg('url', 'http://localhost:8131/');
const outDir = arg('out-dir', '/tmp/hl_hero_reel');
const width = parseInt(arg('width', '1520'), 10);
const height = parseInt(arg('height', '950'), 10);
const dpr = parseFloat(arg('dpr', '2'));

rmSync(outDir, { recursive: true, force: true });
mkdirSync(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function launchBrowser() {
  const metalArgs = [
    '--no-sandbox', '--use-gl=angle', '--use-angle=metal',
    '--enable-webgl', '--ignore-gpu-blocklist', '--hide-scrollbars',
    '--no-first-run', `--user-data-dir=/tmp/hl-reel-profile-${process.pid}`,
    `--window-size=${width},${height}`,
  ];
  try {
    return await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: metalArgs });
  } catch {
    const swArgs = [
      '--no-sandbox', '--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader',
      '--hide-scrollbars', '--no-first-run', `--user-data-dir=/tmp/hl-reel-profile-${process.pid}`,
      `--window-size=${width},${height}`,
    ];
    return await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: swArgs });
  }
}

const browser = await launchBrowser();
const errors = [];

try {
  const page = await browser.newPage();
  await page.setCacheEnabled(false);
  await page.setViewport({ width, height, deviceScaleFactor: dpr });
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));

  await page.goto(url, { waitUntil: 'networkidle2', timeout: 30000 });
  await page.waitForFunction('window.__sceneReady === true', { timeout: 20000 });

  // Skip intro, select High particle density via the real UI dropdown, keep bloom active
  await page.evaluate(() => {
    window.__hl.frame();
    const sel = document.querySelector('.ctl-select');
    if (sel) {
      sel.value = 'high';
      sel.dispatchEvent(new Event('change'));
    } else {
      window.__hl.flow.setDensity('high');
    }
    window.__hl.bloom.enabled = true;
    // Slightly tighter hero framing so the 74-vessel human figure fills ~88% of viewport height
    const hl = window.__hl;
    const t = hl.controls.target;
    const v = hl.camera.position.clone().sub(t).multiplyScalar(0.90);
    hl.camera.position.copy(t).add(v);
    hl.controls.update();
    const dx = hl.camera.position.x - t.x;
    const dy = hl.camera.position.y - t.y;
    window.__heroBase = {
      r: Math.hypot(dx, dy),
      a0: Math.atan2(dy, dx),
      z: hl.camera.position.z,
      tx: t.x, ty: t.y, tz: t.z,
    };
    for (let i = 0; i < 20; i++) hl.tick(0.033);
  });
  await sleep(600);

  let idx = 0;
  async function snap(act) {
    const p = join(outDir, `act${act}_${String(idx).padStart(3, '0')}.png`);
    await page.screenshot({ path: p });
    idx++;
  }

  // ── Act 1 (44 frames): Full-body 74-vessel healthy atlas, graceful cosine orbital sway ──
  const N1 = 44;
  for (let i = 0; i < N1; i++) {
    await page.evaluate(({ k, total }) => {
      const hl = window.__hl;
      const b = window.__heroBase;
      hl.bloom.enabled = true;
      // Smooth anterior arc from -0.42 rad to +0.58 rad (shows anterior heart, aorta, carotids, limbs)
      const u = k / (total - 1);
      const ease = 0.5 - 0.5 * Math.cos(Math.PI * u);
      const ang = b.a0 - 0.34 + 0.88 * ease;
      const zoom = b.r * (1.0 - 0.05 * Math.sin(Math.PI * u));
      hl.camera.position.set(
        b.tx + Math.cos(ang) * zoom,
        b.ty + Math.sin(ang) * zoom,
        b.tz + (b.z - b.tz) * (1.0 - 0.04 * Math.sin(Math.PI * u)),
      );
      hl.controls.target.set(b.tx, b.ty, b.tz);
      hl.controls.update();
      for (let s = 0; s < 2; s++) hl.tick(0.033);
    }, { k: i, total: N1 });
    await snap(1);
  }

  // ── Act 2 (32 frames): Carotid stenosis throat Simulation Lab (pinch + pulsatile wake) ──
  await page.evaluate(() => {
    const hl = window.__hl;
    hl.simlab.enter('stenosis');
    hl.bloom.enabled = true;
    for (let i = 0; i < 42; i++) hl.tick(0.05);
    const t = hl.controls.target;
    const dx = hl.camera.position.x - t.x;
    const dy = hl.camera.position.y - t.y;
    window.__labBase = {
      r: Math.hypot(dx, dy),
      a0: Math.atan2(dy, dx),
      z: hl.camera.position.z,
      tx: t.x, ty: t.y, tz: t.z,
    };
  });
  await sleep(500);

  const N2 = 32;
  for (let i = 0; i < N2; i++) {
    await page.evaluate(({ k, total }) => {
      const hl = window.__hl;
      const b = window.__labBase;
      hl.bloom.enabled = true;
      const u = k / (total - 1);
      const sway = 0.22 * Math.sin(Math.PI * (u - 0.5));
      const ang = b.a0 + sway;
      hl.camera.position.set(b.tx + Math.cos(ang) * b.r, b.ty + Math.sin(ang) * b.r, b.z);
      hl.controls.target.set(b.tx, b.ty, b.tz);
      hl.controls.update();
      for (let s = 0; s < 2; s++) hl.tick(0.033);
    }, { k: i, total: N2 });
    await snap(2);
  }

  // ── Act 3 (32 frames): Nanoparticle Journey climax (3D PEGylated nanocarrier rupture) ──
  await page.evaluate(() => {
    const hl = window.__hl;
    hl.simlab.exit();
    for (let i = 0; i < 12; i++) hl.tick(0.05);
    hl.journey.start();
    for (let i = 0; i < 24; i++) hl.tick(0.05);
  });
  await sleep(400);
  for (let s = 0; s < 4; s++) {
    await page.evaluate(() => {
      const btn = [...document.querySelectorAll('.jbtn')].find((x) => x.dataset.act === 'next');
      if (btn) btn.click();
      for (let i = 0; i < 32; i++) window.__hl.tick(0.05);
    });
    await sleep(150);
  }
  await page.evaluate(() => {
    window.__hl.bloom.enabled = true;
    for (let i = 0; i < 20; i++) window.__hl.tick(0.033);
  });
  await sleep(400);

  const N3 = 32;
  for (let i = 0; i < N3; i++) {
    await page.evaluate(() => {
      window.__hl.bloom.enabled = true;
      for (let s = 0; s < 2; s++) window.__hl.tick(0.033);
    });
    await snap(3);
  }

  console.log(JSON.stringify({ ok: true, frames: idx, width, height, dpr, errors }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: e.message, errors }));
  process.exitCode = 1;
} finally {
  await browser.close();
}
