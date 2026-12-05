// panels.js — quantitative panels: log WSS spectrum (with dyne/cm² <-> Pa unit toggle),
// The Shear Gap chart (with assay ranges and primary source badges), and live vessel/scenario readout.
// Pure DOM (zero heavy deps) so it doubles as the no-WebGL fallback.

function el(tag, cls, html) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (html != null) n.innerHTML = html;
  return n;
}

export function buildPanels(data, colorscale) {
  const logMin = data.meta.logMin, logMax = data.meta.logMax;
  const logPos = (v) => Math.max(0, Math.min(1, (Math.log10(Math.max(0.05, v)) - logMin) / (logMax - logMin)));
  let unit = 'dyne/cm²'; // or 'Pa' (1 Pa = 10 dyne/cm²)

  const fmt = (dyne) => {
    const v = unit === 'Pa' ? dyne / 10 : dyne;
    if (v >= 100) return String(Math.round(v));
    if (v >= 10) return Number(v.toFixed(1)).toString();
    if (v >= 1) return Number(v.toFixed(2)).toString();
    return Number(v.toFixed(3)).toString();
  };

  // ── WSS spectrum ──
  const spectrum = el('section', 'panel');
  const specHead = el('h2', 'panel-h', `Wall shear stress <span class="unit" id="wss-unit-lbl">${unit}</span>`);
  const bar = el('div', 'spectrum-bar');
  bar.style.background = colorscale.gradientCSS();
  const ticks = el('div', 'spectrum-ticks');
  function renderTicks() {
    ticks.innerHTML = '';
    for (const w of [0.1, 1, 10, 100, 1000]) {
      const t = el('span', 'tick');
      t.style.left = (logPos(w) * 100) + '%';
      t.innerHTML = `<i></i><b>${fmt(w)}</b>`;
      ticks.append(t);
    }
  }
  renderTicks();
  const cursor = el('span', 'spectrum-cursor'); cursor.hidden = true; bar.append(cursor);
  spectrum.append(specHead, bar, ticks, el('p', 'spectrum-note',
    'Four orders of magnitude — from near-stagnant hepatic sinusoids to stenotic hotspots.'));

  // ── The Shear Gap ──
  const gap = el('section', 'panel gap-panel');
  gap.append(el('h2', 'panel-h', 'The Shear Gap <span class="sub">why benchtop tests mislead</span>'));
  const gapChart = el('div', 'gap-chart');
  const gapRows = [];
  const gapValEls = [];
  for (const g of data.panels.shearGap) {
    const row = el('div', 'gap-row' + (g.kind === 'physiological' ? ' physiological' : ''));
    row.append(el('span', 'gap-label', g.method));
    const track = el('div', 'gap-track');
    const fill = el('div', 'gap-fill');
    fill.dataset.w = (logPos(g.shear) * 100).toFixed(1);
    fill.style.width = '0%';
    track.append(fill);
    const val = el('span', 'gap-val', g.openEnded ? `&gt;${fmt(g.shear)}` : fmt(g.shear));
    row.append(track, val);
    gapChart.append(row);
    gapRows.push(fill);
    gapValEls.push({ el: val, g });
  }
  gap.append(gapChart, el('p', 'gap-take', data.panels.shearGapTakeaway));

  // ── Readout card ──
  const readout = el('section', 'panel readout');
  let lastMode = { kind: 'system' };

  function systemSummary() {
    return {
      title: 'The whole system',
      wssText: `${fmt(0.1)} – &gt;${fmt(1000)} ${unit}`,
      regime: 'four orders of magnitude',
      note: 'Hover a vessel for its local shear, shear rate, and published source, or switch scenarios to see pathological remodeling.',
    };
  }

  function renderReadout(info) {
    readout.innerHTML = '';
    readout.append(el('h2', 'panel-h', info.title));
    if (info.wssText) {
      const wss = el('div', 'readout-wss');
      wss.innerHTML = `<span class="readout-num">${info.wssText}</span>`;
      readout.append(wss);
    }
    if (info.subline) readout.append(el('div', 'readout-sub', info.subline));
    if (info.regime) readout.append(el('div', 'readout-regime regime-' + (info.regimeKey || 'na'), info.regime));
    if (info.note) readout.append(el('p', 'readout-note', info.note));
    if (info.citations && info.citations.length) {
      const cdiv = el('div', 'readout-cites');
      cdiv.innerHTML = info.citations.map((c) => `<span class="cite-pill" data-cite="${c}">${c}</span>`).join(' ');
      readout.append(cdiv);
    }
  }
  renderReadout(systemSummary());

  function flashGap() {
    requestAnimationFrame(() => gapRows.forEach((f, i) => {
      setTimeout(() => { f.style.width = f.dataset.w + '%'; }, 120 + i * 110);
    }));
  }

  const container = el('div', 'panels');
  container.append(spectrum, gap, readout);

  const REGIME_LABEL = {
    extreme: 'near-stagnant', low: 'low shear', moderate: 'moderate shear', high: 'high shear',
    low_oscillatory: 'low & oscillatory',
  };

  function showVessel(u) {
    lastMode = { kind: 'vessel', u };
    cursor.hidden = false;
    const m = Math.sqrt(Math.max(u.wss[0], 1e-4) * Math.max(u.wss[1], 1e-4));
    cursor.style.left = (logPos(m) * 100) + '%';
    const srLo = Math.round(u.wss[0] / 0.035);
    const srHi = Math.round(u.wss[1] / 0.035);
    renderReadout({
      title: u.name,
      wssText: `${fmt(u.wss[0])} – ${fmt(u.wss[1])} ${unit}`,
      subline: `Approx. wall shear rate: ${srLo.toLocaleString()}–${srHi.toLocaleString()} s⁻¹ (μ ≈ 3.5 cP)`,
      regime: REGIME_LABEL[u.regime] || u.regime,
      regimeKey: u.regime,
      note: u.note,
      citations: u.citations || [],
    });
  }

  function showSystem() {
    lastMode = { kind: 'system' };
    cursor.hidden = true;
    renderReadout(systemSummary());
  }

  function showScenario(s) {
    lastMode = { kind: 'scenario', s };
    cursor.hidden = true;
    renderReadout({ title: s.label, wssText: '', regime: '', note: s.blurb, citations: s.citations || [] });
  }

  function setUnit(nextUnit) {
    unit = nextUnit === 'Pa' ? 'Pa' : 'dyne/cm²';
    const lbl = spectrum.querySelector('#wss-unit-lbl');
    if (lbl) lbl.textContent = unit;
    renderTicks();
    for (const item of gapValEls) {
      item.el.innerHTML = item.g.openEnded ? `&gt;${fmt(item.g.shear)}` : fmt(item.g.shear);
    }
    if (lastMode.kind === 'vessel') showVessel(lastMode.u);
    else if (lastMode.kind === 'scenario') showScenario(lastMode.s);
    else showSystem();
  }

  return {
    el: container,
    flashGap,
    setUnit,
    getUnit: () => unit,
    refreshPalette() { bar.style.background = colorscale.gradientCSS(); },
    showVessel,
    showSystem,
    showScenario,
    mountFallback(host) {
      host.append(spectrum.cloneNode(true), gap.cloneNode(true));
      host.querySelectorAll('.gap-fill').forEach((f, i) => setTimeout(() => { f.style.width = f.dataset.w + '%'; }, 200 + i * 110));
    },
  };
}
