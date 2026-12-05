// ui.js — sidebars, scenario selector, camera presets, layers, unit toggle, tooltips, references & help.
import * as THREE from 'three';

export function buildUI(ctx, data, mods) {
  const { vessels, flow, panels, scenarios, journey, tumors, simlab, anatomy } = mods;
  const left = document.getElementById('panel-left');
  const right = document.getElementById('panel-right');

  // ── Right panel: quantitative panels ──
  if (panels) { right.append(panels.el); panels.flashGap(); }

  // ── Left panel: scenarios ──
  const scSec = document.createElement('section');
  scSec.className = 'section';
  scSec.innerHTML = '<h2>Scenario</h2>';
  const radgroup = document.createElement('div');
  radgroup.className = 'scenarios';
  radgroup.setAttribute('role', 'radiogroup');
  radgroup.setAttribute('aria-label', 'Pathology scenario');
  const sByID = Object.fromEntries(data.scenarios.map((s) => [s.id, s]));
  let activeBtn = null;
  for (const s of (scenarios ? scenarios.list : [])) {
    const b = document.createElement('button');
    b.className = 'scenario-btn';
    b.textContent = s.label;
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', s.id === 'healthy' ? 'true' : 'false');
    if (s.id === 'healthy') { b.classList.add('active'); activeBtn = b; }
    b.addEventListener('click', () => {
      if (activeBtn) { activeBtn.classList.remove('active'); activeBtn.setAttribute('aria-checked', 'false'); }
      activeBtn = b;
      b.classList.add('active');
      b.setAttribute('aria-checked', 'true');
      scenarios.apply(s.id);
      const scn = sByID[s.id];
      if (panels) { if (s.id === 'healthy') panels.showSystem(); else panels.showScenario(scn); }
    });
    radgroup.append(b);
  }
  scSec.append(radgroup);

  // ── Camera presets ──
  const camSec = document.createElement('section');
  camSec.className = 'section';
  camSec.innerHTML = '<h2>Camera view</h2>';
  const camChips = document.createElement('div');
  camChips.className = 'chips camera-chips';
  const presets = [
    ['full', 'Full body'],
    ['cardiac', 'Cardiac'],
    ['carotid', 'Carotid'],
    ['abdomen', 'Abdomen'],
    ['lateral', 'Lateral'],
  ];
  let activeCamBtn = null;
  for (const [pid, label] of presets) {
    const b = document.createElement('button');
    b.className = 'chip cam-chip';
    b.textContent = label;
    if (pid === 'full') { b.classList.add('active'); activeCamBtn = b; }
    b.addEventListener('click', () => {
      if (ctx.setCameraPreset && ctx.setCameraPreset(pid)) {
        if (activeCamBtn) activeCamBtn.classList.remove('active');
        activeCamBtn = b;
        b.classList.add('active');
      }
    });
    camChips.append(b);
  }
  camSec.append(camChips);

  // ── Layers & units ──
  const lySec = document.createElement('section');
  lySec.className = 'section';
  lySec.innerHTML = '<h2>Layers & display</h2>';

  // Unit segmented control (dyne/cm² vs Pa)
  const unitRow = document.createElement('div');
  unitRow.className = 'ctl-row';
  unitRow.innerHTML = '<span>Stress unit</span>';
  const unitSeg = document.createElement('div');
  unitSeg.className = 'unit-seg';
  unitSeg.setAttribute('role', 'radiogroup');
  unitSeg.setAttribute('aria-label', 'Wall shear stress display unit');
  for (const u of ['dyne/cm²', 'Pa']) {
    const ub = document.createElement('button');
    ub.type = 'button';
    ub.className = 'unit-btn' + (u === 'dyne/cm²' ? ' active' : '');
    ub.textContent = u;
    ub.setAttribute('role', 'radio');
    ub.setAttribute('aria-checked', u === 'dyne/cm²' ? 'true' : 'false');
    ub.addEventListener('click', () => {
      unitSeg.querySelectorAll('.unit-btn').forEach((x) => {
        const on = x === ub;
        x.classList.toggle('active', on);
        x.setAttribute('aria-checked', on ? 'true' : 'false');
      });
      if (panels && panels.setUnit) panels.setUnit(u);
    });
    unitSeg.append(ub);
  }
  unitRow.append(unitSeg);

  const flowRow = toggleRow('Flow particles', flow ? flow.isEnabled() : false, (on) => flow && flow.setEnabled(on));
  const densRow = document.createElement('label');
  densRow.className = 'ctl-row';
  densRow.innerHTML = '<span>Particle density</span>';
  const dsel = document.createElement('select');
  dsel.className = 'ctl-select';
  for (const d of ['low', 'med', 'high']) {
    const o = document.createElement('option');
    o.value = d;
    o.textContent = d[0].toUpperCase() + d.slice(1);
    dsel.append(o);
  }
  dsel.value = flow ? (flow.getDensity() === 'off' ? 'med' : flow.getDensity()) : 'med';
  dsel.addEventListener('change', () => {
    if (flow) { flow.setDensity(dsel.value); flow.setEnabled(true); flowRow.input.checked = true; }
  });
  densRow.append(dsel);

  const cbRow = toggleRow('Colour-blind palette', false, (on) => {
    ctx.colorscale.setColorblind(on);
    ctx.state.colorblind = on;
    vessels && vessels.recomputeColors();
    panels && panels.refreshPalette();
    flow && flow.refreshColorLUT();
    scenarios && scenarios.reapply();
  });
  lySec.append(unitRow, flowRow.el, densRow, cbRow.el);

  if (anatomy) {
    const bodyRow = toggleRow('Body surface', true, (on) => anatomy.setBodyVisible(on));
    const cutRow = toggleRow('Torso cutaway', true, (on) => anatomy.setCutaway(on));
    const orgRow = toggleRow('Organs', true, (on) => anatomy.setOrgansVisible && anatomy.setOrgansVisible(on));
    const ribRow = toggleRow('Rib cage', false, (on) => anatomy.setRibcageVisible && anatomy.setRibcageVisible(on));
    lySec.append(bodyRow.el, cutRow.el, orgRow.el, ribRow.el);
    anatomy.ready.then((ok) => {
      if (!ok) { bodyRow.el.remove(); cutRow.el.remove(); orgRow.el.remove(); ribRow.el.remove(); }
    });
  }

  left.append(scSec, camSec, lySec);

  // ── Tumor sites (combinable) ──
  if (tumors) {
    const tSec = document.createElement('section');
    tSec.className = 'section';
    tSec.innerHTML = '<h2>Tumor sites <span class="h2-hint">combinable</span></h2>';
    const chips = document.createElement('div');
    chips.className = 'chips';
    for (const site of tumors.sites) {
      const b = document.createElement('button');
      b.className = 'chip';
      b.textContent = site.label;
      b.setAttribute('aria-pressed', 'false');
      b.title = site.note;
      b.addEventListener('click', () => {
        const on = tumors.toggle(site.id);
        b.classList.toggle('on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
        if (panels) {
          if (on) panels.showScenario({ label: site.label + ' tumor', blurb: site.note, citations: site.citations });
          else panels.showSystem();
        }
      });
      chips.append(b);
    }
    tSec.append(chips);
    left.append(tSec);
  }

  // ── Simulation lab launcher ──
  if (simlab) {
    const slSec = document.createElement('section');
    slSec.className = 'section';
    slSec.innerHTML = '<h2>Simulation lab</h2><p class="sl-blurb">Zoom into a vessel or stenosis throat with live pulsatile velocity &amp; shear-rate profiles.</p>';
    const sel = document.createElement('div');
    sel.className = 'chips';
    const rebuildTargets = () => {
      sel.innerHTML = '';
      for (const t of simlab.targets()) {
        const b = document.createElement('button');
        b.className = 'chip sl-target';
        b.textContent = t.label;
        b.addEventListener('click', () => { if (journey && journey.isActive()) return; simlab.enter(t.id); });
        sel.append(b);
      }
    };
    rebuildTargets();
    slSec.addEventListener('pointerenter', rebuildTargets);
    slSec.append(sel);
    left.append(slSec);
  }

  // ── Journey button ──
  const jbtn = document.getElementById('journey-btn');
  if (jbtn && journey) jbtn.addEventListener('click', () => journey.start());

  // ── Snapshot button ──
  const snapBtn = document.getElementById('snap-btn');
  if (snapBtn && ctx.takeSnapshot) snapBtn.addEventListener('click', () => ctx.takeSnapshot());

  // ── References & Evidence modal ──
  const refsBtn = document.getElementById('refs-btn');
  const refsModal = document.getElementById('refs-modal');
  const refsList = data.references || [];
  if (refsBtn && refsModal) {
    if (refsList.length) refsBtn.textContent = `References (${refsList.length})`;
    refsModal.innerHTML = `<div class="modal-card refs-modal-card">
      <button class="modal-close" aria-label="Close">×</button>
      <h2>Literature evidence &amp; references</h2>
      <p class="refs-lead">Every hemodynamic range, pathological threshold, benchtop assay band, and nanocarrier shear response in this visualization is anchored to peer-reviewed literature.</p>
      <input type="search" class="refs-search" placeholder="Filter by author, vessel, mechanism, or DOI…" aria-label="Filter references" />
      <div class="refs-list"></div>
    </div>`;
    const listEl = refsModal.querySelector('.refs-list');
    const searchEl = refsModal.querySelector('.refs-search');

    function renderRefs(query = '', highlightId = null) {
      const q = query.trim().toLowerCase();
      listEl.innerHTML = '';
      const filtered = refsList.filter((r) => {
        if (!q) return true;
        const hay = `${r.id} ${r.authors} ${r.year} ${r.title} ${r.journal} ${r.doi || ''} ${r.theme || ''} ${r.finding || ''}`.toLowerCase();
        return hay.includes(q);
      });
      if (!filtered.length) {
        listEl.innerHTML = '<p class="refs-empty">No matching references.</p>';
        return;
      }
      for (const r of filtered) {
        const item = document.createElement('article');
        item.className = 'ref-item' + (highlightId && r.id === highlightId ? ' highlight' : '');
        item.dataset.refId = r.id;
        const doiHtml = r.doi
          ? `<a class="ref-doi" href="https://doi.org/${encodeURIComponent(r.doi).replace(/%2F/g, '/')}" target="_blank" rel="noopener">doi:${r.doi}</a>`
          : '';
        const badge = r.theme ? `<span class="ref-badge">${r.theme}</span>` : '';
        item.innerHTML = `
          <div class="ref-top"><span class="ref-key">${r.id}</span>${badge}${doiHtml}</div>
          <div class="ref-title">${r.title}</div>
          <div class="ref-meta">${r.authors} (${r.year}). <em>${r.journal}</em>.</div>
          ${r.finding ? `<div class="ref-finding">${r.finding}</div>` : ''}`;
        listEl.append(item);
      }
      if (highlightId) {
        const target = listEl.querySelector(`.ref-item[data-ref-id="${CSS.escape(highlightId)}"]`);
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }

    const openRefs = (highlightId = null) => {
      searchEl.value = '';
      renderRefs('', highlightId);
      refsModal.hidden = false;
    };
    const closeRefs = () => { refsModal.hidden = true; };

    ctx.openReference = (citeId) => openRefs(citeId);
    refsBtn.addEventListener('click', () => openRefs(null));
    searchEl.addEventListener('input', () => renderRefs(searchEl.value, null));
    refsModal.addEventListener('click', (e) => {
      if (e.target === refsModal || e.target.classList.contains('modal-close')) closeRefs();
    });
    window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !refsModal.hidden) closeRefs(); });

    // Delegate clicks on any .cite-pill inside panels or journey cards
    document.addEventListener('click', (e) => {
      const pill = e.target.closest && e.target.closest('.cite-pill');
      if (pill && pill.dataset.cite) {
        e.preventDefault();
        openRefs(pill.dataset.cite);
      }
    });
  }

  // ── Help / about ──
  const helpBtn = document.getElementById('help-btn');
  const modal = document.getElementById('about-modal');
  if (helpBtn && modal) {
    const totalVessels = data.vessels.length;
    const anatomicalCount = data.vessels.filter((v) => v.provenance === 'anatomical').length;
    modal.innerHTML = `<div class="modal-card">
      <button class="modal-close" aria-label="Close">×</button>
      <h2>About</h2>
      <p>An interactive 3D map of <b>wall shear stress (WSS)</b> across the human circulatory system —
      the tangential mechanical force flowing blood exerts on vessel walls. Physiological and pathological
      WSS spans four orders of magnitude, from near-stagnant hepatic sinusoids (~0.1 dyne/cm²) to focal
      stenotic throats (&gt;1000 dyne/cm²).</p>
      <p>Use the <b>scenarios</b> to inspect focal luminal stenosis and atheroprone bifurcations, toggle
      combinable <b>tumor sites</b>, launch the <b>nanoparticle journey</b> to compare three carrier designs
      across the circulation, and open <b>References</b> to inspect the peer-reviewed DOI sources behind every range.</p>
      <p>The body, rib cage, organs, and heart derive from <b>real human anatomy</b>: ${anatomicalCount} of
      the ${totalVessels} vessels use named segmented cadaver centerlines with extracted local radii.
      Limb, cerebral, portal, lymphatic, and microvessel continuations are clearly labeled schematic courses
      stitched to their real anatomical parent vessels.</p>
      <p class="modal-foot">Anatomy meshes: <b>BodyParts3D</b>, &copy; The Database Center for Life Science,
      licensed under <a href="https://creativecommons.org/licenses/by-sa/2.1/jp/deed.en" target="_blank" rel="noopener">CC
      Attribution-Share Alike 2.1 Japan</a>. Derived anatomy meshes in <code>docs/assets/anatomy/</code>
      carry the same licence.</p>
    </div>`;
    const close = () => { modal.hidden = true; };
    helpBtn.addEventListener('click', () => { modal.hidden = false; });
    modal.addEventListener('click', (e) => { if (e.target === modal || e.target.classList.contains('modal-close')) close(); });
    window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !modal.hidden) close(); });
  }

  // ── Hover / tap tooltips via debounced raycast ──
  const ray = new THREE.Raycaster();
  const ptr = new THREE.Vector2();
  const tip = document.getElementById('tooltip');
  let pending = false, lastEv = null, sticky = false;

  function schedule(e) { lastEv = e; if (!pending) { pending = true; requestAnimationFrame(pick); } }

  function pick() {
    pending = false;
    if (!lastEv || (journey && journey.isActive())) return;
    const r = ctx.renderer.domElement.getBoundingClientRect();
    ptr.x = ((lastEv.clientX - r.left) / r.width) * 2 - 1;
    ptr.y = -((lastEv.clientY - r.top) / r.height) * 2 + 1;
    ray.setFromCamera(ptr, ctx.camera);
    const hits = ray.intersectObjects(vessels ? vessels.pickables : [], false);
    if (hits.length) showTip(hits[0].object.userData, lastEv);
    else if (!sticky) hideTip();
  }

  function fmtWss(v) {
    const unit = panels && panels.getUnit ? panels.getUnit() : 'dyne/cm²';
    if (unit === 'Pa') {
      const p = v * 0.1;
      return p < 1 ? p.toFixed(2) : p < 10 ? p.toFixed(1) : Math.round(p).toString();
    }
    return v < 1 ? v.toFixed(1) : Math.round(v).toString();
  }

  function showTip(u, ev) {
    const unit = panels && panels.getUnit ? panels.getUnit() : 'dyne/cm²';
    if (u.kind === 'vessel') {
      const prov = u.provenance === 'anatomical'
        ? `<span class="tip-prov">real anatomy — ${u.source}</span>`
        : '<span class="tip-prov tip-prov-schematic">schematic continuation</span>';
      const srLo = Math.round(u.wss[0] / 0.035);
      const srHi = Math.round(u.wss[1] / 0.035);
      const citeHint = u.citations && u.citations.length
        ? `<span class="tip-cite">${u.citations.join(' · ')}</span>` : '';
      tip.innerHTML = `<b>${u.name}</b>
        <span class="tip-wss">${fmtWss(u.wss[0])} – ${fmtWss(u.wss[1])} ${unit}</span>
        <span class="tip-sr">Shear rate ~${srLo} – ${srHi} s⁻¹</span>
        <span class="tip-note">${u.note}</span>${prov}${citeHint}`;
      vessels.highlight(u.id);
      panels && panels.showVessel(u);
    } else if (u.kind === 'organ') {
      tip.innerHTML = `<b>${u.name}</b><span class="tip-note">${u.note}</span>`;
      vessels.highlight(null);
    } else return;
    tip.hidden = false;
    const pad = 14, tw = tip.offsetWidth, th = tip.offsetHeight;
    let x = ev.clientX + pad, y = ev.clientY + pad;
    if (x + tw > window.innerWidth - 8) x = ev.clientX - tw - pad;
    if (y + th > window.innerHeight - 8) y = ev.clientY - th - pad;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
  }

  function hideTip() {
    tip.hidden = true;
    vessels && vessels.highlight(null);
    if (panels && !sticky) panels.showSystem();
  }

  const canvas = ctx.renderer.domElement;
  let downPos = null;
  if (ctx.coarsePointer) {
    canvas.addEventListener('pointerdown', (e) => { sticky = false; schedule(e); sticky = true; });
    document.addEventListener('pointerdown', (e) => { if (e.target === canvas) return; sticky = false; hideTip(); });
  } else {
    canvas.addEventListener('pointermove', schedule);
    canvas.addEventListener('pointerleave', () => { tip.hidden = true; if (!sticky) hideTip(); });
    canvas.addEventListener('pointerdown', (e) => { downPos = [e.clientX, e.clientY]; });
    canvas.addEventListener('pointerup', (e) => {
      if (!downPos || Math.hypot(e.clientX - downPos[0], e.clientY - downPos[1]) > 5) return;
      if (journey && journey.isActive()) return;
      const r = canvas.getBoundingClientRect();
      ptr.x = ((e.clientX - r.left) / r.width) * 2 - 1;
      ptr.y = -((e.clientY - r.top) / r.height) * 2 + 1;
      ray.setFromCamera(ptr, ctx.camera);
      const hits = ray.intersectObjects(vessels ? vessels.pickables : [], false);
      if (hits.length && hits[0].object.userData.kind === 'vessel') {
        sticky = true;
        showTip(hits[0].object.userData, e);
        tip.hidden = true; // keep right readout pinned cleanly so user can click DOI citation pills
      } else {
        sticky = false;
        hideTip();
      }
    });
  }
}

function toggleRow(label, checked, onChange) {
  const el = document.createElement('label');
  el.className = 'ctl-row';
  const span = document.createElement('span');
  span.textContent = label;
  const input = document.createElement('input');
  input.type = 'checkbox';
  input.className = 'ctl-toggle';
  input.checked = checked;
  input.addEventListener('change', () => onChange(input.checked));
  el.append(span, input);
  return { el, input };
}
