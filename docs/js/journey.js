// journey.js — guided 3D fly-through following a rotating Blender-built phospholipid bilayer
// nanocarrier (assets/nanocarrier.glb) across four orders of magnitude of wall shear stress.
//
// Lets the user compare literature-grounded nanocarrier archetypes (soft liposome vs
// cholesterol-rigidified stealth liposome vs shear-activated aggregate) along the exact
// same anatomical trajectory, climaxing at the >1000 dyne/cm² focal stenosis.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

function easeInOut(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }

const DEFAULT_CARRIERS = [
  {
    id: 'soft_liposome',
    label: 'Soft liposome (~100 nm)',
    tint: 0x36d0e0,
    deltas: [-2, -3, -10, -3, -70, 0],
    outcomeTitle: 'Soft liposome ruptured at the stenosis',
    outcomeCopy: 'Extreme focal shear (>1000 dyne/cm²) stripped the hydration shell and ruptured the soft lipid bilayer, releasing payload prematurely long before the hepatic sinusoid target.',
  },
  {
    id: 'rigid_stealth',
    label: 'Cholesterol-rigidified liposome',
    tint: 0x6ce5a8,
    deltas: [-1, -1, -3, -2, -18, 0],
    outcomeTitle: 'Rigidified bilayer survived stenotic transit',
    outcomeCopy: 'High cholesterol content increases bilayer bending modulus and suppresses shear-induced leakage, preserving most of the payload through the stenosis to reach the low-shear target bed.',
  },
  {
    id: 'shear_activated',
    label: 'Shear-activated aggregate',
    tint: 0xffb84d,
    deltas: [0, -1, -2, -1, -88, 0],
    outcomeTitle: 'Triggered dispersion at the stenotic hotspot',
    outcomeCopy: 'Designed to stay intact under physiological arterial shear (10–70 dyne/cm²) and selectively break apart under pathological stenotic shear (>100–1000 dyne/cm²) for clot-targeted release.',
  },
];

export function createJourney(ctx, data, vessels, flow) {
  const J = data.journey;
  const wps = J.waypoints;
  const cs = ctx.colorscale;
  const carriers = (J.carriers && J.carriers.length) ? J.carriers : DEFAULT_CARRIERS;
  let carrierIdx = 0;

  function activeCarrier() { return carriers[carrierIdx] || carriers[0]; }

  function cumulativeIntegrity() {
    const c = activeCarrier();
    const deltas = c.deltas || c.integrityDeltas || wps.map((w) => w.integrityDelta || 0);
    const out = [];
    let acc = 100;
    for (let i = 0; i < wps.length; i++) {
      acc += (deltas[i] ?? wps[i].integrityDelta ?? 0);
      out.push(Math.max(0, Math.min(100, acc)));
    }
    return out;
  }

  // Resolve anchored waypoint positions directly from vessel curves or organ-anchored coords.
  const posOf = wps.map((wp) => {
    if (wp.vesselId) {
      const v = data.vessels.find((x) => x.id === wp.vesselId);
      if (v) {
        const curve = new THREE.CatmullRomCurve3(v.path.map((p) => new THREE.Vector3(p[0], p[1], p[2])), false, 'centripetal');
        return curve.getPointAt(Math.max(0, Math.min(1, wp.tAlong ?? 0.5)));
      }
    }
    return new THREE.Vector3(wp.pos[0], wp.pos[1], wp.pos[2]);
  });

  // ── 3D Nanocarrier Anchor Group (Blender cutaway phospholipid bilayer + dedicated PBR lights) ──
  const carrierGroup = new THREE.Group();
  carrierGroup.visible = false;
  carrierGroup.renderOrder = 12;
  ctx.scene.add(carrierGroup);

  // Dedicated local key + rim lights so the 3D cutaway bilayer & payload beads glow crisply in PBR
  const carrierKeyLight = new THREE.PointLight(0xfff4e0, 4.2, 26, 1.4);
  carrierKeyLight.position.set(5, -6, 5);
  carrierGroup.add(carrierKeyLight);
  const carrierRimLight = new THREE.PointLight(0x52e0ff, 2.8, 22, 1.4);
  carrierRimLight.position.set(-5, 5, -3);
  carrierGroup.add(carrierRimLight);

  const npTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d');
    const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grd.addColorStop(0, 'rgba(255,255,255,0.62)');
    grd.addColorStop(0.4, 'rgba(90,220,255,0.28)');
    grd.addColorStop(1, 'rgba(60,150,255,0)');
    g.fillStyle = grd; g.fillRect(0, 0, 64, 64);
    const t = new THREE.Texture(c); t.needsUpdate = true; return t;
  })();
  const haloSprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: npTex, transparent: true, opacity: 0.42, depthTest: false, blending: THREE.AdditiveBlending,
  }));
  haloSprite.scale.setScalar(5.8);
  carrierGroup.add(haloSprite);

  let glbCarrier = null;
  const loader = new GLTFLoader();
  loader.load('assets/nanocarrier.glb', (gltf) => {
    glbCarrier = gltf.scene;
    glbCarrier.scale.setScalar(2.15);
    glbCarrier.traverse((o) => {
      if (o.isMesh && o.material) {
        o.material = o.material.clone();
        o.material.roughness = Math.min(o.material.roughness ?? 0.3, 0.28);
        o.material.depthTest = true;
      }
    });
    carrierGroup.add(glbCarrier);
    haloSprite.scale.setScalar(4.8);
  }, undefined, () => {
    // Graceful fallback: glowing halo sprite stays visible
  });

  // Fragment burst (for rupture / shear-triggered dispersion climax)
  const fragGeo = new THREE.BufferGeometry();
  const FRAG = 64;
  const fragPos = new Float32Array(FRAG * 3);
  const fragVel = [];
  for (let i = 0; i < FRAG; i++) fragVel.push(new THREE.Vector3());
  fragGeo.setAttribute('position', new THREE.BufferAttribute(fragPos, 3));
  const frag = new THREE.Points(fragGeo, new THREE.PointsMaterial({
    color: 0xffd29d, size: 1.4, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending,
  }));
  frag.visible = false;
  ctx.scene.add(frag);
  let fragT = 0, fragging = false;

  const stage = document.getElementById('journey-stage');

  let active = false, idx = -1, playing = false, dwell = 0;
  let camTween = null, npTween = null;
  let savedCam = null, savedTarget = null;

  function frameFor(p, wp) {
    const side = p.x >= 0 ? 1 : -1;
    // Oblique antero-lateral vantage clears anterior veins and places the 3D nanocarrier cleanly
    // in the upper canvas above the bottom narration card.
    const off = (wp && wp.climax)
      ? new THREE.Vector3(side * 16, -11.5, 5.5)
      : new THREE.Vector3(side * 14, -17, 7);
    const tgt = p.clone().add(new THREE.Vector3(0, 0, -2.4));
    return { pos: p.clone().add(off), target: tgt };
  }

  function applyCarrierDeformation(wp) {
    if (!glbCarrier || !wp) return;
    const c = activeCarrier();
    const logS = Math.max(0, Math.log10(Math.max(wp.shearDyne || 1, 1)));
    const stiffness = (c.id === 'rigid_stealth' || c.id === 'rigid_liposome') ? 0.14 : (c.id === 'shear_activated' ? 0.32 : 0.48);
    const stretch = 1.0 + Math.min(0.65, logS * 0.14 * stiffness * 2.2);
    const baseS = 2.15;
    glbCarrier.scale.set(baseS * stretch, baseS / Math.sqrt(stretch), baseS / Math.sqrt(stretch));
  }

  function carrierSelectorHTML() {
    return `<div class="jcarriers" role="radiogroup" aria-label="Nanocarrier archetype">${
      carriers.map((c, i) => `<button class="jcar-chip ${i === carrierIdx ? 'active' : ''}" data-carrier="${i}" role="radio" aria-checked="${i === carrierIdx}">${c.label}</button>`).join('')
    }</div>`;
  }

  function renderStage() {
    if (idx >= wps.length) { renderResolution(); return; }
    const wp = wps[idx];
    const cum = cumulativeIntegrity();
    const integ = cum[idx];
    const stop = cs.wssToStop(wp.shearDyne);
    const shearText = wp.openEnded ? `&gt;${wp.shearDyne}` : `${wp.shearDyne}`;
    const c = activeCarrier();
    const isClimax = !!wp.climax;
    const isRuptured = isClimax && integ < 40;
    const citeBadges = (wp.citations || []).map((k) => `<span class="cite-pill" data-cite="${k}">${k}</span>`).join(' ');

    stage.innerHTML = `
      <div class="jcard ${isRuptured ? 'climax' : ''}">
        <div class="jhead">
          <span class="jstep">${idx + 1} / ${wps.length}</span>
          <span class="jevent ${isRuptured ? 'rupture' : ''}">${isClimax && (c.id === 'rigid_stealth' || c.id === 'rigid_liposome') ? 'High-shear survival' : (isClimax && c.id === 'shear_activated' ? 'Triggered dispersion' : wp.event)}</span>
        </div>
        ${carrierSelectorHTML()}
        <h3>${wp.title}</h3>
        <div class="jshear">
          <div class="jshear-bar" style="background:${cs.gradientCSS()}">
            <span class="jshear-mark" style="left:${(stop * 100).toFixed(1)}%"></span>
          </div>
          <div class="jshear-val">${shearText} <span class="unit">dyne/cm²</span></div>
        </div>
        <p class="jcopy">${wp.copy} ${citeBadges}</p>
        ${wp.shearRateNote ? `<p class="jnote">— ${wp.shearRateNote}</p>` : ''}
        <div class="jgauge">
          <span class="jgauge-label">Carrier integrity</span>
          <div class="jgauge-track"><div class="jgauge-fill ${integ < 30 ? 'crit' : integ < 70 ? 'warn' : 'ok'}" style="width:${integ}%"></div></div>
          <span class="jgauge-pct">${Math.round(integ)}%</span>
        </div>
        <div class="jctrls">
          <button class="jbtn" data-act="prev" ${idx === 0 ? 'disabled' : ''}>‹ Back</button>
          <button class="jbtn" data-act="play">${playing ? '❚❚ Pause' : '▶ Play'}</button>
          <button class="jbtn" data-act="next">${idx === wps.length - 1 ? 'Result ›' : 'Next ›'}</button>
          <button class="jbtn jexit" data-act="exit">Exit</button>
        </div>
      </div>`;
    wire();
    ctx.state.integrityPct = Math.round(integ);
  }

  function renderResolution() {
    const cum = cumulativeIntegrity();
    const integ = cum[cum.length - 1];
    const c = activeCarrier();
    const survived = integ >= 60;
    stage.innerHTML = `
      <div class="jcard resolution ${survived ? 'survived' : ''}">
        <div class="jhead"><span class="jevent ${survived ? '' : 'rupture'}">${survived ? 'Survived transit' : 'Outcome'}</span></div>
        ${carrierSelectorHTML()}
        <h3>${c.outcomeTitle || J.resolution.title}</h3>
        <div class="jgauge">
          <span class="jgauge-label">Carrier integrity at target</span>
          <div class="jgauge-track"><div class="jgauge-fill ${integ < 30 ? 'crit' : integ < 70 ? 'warn' : 'ok'}" style="width:${integ}%"></div></div>
          <span class="jgauge-pct">${Math.round(integ)}%</span>
        </div>
        <p class="jcopy">${c.outcomeCopy || J.resolution.copy}</p>
        <div class="jctrls">
          <button class="jbtn" data-act="replay">↻ Replay</button>
          <button class="jbtn jexit" data-act="exit">Done</button>
        </div>
      </div>`;
    wire();
    ctx.state.integrityPct = Math.round(integ);
  }

  function wire() {
    stage.querySelectorAll('[data-act]').forEach((b) => b.addEventListener('click', () => {
      const a = b.dataset.act;
      if (a === 'next') goTo(idx + 1);
      else if (a === 'prev') goTo(idx - 1);
      else if (a === 'play') { playing = !playing; dwell = 0; renderStage(); }
      else if (a === 'exit') stop();
      else if (a === 'replay') goTo(0, true);
    }));
    stage.querySelectorAll('[data-carrier]').forEach((b) => b.addEventListener('click', () => {
      carrierIdx = parseInt(b.dataset.carrier, 10) || 0;
      const c = activeCarrier();
      haloSprite.material.color.setHex(c.tint || 0x36d0e0);
      if (idx >= 0 && idx < wps.length) applyCarrierDeformation(wps[idx]);
      renderStage();
    }));
  }

  function renderCarrierAt(p, wp) {
    // Place the magnified 3D cutaway vesicle slightly lateral-anterior of the vessel centerline
    // toward the camera so all 18 lumen payload beads stay clearly visible beside the pinched throat.
    const side = p.x >= 0 ? 1 : -1;
    return p.clone().add(new THREE.Vector3(side * 2.1, -1.5, 0.4));
  }

  function goTo(i, restart) {
    if (i < 0) return;
    if (i > wps.length) i = wps.length;
    const prevPos = idx >= 0 && idx < wps.length ? renderCarrierAt(posOf[idx], wps[idx]) : renderCarrierAt(posOf[0], wps[0]);
    idx = i;
    if (idx >= wps.length) { renderResolution(); playing = false; return; }
    const target = posOf[idx];
    const wp = wps[idx];
    const carrierPos = renderCarrierAt(target, wp);
    if (ctx.reducedMotion) {
      carrierGroup.position.copy(carrierPos);
      const f = frameFor(target, wp); ctx.camera.position.copy(f.pos); ctx.controls.target.copy(f.target);
    } else {
      npTween = { from: (restart ? carrierPos : prevPos).clone(), to: carrierPos.clone(), t: 0 };
      const f = frameFor(target, wp);
      camTween = { fromP: ctx.camera.position.clone(), toP: f.pos, fromT: ctx.controls.target.clone(), toT: f.target, t: 0 };
    }
    // Ghost surrounding vessels transparently so the active lumen & 3D cutaway nanocarrier are unobstructed
    if (vessels) {
      if (wp.vesselId) {
        if (vessels.setVesselFocus) vessels.setVesselFocus(new Set([wp.vesselId]), 0.13);
        else { vessels.setAllDim(0.16); vessels.setVesselDim(wp.vesselId, 1.0); }
        flow && flow.setVesselDim && flow.setVesselDim(new Set([wp.vesselId]), 0.07);
      } else {
        vessels.setVesselFocus ? vessels.setVesselFocus(new Set(), 0.25) : vessels.setAllDim(0.35);
        flow && flow.setVesselDim && flow.setVesselDim(null, 0.25);
      }
    }
    if (wp.climax && wp.vesselId && vessels && vessels.setFocalEffect) {
      vessels.setFocalEffect(wp.vesselId, {
        mode: 1, tAlong: wp.tAlong ?? 0.30,
        color: cs.colorAt(1000.0), wakeColor: cs.colorAt(1.5),
        pinchFrac: 0.62, width: 0.16,
      });
      if (flow && flow.setStenosisHotspots) {
        flow.setStenosisHotspots([{ kind: 'stenosis', vesselId: wp.vesselId, tAlong: wp.tAlong ?? 0.30 }]);
      }
    } else if (vessels && vessels.clearAllFocal && ctx.state.activeScenarioId === 'healthy') {
      vessels.clearAllFocal();
      flow && flow.setStenosisHotspots && flow.setStenosisHotspots([]);
    }
    const cum = cumulativeIntegrity();
    if (wp.climax && cum[idx] < 50) triggerRupture(target);
    else applyCarrierDeformation(wp);
    renderStage();
  }

  function triggerRupture(at) {
    fragging = true; fragT = 0; frag.visible = true; frag.material.opacity = 1;
    for (let i = 0; i < FRAG; i++) {
      fragPos[i * 3] = at.x; fragPos[i * 3 + 1] = at.y; fragPos[i * 3 + 2] = at.z;
      fragVel[i].set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize().multiplyScalar(6 + Math.random() * 10);
    }
    fragGeo.attributes.position.needsUpdate = true;
    haloSprite.material.color.setRGB(1, 0.42, 0.35);
    if (glbCarrier) glbCarrier.scale.set(2.95, 1.35, 1.35); // shear-elongated rupture deformation
    if (ctx.bloom) {
      const b = ctx.bloom; const o = b.strength;
      b.strength = 0.72;
      setTimeout(() => { b.strength = o; }, 450);
    }
  }

  ctx.registerUpdate((dt, elapsed) => {
    if (!active) return;
    if (glbCarrier && !ctx.reducedMotion) {
      glbCarrier.rotation.y = elapsed * 0.9;
      glbCarrier.rotation.x = Math.sin(elapsed * 0.6) * 0.35;
    }
    if (npTween) {
      npTween.t += dt / 1.5;
      const e = easeInOut(Math.min(npTween.t, 1));
      carrierGroup.position.lerpVectors(npTween.from, npTween.to, e);
      if (npTween.t >= 1) npTween = null;
    }
    if (camTween) {
      camTween.t += dt / 1.5;
      const e = easeInOut(Math.min(camTween.t, 1));
      ctx.camera.position.lerpVectors(camTween.fromP, camTween.toP, e);
      ctx.controls.target.lerpVectors(camTween.fromT, camTween.toT, e);
      if (camTween.t >= 1) camTween = null;
    }
    if (fragging) {
      fragT += dt;
      for (let i = 0; i < FRAG; i++) {
        fragPos[i * 3] += fragVel[i].x * dt;
        fragPos[i * 3 + 1] += fragVel[i].y * dt;
        fragPos[i * 3 + 2] += fragVel[i].z * dt;
      }
      frag.geometry.attributes.position.needsUpdate = true;
      frag.material.opacity = Math.max(0, 1 - fragT / 1.3);
      if (fragT > 1.3) { fragging = false; frag.visible = false; }
    }
    if (playing && !camTween && !npTween) {
      dwell += dt;
      if (dwell > 4.2) { dwell = 0; goTo(idx + 1); }
    }
  });

  function start() {
    if (active) return;
    if (ctx.takeCamera && !ctx.takeCamera('journey')) return;
    active = true; playing = false; dwell = 0;
    savedCam = ctx.camera.position.clone(); savedTarget = ctx.controls.target.clone();
    ctx.controls.enabled = false;
    carrierGroup.visible = true;
    haloSprite.material.color.setHex(activeCarrier().tint || 0x36d0e0);
    if (glbCarrier) glbCarrier.scale.setScalar(1.35);
    document.body.classList.add('journey-active');
    stage.hidden = false;
    goTo(0, true);
  }

  function stop() {
    active = false; playing = false; carrierGroup.visible = false; frag.visible = false; fragging = false;
    ctx.controls.enabled = true;
    if (ctx.releaseCamera) ctx.releaseCamera('journey');
    document.body.classList.remove('journey-active');
    stage.hidden = true;
    if (savedCam) { ctx.camera.position.copy(savedCam); ctx.controls.target.copy(savedTarget); }
    if (vessels && ctx.state.activeScenarioId === 'healthy') {
      vessels.clearVesselFocus ? vessels.clearVesselFocus() : vessels.setAllDim(1.0);
      vessels.clearAllFocal && vessels.clearAllFocal();
      flow && flow.setVesselDim && flow.setVesselDim(null);
      flow && flow.setStenosisHotspots && flow.setStenosisHotspots([]);
    }
    ctx.state.integrityPct = 100;
  }

  return { start, stop, goTo, isActive: () => active };
}
