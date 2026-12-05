// flow.js — high-resolution GPU stateless particle flow with cardiac-pulsatile arterial
// waveforms, parabolic Poiseuille velocity profiles, shear-driven margination, and focal
// stenotic jet acceleration + post-stenotic recirculation swirl.
//
// Physics is physically-motivated and illustrative (not a validated CFD solve; labeled in-app).
import * as THREE from 'three';

const MAX_SAMPLES = 128;
const TIERS = { off: 0, low: 10000, med: 36000, high: 90000 };
const FLOOR = 3000;

function meanWss(v) { return (v.wss[0] + v.wss[1]) / 2; }

const VERT = /* glsl */`
in float aVessel; in float aSeed; in float aAngle; in float aRadialSeed;
uniform sampler2D uCenterline; uniform sampler2D uMeta; uniform sampler2D uMeta2;
uniform float uTime, uPulsePhase, uSpeedScale, uSizeScale, uPixelRatio, uMaxPointSize, uStreak;
out float vStop; out float vAlpha; out float vFast;
out vec2 vDir;

vec3 sampleCenter(int v, float s) {
  int i0 = int(floor(s));
  int i1 = min(i0 + 1, ${MAX_SAMPLES} - 1);
  float f = s - float(i0);
  vec3 p0 = texelFetch(uCenterline, ivec2(i0, v), 0).xyz;
  vec3 p1 = texelFetch(uCenterline, ivec2(i1, v), 0).xyz;
  return mix(p0, p1, f);
}

void main() {
  int v = int(aVessel + 0.5);
  vec4 m  = texelFetch(uMeta,  ivec2(0, v), 0);  // (radius, wssStop, baseSpeed, disturbance)
  vec4 m2 = texelFetch(uMeta2, ivec2(0, v), 0);  // (pulsatileFlag, stenosisT, stenosisActive, dimFactor)
  float radius = m.x, wssStop = m.y, baseSpeed = m.z, disturb = m.w;
  float isArterial = m2.x, stenT = m2.y, stenOn = m2.z, dimFactor = m2.w;
  vStop = wssStop;

  // Parabolic Poiseuille profile (0.18 wall floor for visual legibility; true no-slip is 0).
  float prof = 0.18 + 0.82 * (1.0 - aRadialSeed * aRadialSeed);
  // Cardiac systolic/diastolic pulsatile modulation for arteries/arterioles (steady for veins/lymphatics).
  float pulseMod = mix(1.0, 0.78 + 0.44 * uPulsePhase, isArterial);
  float speed = baseSpeed * uSpeedScale * prof * pulseMod;
  float t = fract(aSeed + uTime * speed);

  // Focal stenosis jet compression & post-stenotic shear coloring.
  float localRadius = radius;
  if (stenOn > 0.5 && stenT >= 0.0) {
    float d = (t - stenT) / 0.075;
    float pinch = exp(-d * d);
    localRadius *= (1.0 - 0.56 * pinch);
    // Boost apparent shear color inside stenotic throat & cool in post-stenotic recirculation wake
    float dWake = (t - (stenT + 0.14)) / 0.11;
    float wake = smoothstep(stenT + 0.01, stenT + 0.08, t) * exp(-dWake * dWake);
    vStop = mix(vStop, 0.25, wake * 0.7);
    vStop = mix(vStop, 1.0, pinch);
    prof = mix(prof, 1.35, pinch);
  }

  // Shear-driven margination: in LOW shear, particles drift outward toward the endothelium.
  float marg = clamp(1.0 - 1.35 * vStop, 0.0, 1.0);
  float rEff = mix(aRadialSeed, 0.96, marg * t);

  float s = t * float(${MAX_SAMPLES} - 1);
  vec3 pos = sampleCenter(v, s);
  vec3 pa = sampleCenter(v, clamp(s - 1.0, 0.0, float(${MAX_SAMPLES} - 1)));
  vec3 pb = sampleCenter(v, clamp(s + 1.0, 0.0, float(${MAX_SAMPLES} - 1)));
  vec3 T = normalize(pb - pa + vec3(1e-5));
  vec3 up = abs(T.z) > 0.99 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 0.0, 1.0);
  vec3 N = normalize(cross(up, T));
  vec3 B = cross(T, N);
  vec3 offset = rEff * localRadius * 0.88 * (cos(aAngle) * N + sin(aAngle) * B);

  // Schematic helical swirl in disturbed tumor/post-stenotic zones.
  float swirlAmp = disturb > 0.5 ? 0.36 : 0.0;
  if (stenOn > 0.5 && stenT >= 0.0 && t > stenT + 0.02 && t < stenT + 0.28) {
    swirlAmp = max(swirlAmp, 0.45 * smoothstep(stenT + 0.28, stenT + 0.08, t));
  }
  if (swirlAmp > 0.01) {
    float sw = sin(uTime * 3.4 + t * 14.0 + aAngle);
    offset += (swirlAmp * localRadius) * sw * (sin(aAngle) * N - cos(aAngle) * B);
  }

  vAlpha = smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.95, 1.0, t)) * dimFactor;
  vFast = clamp(prof, 0.0, 1.35);

  vec4 mv = modelViewMatrix * vec4(pos + offset, 1.0);
  gl_Position = projectionMatrix * mv;

  vec4 clipAhead = projectionMatrix * (modelViewMatrix * vec4(pos + offset + T, 1.0));
  vec2 here = gl_Position.xy / max(gl_Position.w, 1e-4);
  vec2 ahead = clipAhead.xy / max(clipAhead.w, 1e-4);
  vec2 dVec = ahead - here;
  vDir = length(dVec) > 1e-6 ? normalize(dVec) : vec2(1.0, 0.0);

  gl_PointSize = clamp(uSizeScale * uPixelRatio * uStreak / -mv.z, 1.0, uMaxPointSize);
}`;

const FRAG = /* glsl */`
precision highp float;
in float vStop; in float vAlpha; in float vFast; in vec2 vDir;
uniform sampler2D uColorLUT; uniform float uParticleAlpha, uStreak;
out vec4 fragColor;
void main() {
  vec2 c = gl_PointCoord - 0.5;
  vec2 dir = normalize(vDir);
  vec2 local = vec2(dot(c, dir), dot(c, vec2(-dir.y, dir.x)));
  local.x /= uStreak;
  float d = dot(local, local) * 4.0;
  if (d > 1.0) discard;

  vec3 col = texture(uColorLUT, vec2(clamp(vStop, 0.0, 1.0), 0.5)).rgb;
  float halo = exp(-d * 2.4) * smoothstep(1.0, 0.05, d);
  float core = exp(-d * 8.5) * (0.38 + 0.62 * min(vFast, 1.0));
  vec3 lit = mix(col, mix(col, vec3(1.0), 0.68), core);

  float a = (halo * 0.48 + core * 0.58) * vAlpha * uParticleAlpha;
  fragColor = vec4(lit * (1.0 + core * 0.24), a);
}`;

export function buildFlow(ctx, data) {
  const { THREE: T, scene, colorscale } = ctx;
  const nV = data.vessels.length;
  const idIndex = new Map(data.vessels.map((v, i) => [v.id, i]));

  const cl = new Float32Array(MAX_SAMPLES * nV * 4);
  const meta = new Float32Array(nV * 4);
  const meta2 = new Float32Array(nV * 4);
  const lengthFactor = new Float32Array(nV);

  for (let vi = 0; vi < nV; vi++) {
    const vsl = data.vessels[vi];
    const pts = vsl.path.map((p) => new T.Vector3(p[0], p[1], p[2]));
    const curve = new T.CatmullRomCurve3(pts, false, 'centripetal');
    const sp = curve.getSpacedPoints(MAX_SAMPLES - 1);
    for (let i = 0; i < MAX_SAMPLES; i++) {
      const o = (vi * MAX_SAMPLES + i) * 4;
      cl[o] = sp[i].x; cl[o + 1] = sp[i].y; cl[o + 2] = sp[i].z; cl[o + 3] = 1;
    }
    const stop = colorscale.wssToStop(meanWss(vsl));
    const lengthUnits = Math.max(curve.getLength(), 1e-3);
    const unitsPerSecond = 5 + 34 * stop;
    const baseSpeed = Math.min(unitsPerSecond / lengthUnits, 0.9);
    meta[vi * 4] = vsl.radius;
    meta[vi * 4 + 1] = stop;
    meta[vi * 4 + 2] = baseSpeed;
    meta[vi * 4 + 3] = 0;
    const isArterial = (vsl.group === 'Arterial' || vsl.group === 'Arteriolar') ? 1.0 : 0.0;
    meta2[vi * 4] = isArterial;
    meta2[vi * 4 + 1] = -1.0;
    meta2[vi * 4 + 2] = 0.0;
    meta2[vi * 4 + 3] = 1.0;
    lengthFactor[vi] = Math.max(0.32, Math.min(1.15, lengthUnits / 55));
  }

  const centerlineTex = new T.DataTexture(cl, MAX_SAMPLES, nV, T.RGBAFormat, T.FloatType);
  centerlineTex.minFilter = centerlineTex.magFilter = T.NearestFilter; centerlineTex.needsUpdate = true;
  const metaTex = new T.DataTexture(meta, 1, nV, T.RGBAFormat, T.FloatType);
  metaTex.minFilter = metaTex.magFilter = T.NearestFilter; metaTex.needsUpdate = true;
  const meta2Tex = new T.DataTexture(meta2, 1, nV, T.RGBAFormat, T.FloatType);
  meta2Tex.minFilter = meta2Tex.magFilter = T.NearestFilter; meta2Tex.needsUpdate = true;

  function buildLUT() {
    const lut = new Uint8Array(256 * 4);
    for (let i = 0; i < 256; i++) {
      const [r, g, b] = colorscale.rgbAtStop(i / 255);
      lut[i * 4] = r; lut[i * 4 + 1] = g; lut[i * 4 + 2] = b; lut[i * 4 + 3] = 255;
    }
    return lut;
  }
  const colorLUT = new T.DataTexture(buildLUT(), 256, 1, T.RGBAFormat, T.UnsignedByteType);
  colorLUT.minFilter = colorLUT.magFilter = T.LinearFilter; colorLUT.needsUpdate = true;

  const N = TIERS.high;
  const aVessel = new Float32Array(N), aSeed = new Float32Array(N);
  const aAngle = new Float32Array(N), aRadialSeed = new Float32Array(N);
  const pos = new Float32Array(N * 3);
  let totalW = 0; for (let i = 0; i < nV; i++) totalW += lengthFactor[i];
  const frac = Array.from(lengthFactor, (w) => w / totalW);
  const emitted = new Float32Array(nV);
  for (let i = 0; i < N; i++) {
    let best = 0, bestScore = -Infinity;
    for (let v = 0; v < nV; v++) {
      const sc = frac[v] * (i + 1) - emitted[v];
      if (sc > bestScore) { bestScore = sc; best = v; }
    }
    emitted[best]++;
    aVessel[i] = best;
    aSeed[i] = Math.random();
    aAngle[i] = Math.random() * Math.PI * 2;
    aRadialSeed[i] = Math.sqrt(Math.random());
  }

  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.BufferAttribute(pos, 3));
  geo.setAttribute('aVessel', new T.BufferAttribute(aVessel, 1));
  geo.setAttribute('aSeed', new T.BufferAttribute(aSeed, 1));
  geo.setAttribute('aAngle', new T.BufferAttribute(aAngle, 1));
  geo.setAttribute('aRadialSeed', new T.BufferAttribute(aRadialSeed, 1));

  const uniforms = {
    uCenterline: { value: centerlineTex },
    uMeta: { value: metaTex },
    uMeta2: { value: meta2Tex },
    uColorLUT: { value: colorLUT },
    uTime: { value: 0 },
    uPulsePhase: { value: 0.5 },
    uSpeedScale: { value: 1 },
    uSizeScale: { value: 215 },
    uPixelRatio: { value: ctx.renderer.getPixelRatio() },
    uMaxPointSize: { value: 28 },
    uParticleAlpha: { value: 0.85 },
    uStreak: { value: 2.6 },
  };
  const mat = new T.ShaderMaterial({
    glslVersion: T.GLSL3, vertexShader: VERT, fragmentShader: FRAG, uniforms,
    transparent: true, blending: T.AdditiveBlending, depthTest: true, depthWrite: false,
  });
  const points = new T.Points(geo, mat);
  points.frustumCulled = false;
  scene.add(points);

  let tier = (ctx.coarsePointer || ctx.lowMemory) ? 'off' : 'med';
  let ceiling = TIERS[tier];
  let current = ceiling;
  function applyCount() {
    points.visible = tier !== 'off' && current > 0;
    geo.setDrawRange(0, Math.max(0, Math.min(current, N)));
    uniforms.uParticleAlpha.value = current > 0
      ? (0.85 / Math.sqrt(current / 9000)) / uniforms.uStreak.value : 0;
    ctx.state.particleCount = points.visible ? current : 0;
  }
  applyCount();

  const disturbBy = new Map();
  function recomputeDisturb() {
    const on = new Set();
    for (const set of disturbBy.values()) for (const id of set) on.add(id);
    for (let v = 0; v < nV; v++) meta[v * 4 + 3] = 0;
    for (const id of on) { const v = idIndex.get(id); if (v != null) meta[v * 4 + 3] = 1; }
    metaTex.needsUpdate = true;
  }

  let govAccum = 0;
  ctx.registerUpdate((dt, elapsed) => {
    uniforms.uTime.value = elapsed;
    uniforms.uPulsePhase.value = ctx.state.cardiacPulse || 0;
    govAccum += dt;
    if (govAccum >= 0.5) {
      govAccum = 0;
      const fps = ctx.state.fps || 0;
      if (tier !== 'off') {
        if (fps > 0 && fps < 28) current = Math.max(FLOOR, Math.floor(current * 0.7));
        else if (fps > 52 && current < ceiling) current = Math.min(ceiling, Math.ceil(current * 1.15));
        applyCount();
      }
    }
  });

  return {
    group: points,
    setEnabled(on) { tier = on ? (tier === 'off' ? 'med' : tier) : 'off'; ceiling = TIERS[tier]; current = ceiling; applyCount(); },
    isEnabled() { return points.visible && tier !== 'off'; },
    setDensity(t) { tier = (t in TIERS) ? t : 'med'; ceiling = TIERS[tier]; current = ceiling; applyCount(); colorLUT.needsUpdate = true; },
    getDensity() { return tier; },
    setSpeedScale(s) { uniforms.uSpeedScale.value = s; },
    requestPerfRelief() { if (tier !== 'off') { current = Math.max(FLOOR, Math.floor(current * 0.6)); applyCount(); } },
    refreshColorLUT() { colorLUT.image.data.set(buildLUT()); colorLUT.needsUpdate = true; },
    setColorblind() { colorscale && this.refreshColorLUT(); },
    setPixelRatio(r) { uniforms.uPixelRatio.value = r; },
    setStreak(v) { uniforms.uStreak.value = Math.max(1, v); },
    getStreak() { return uniforms.uStreak.value; },
    setDisturbedVessels(source, idSet) { disturbBy.set(source, new Set(idSet || [])); recomputeDisturb(); },
    getDisturbedCount() { let n = 0; for (let v = 0; v < nV; v++) if (meta[v * 4 + 3] > 0.5) n++; return n; },
    setStenosisHotspots(hotspots) {
      for (let v = 0; v < nV; v++) { meta2[v * 4 + 1] = -1.0; meta2[v * 4 + 2] = 0.0; }
      for (const h of (hotspots || [])) {
        if (h.kind !== 'stenosis') continue;
        const v = idIndex.get(h.vesselId);
        if (v != null) { meta2[v * 4 + 1] = h.tAlong ?? 0.5; meta2[v * 4 + 2] = 1.0; }
      }
      meta2Tex.needsUpdate = true;
    },
    setVesselDim(activeIds, dimValue = 0.18) {
      for (let v = 0; v < nV; v++) meta2[v * 4 + 3] = activeIds ? dimValue : 1.0;
      if (activeIds) {
        for (const id of activeIds) {
          const v = idIndex.get(id);
          if (v != null) meta2[v * 4 + 3] = 1.0;
        }
      }
      meta2Tex.needsUpdate = true;
    },
  };
}
