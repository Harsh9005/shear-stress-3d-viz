// scenarios.js — single writer of vessel colour and focal geometry.
// Composes baseline -> scenario (focal stenosis pinching + axial shear gradient + wake,
// or focal atheroprone plaque zones) -> combinable tumor overlay, and synchronizes flow.js.
import * as THREE from 'three';

function easeInOut(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }

export function createScenarioController(ctx, data, vessels, flow) {
  const byId = Object.fromEntries(data.scenarios.map((s) => [s.id, s]));
  let onChange = null;
  let current = data.scenarios[0];
  let tumors = null;

  let tweens = [];
  let tweenT = 1, animating = false;
  let camTween = null;

  function targetColor(change) {
    if (change.sentinel) return ctx.colorscale.colorAt(change.sentinel);
    const [lo, hi] = change.displayWss;
    return ctx.colorscale.colorAt(Math.sqrt(Math.max(lo, 1e-4) * Math.max(hi, 1e-4)));
  }

  function applyFocalLesions(s) {
    if (!vessels || !vessels.clearAllFocal) return;
    vessels.clearAllFocal();
    const wakeCol = ctx.colorscale.colorAt(1.5);
    const stenCol = ctx.colorscale.colorAt(1000.0);
    const plaqueCol = ctx.colorscale.colorAt(1.8);
    // Apply plaque lesions first so stenosis hotspots take visual precedence on shared vessels.
    for (const h of (s.hotspots || [])) {
      if (h.kind === 'plaque' && h.vesselId) {
        vessels.setFocalEffect(h.vesselId, {
          mode: 2, tAlong: h.tAlong ?? 0.3, color: plaqueCol, wakeColor: wakeCol,
          pinchFrac: -0.18, width: 0.14,
        });
      }
    }
    for (const h of (s.hotspots || [])) {
      if (h.kind === 'stenosis' && h.vesselId) {
        vessels.setFocalEffect(h.vesselId, {
          mode: 1, tAlong: h.tAlong ?? 0.5, color: stenCol, wakeColor: wakeCol,
          pinchFrac: 0.60, width: 0.16,
        });
      }
    }
    if (flow && flow.setStenosisHotspots) {
      flow.setStenosisHotspots(s.hotspots || []);
    }
  }

  // Compose base vessel colour + precedence: focal-stenosis vessels keep their healthy baseline
  // away from the pinched throat (the shader paints the >1000 peak + post-stenotic wake locally),
  // while broadly disturbed atheroprone/tumor beds recolor smoothly.
  function compose(s) {
    const map = new Map();
    const focalStenVessels = new Set(
      (s.hotspots || []).filter((h) => h.kind === 'stenosis' && h.vesselId).map((h) => h.vesselId),
    );
    const setIfHigher = (vid, color, prec) => {
      const e = map.get(vid);
      if (!e || prec > e.prec) map.set(vid, { color, prec });
    };
    for (const ch of s.changes) {
      const col = targetColor(ch);
      const prec = ch.regime === 'extreme' ? 3 : 2;
      for (const vid of ch.vessels) {
        if (ch.regime === 'extreme' && focalStenVessels.has(vid)) {
          // Keep proximal/distal body near elevated arterial color; shader renders focal >1000 throat + wake.
          const it = vessels.items.get(vid);
          setIfHigher(vid, it ? it.baseColor : col, prec);
        } else {
          setIfHigher(vid, col, prec);
        }
      }
    }
    if (tumors) {
      const tcol = ctx.colorscale.colorAt(1.0);
      for (const vid of tumors.affectedVessels()) setIfHigher(vid, tcol, 2);
    }
    return map;
  }

  function startTweens(s) {
    applyFocalLesions(s);
    const affected = compose(s);
    tweens = [];
    for (const it of vessels.items.values()) {
      const target = affected.get(it.vessel.id);
      const to = target ? target.color : it.baseColor;
      const dimTo = (s.dim && s.id !== 'healthy' && !affected.has(it.vessel.id)) ? 0.22 : 1.0;
      tweens.push({
        u: it.mat.uniforms,
        from: it.mat.uniforms.uColor.value.clone(), to: to.clone(),
        dimFrom: it.mat.uniforms.uDim.value, dimTo,
      });
    }
    if (flow && flow.setVesselDim) {
      flow.setVesselDim(s.dim && s.id !== 'healthy' ? new Set(affected.keys()) : null, 0.14);
    }
    tweenT = 0; animating = true;
  }

  function apply(id) {
    const s = byId[id];
    if (!s || !vessels) return;
    startTweens(s);
    vessels.showHotspots(s.hotspots);
    vessels.setScenarioBeds(s.beds);
    if (s.hotspots && s.hotspots.length && (id === 'combined' || id === 'stenosis') && ctx.takeCamera('scenario-nudge') !== false) {
      const c = new THREE.Vector3();
      for (const h of s.hotspots) c.add(new THREE.Vector3(h.pos[0], h.pos[1], h.pos[2]));
      c.multiplyScalar(1 / s.hotspots.length);
      camTween = { from: ctx.controls.target.clone(), to: ctx.controls.target.clone().lerp(c, 0.42), t: 0 };
      ctx.releaseCamera('scenario-nudge');
    }
    ctx.state.activeScenarioId = id;
    current = s;
    if (onChange) onChange(s);
  }

  function reapply() { if (vessels) startTweens(current); }

  ctx.registerUpdate((dt) => {
    if (animating) {
      tweenT += dt / 0.6;
      const e = easeInOut(Math.min(tweenT, 1));
      for (const tw of tweens) {
        tw.u.uColor.value.lerpColors(tw.from, tw.to, e);
        tw.u.uDim.value = tw.dimFrom + (tw.dimTo - tw.dimFrom) * e;
      }
      if (tweenT >= 1) animating = false;
    }
    if (camTween) {
      camTween.t += dt / 0.6;
      const e = easeInOut(Math.min(camTween.t, 1));
      ctx.controls.target.lerpVectors(camTween.from, camTween.to, e);
      if (camTween.t >= 1) camTween = null;
    }
  });

  return {
    list: data.scenarios.map((s) => ({ id: s.id, label: s.label })),
    apply,
    reapply,
    current: () => current,
    setTumors(t) { tumors = t; },
    set onChange(fn) { onChange = fn; },
  };
}
