// simlab.js — focused "simulation lab": zoom into a stenosis, bifurcation, or tumor site and
// inspect a live Canvas2D hemodynamic profile:
//   * Stenosis targets -> longitudinal constricted throat showing jet acceleration, peak >1000
//     dyne/cm² shear zone, and post-stenotic recirculation vortices.
//   * Laminar / bifurcation / tumor targets -> pulsatile cross-section velocity profile,
//     RBC core exclusion vs nanocarrier margination, and approximate wall shear rate (s⁻¹).
//
// All flow physics is physically-motivated and illustrative — NOT a validated CFD simulation.
import * as THREE from 'three';

function easeInOut(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }

export function createSimLab(ctx, data, vessels, flow, tumors) {
  const stenosis = data.scenarios.find((s) => s.id === 'stenosis');
  const fixedTargets = [];
  (stenosis ? stenosis.hotspots : []).forEach((h, i) => fixedTargets.push({
    id: 'sten' + i,
    label: h.label && h.label !== 'Stenosis' ? h.label : 'Stenosis ' + (i + 1),
    pos: h.pos,
    regime: 'extreme',
    wssText: '>1000 dyne/cm²',
    shearRateText: '>28,000 s⁻¹ (μ ≈ 3.5 cP)',
    disturbed: true,
    isStenosis: true,
  }));
  for (const t of (data.labTargets || [])) {
    fixedTargets.push({
      ...t,
      isStenosis: !!t.isStenosis,
      shearRateText: t.shearRateText || (t.isStenosis ? '>28,000 s⁻¹ (μ ≈ 3.5 cP)' : null),
    });
  }

  function targets() {
    const t = fixedTargets.slice();
    if (tumors) {
      for (const id of tumors.active()) {
        const s = tumors.sites.find((x) => x.id === id);
        if (s) {
          t.push({
            id: 'tumor_' + id,
            label: s.label + ' tumor',
            pos: s.pos,
            regime: 'low_oscillatory',
            wssText: 'low & oscillatory',
            shearRateText: 'low & erratic · elevated IFP',
            disturbed: true,
            isStenosis: false,
          });
        }
      }
    }
    return t;
  }

  const stage = document.createElement('div');
  stage.id = 'simlab-stage';
  stage.hidden = true;
  stage.innerHTML = `
    <div class="sl-card">
      <div class="sl-head"><span class="sl-title"></span><button class="sl-exit" aria-label="Exit lab">Exit</button></div>
      <canvas class="sl-canvas" width="280" height="220"></canvas>
      <div class="sl-readout"></div>
      <div class="sl-subreadout"></div>
      <p class="sl-caption">Idealized illustrative flow — parabolic / constricted profile + shear-driven margination. Schematic, not a validated CFD simulation.</p>
    </div>`;
  document.body.appendChild(stage);
  const canvas = stage.querySelector('.sl-canvas');
  const g = canvas.getContext('2d');
  stage.querySelector('.sl-exit').addEventListener('click', () => exit());

  let active = false, cur = null, camTween = null, savedCam = null, savedTgt = null, savedFlow = null, animT = 0;

  const PN = 96;
  const pr = new Float32Array(PN), pa = new Float32Array(PN), px = new Float32Array(PN), psp = new Float32Array(PN);
  function seedParticles() {
    for (let i = 0; i < PN; i++) {
      pr[i] = Math.sqrt(Math.random());
      pa[i] = Math.random() * Math.PI * 2;
      px[i] = Math.random();
      psp[i] = 0.4 + Math.random() * 0.8;
    }
  }

  function frameFor(t) {
    const p = t.pos || t;
    const v = new THREE.Vector3(p[0], p[1], p[2]);
    // Oblique antero-lateral vantage clears anterior brachiocephalic/jugular veins so arterial
    // stenosis throats and bifurcations remain unobstructed.
    const side = p[0] >= 0 ? 1 : -1;
    const off = t.isStenosis
      ? new THREE.Vector3(side * 16, -11, 6.5)
      : new THREE.Vector3(side * 13, -15, 6.5);
    return { pos: v.clone().add(off), target: v };
  }

  function enter(targetId) {
    const t = targets().find((x) => x.id === targetId) || targets()[0];
    if (!t) return;
    if (!ctx.takeCamera('simlab')) return;
    active = true; cur = t; seedParticles(); animT = 0;
    savedCam = ctx.camera.position.clone(); savedTgt = ctx.controls.target.clone();
    savedFlow = { enabled: flow.isEnabled(), density: flow.getDensity() };
    ctx.controls.enabled = false;
    flow.setDensity('high'); flow.setEnabled(true); flow.setSpeedScale(0.45);
    const f = frameFor(t);
    if (!ctx.reducedMotion) {
      camTween = { fromP: ctx.camera.position.clone(), toP: f.pos, fromT: ctx.controls.target.clone(), toT: f.target, t: 0 };
    } else {
      ctx.camera.position.copy(f.pos); ctx.controls.target.copy(f.target);
    }
    document.body.classList.add('simlab-active');
    stage.querySelector('.sl-title').textContent = t.label;
    const regimeTag = t.isStenosis ? 'stenotic jet + wake' : (t.disturbed ? 'disturbed / oscillatory' : 'pulsatile laminar');
    stage.querySelector('.sl-readout').innerHTML =
      `<span class="sl-wss">${t.wssText}</span><span class="sl-regime regime-${t.regime}">${regimeTag}</span>`;
    const rateNote = t.shearRateText || (t.regime === 'low' ? '~280–570 s⁻¹ (μ ≈ 3.5 cP)' : '~280–2,000 s⁻¹ (μ ≈ 3.5 cP)');
    stage.querySelector('.sl-subreadout').textContent = `Wall shear rate: ${rateNote}`;
    // Ghost non-target vessels transparently so anterior veins never block the focal stenosis or bifurcation
    if (t.vesselId && vessels) {
      if (vessels.setVesselFocus) vessels.setVesselFocus(new Set([t.vesselId]), 0.14);
      else { vessels.setAllDim(0.14); vessels.setVesselDim(t.vesselId, 1.0); }
      if (flow && flow.setVesselDim) flow.setVesselDim(new Set([t.vesselId]), 0.06);
    }
    if (t.isStenosis && t.vesselId && vessels && vessels.setFocalEffect) {
      vessels.setFocalEffect(t.vesselId, {
        mode: 1, tAlong: t.tAlong ?? 0.3,
        color: ctx.colorscale.colorAt(1000.0), wakeColor: ctx.colorscale.colorAt(1.5),
        pinchFrac: 0.62, width: 0.16,
      });
      if (flow && flow.setStenosisHotspots) {
        flow.setStenosisHotspots([{ kind: 'stenosis', vesselId: t.vesselId, tAlong: t.tAlong ?? 0.3 }]);
      }
    }
    stage.hidden = false;
    ctx.state.simlabTarget = t.id;
  }

  function exit() {
    if (!active) return;
    active = false; stage.hidden = true; document.body.classList.remove('simlab-active');
    ctx.controls.enabled = true; ctx.releaseCamera('simlab');
    flow.setSpeedScale(1);
    if (savedFlow) { flow.setDensity(savedFlow.density); flow.setEnabled(savedFlow.enabled); }
    if (savedCam) { ctx.camera.position.copy(savedCam); ctx.controls.target.copy(savedTgt); }
    if (vessels && ctx.state.activeScenarioId === 'healthy') {
      vessels.clearVesselFocus ? vessels.clearVesselFocus() : vessels.setAllDim(1.0);
      vessels.clearAllFocal && vessels.clearAllFocal();
      flow && flow.setVesselDim && flow.setVesselDim(null);
      flow && flow.setStenosisHotspots && flow.setStenosisHotspots([]);
    }
    ctx.state.simlabTarget = null; cur = null;
  }

  function drawStenosisLongitudinal() {
    const W = canvas.width, H = canvas.height, cy = H * 0.52;
    const halfH = 64;
    const throatX = W * 0.44;
    const wallHalf = (x) => {
      const d = (x - throatX) / 36;
      return halfH * (1.0 - 0.62 * Math.exp(-d * d));
    };
    g.clearRect(0, 0, W, H);

    // Subtle longitudinal wall shear glow along the stenotic constriction
    const grad = g.createLinearGradient(16, 0, W - 16, 0);
    grad.addColorStop(0.0, 'rgba(240,180,30,0.16)');
    grad.addColorStop(0.44, 'rgba(215,35,215,0.42)');
    grad.addColorStop(0.68, 'rgba(30,175,230,0.22)');
    grad.addColorStop(1.0, 'rgba(240,180,30,0.14)');

    g.beginPath();
    for (let x = 14; x <= W - 14; x += 4) {
      const y = cy - wallHalf(x);
      x === 14 ? g.moveTo(x, y) : g.lineTo(x, y);
    }
    for (let x = W - 14; x >= 14; x -= 4) g.lineTo(x, cy + wallHalf(x));
    g.closePath();
    g.fillStyle = grad;
    g.fill();

    // Plaque thickening domes (amber-gold)
    g.fillStyle = 'rgba(255, 200, 75, 0.25)';
    for (const dir of [-1, 1]) {
      g.beginPath();
      g.moveTo(throatX - 58, cy + dir * halfH);
      for (let x = throatX - 58; x <= throatX + 58; x += 4) g.lineTo(x, cy + dir * wallHalf(x));
      g.lineTo(throatX + 58, cy + dir * halfH);
      g.closePath();
      g.fill();
    }

    // Vessel walls
    g.strokeStyle = 'rgba(180, 205, 240, 0.72)';
    g.lineWidth = 2;
    for (const dir of [-1, 1]) {
      g.beginPath();
      for (let x = 14; x <= W - 14; x += 4) {
        const y = cy + dir * wallHalf(x);
        x === 14 ? g.moveTo(x, y) : g.lineTo(x, y);
      }
      g.stroke();
    }

    // Streaming carriers + RBCs accelerating through the throat and swirling in the post-stenotic wake
    const pulse = 0.8 + 0.4 * (ctx.state.cardiacPulse || 0);
    for (let i = 0; i < PN; i++) {
      const lane = (pr[i] * 2 - 1) * 0.86; // [-0.86..+0.86]
      const speedMul = (1 - 0.65 * lane * lane) * pulse;
      px[i] = (px[i] + 0.008 * psp[i] * (0.45 + speedMul)) % 1.0;
      const x = 16 + px[i] * (W - 32);
      const wh = wallHalf(x);
      let y = cy + lane * (wh - 5);
      const inThroat = Math.abs(x - throatX) < 34;
      const inWake = x > throatX + 26 && x < throatX + 108 && Math.abs(lane) > 0.42;
      if (inWake) {
        // Post-stenotic recirculation eddy near outer wall
        const ed = animT * 3.0 + i * 0.7;
        y += Math.sin(ed) * 9 * Math.sign(lane);
      }
      if (inThroat) g.fillStyle = 'rgba(255, 95, 245, 0.96)';       // extreme >1000 shear (magenta/violet!)
      else if (inWake) g.fillStyle = 'rgba(54, 208, 224, 0.88)';    // low/oscillatory post-stenotic wake
      else g.fillStyle = 'rgba(255, 190, 85, 0.88)';                // healthy arterial shear
      g.beginPath();
      g.arc(x, y, inThroat ? 2.4 : 2.0, 0, Math.PI * 2);
      g.fill();
    }

    // Crisp micro-annotations
    g.font = '10px sans-serif';
    g.fillStyle = 'rgba(255, 120, 245, 0.95)';
    g.fillText('peak >1000', throatX - 28, 18);
    g.fillStyle = 'rgba(90, 215, 235, 0.92)';
    g.fillText('recirculation wake', throatX + 42, H - 12);
    g.fillStyle = 'rgba(170, 190, 215, 0.82)';
    g.fillText('flow →', 16, 18);
  }

  function drawCrossSection() {
    const W = canvas.width, H = canvas.height, cx = W / 2, cy = H / 2, R = 84;
    const pulse = 0.78 + 0.42 * (ctx.state.cardiacPulse || 0);
    g.clearRect(0, 0, W, H);

    // Subtle glycocalyx/endothelial boundary ring
    g.strokeStyle = 'rgba(54, 208, 224, 0.22)';
    g.lineWidth = 6;
    g.beginPath(); g.arc(cx, cy, R - 3, 0, Math.PI * 2); g.stroke();

    // Outer vessel wall
    g.strokeStyle = 'rgba(155, 190, 238, 0.65)';
    g.lineWidth = 2;
    g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.stroke();

    // Pulsatile parabolic velocity profile across horizontal diameter
    g.strokeStyle = 'rgba(54, 208, 224, 0.92)';
    g.lineWidth = 2.2;
    g.beginPath();
    for (let i = 0; i <= 40; i++) {
      const u = i / 40, x = cx - R + u * 2 * R, rr = (u - 0.5) * 2;
      const prof = (0.14 + 0.86 * (1 - rr * rr)) * Math.min(1.05, pulse * 0.92);
      const y = cy - prof * (R - 10);
      i ? g.lineTo(x, y) : g.moveTo(x, y);
    }
    g.stroke();

    g.fillStyle = 'rgba(160, 180, 208, 0.88)';
    g.font = '10px sans-serif';
    g.fillText('pulsatile velocity profile', cx - R - 10, 16);

    // Fixed low-shear condition (NEVER marks extreme stenosis as lowShear!)
    const isLowShear = cur && (cur.regime === 'low' || cur.regime === 'low_oscillatory');
    const marg = cur && (cur.disturbed || isLowShear) ? 0.52 : 0.08;
    for (let i = 0; i < PN; i++) {
      const isCarrier = i % 3 === 0;
      const baseR = isCarrier ? pr[i] : pr[i] * 0.72; // RBCs occupy cell-rich core; carriers marginate outward
      const rEff = Math.min(0.95, baseR + (isCarrier ? marg : 0.04) * (0.4 + 0.6 * Math.sin(animT * 0.7 + i)));
      const swirl = cur && cur.disturbed ? Math.sin(animT * 2.2 + i) * 0.18 : 0;
      const ang = pa[i] + swirl;
      const x = cx + Math.cos(ang) * rEff * (R - 6);
      const y = cy + Math.sin(ang) * rEff * (R - 6);
      if (isCarrier) {
        g.fillStyle = isLowShear ? 'rgba(95, 225, 245, 0.95)' : 'rgba(255, 210, 85, 0.95)';
        g.beginPath(); g.arc(x, y, 2.3, 0, Math.PI * 2); g.fill();
      } else {
        g.fillStyle = 'rgba(225, 85, 95, 0.55)';
        g.beginPath(); g.arc(x, y, 2.8, 0, Math.PI * 2); g.fill();
      }
    }

    if (marg > 0.3) {
      g.fillStyle = 'rgba(255, 206, 74, 0.95)';
      g.font = '10px sans-serif';
      g.fillText('margination → endothelium', cx - 60, H - 8);
    }
  }

  ctx.registerUpdate((dt) => {
    if (!active) return;
    animT += dt;
    if (camTween) {
      camTween.t += dt / 1.4;
      const e = easeInOut(Math.min(camTween.t, 1));
      ctx.camera.position.lerpVectors(camTween.fromP, camTween.toP, e);
      ctx.controls.target.lerpVectors(camTween.fromT, camTween.toT, e);
      if (camTween.t >= 1) camTween = null;
    }
    if (cur && cur.isStenosis) drawStenosisLongitudinal();
    else drawCrossSection();
  });

  return { enter, exit, isActive: () => active, targets };
}
