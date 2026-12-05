// vessels.js — anatomically tapered, end-capped WSS-coloured vessels, focal stenosis pinching
// with axial shear-gradient + post-stenotic recirculation coloring, eccentric plaque zones,
// soft capillary/sinusoidal beds, and hotspots.
//
// Colour fidelity invariant: at face-on tube centre in baseline mode, the shader evaluates right
// at uColor so rendered pixels match colorscale.rgbAt(meanWss) within CIEDE2000 median ΔE < 4
// (verified by tools/color-probe.mjs).
import * as THREE from 'three';

const VERT = `
attribute float aAxialT;
uniform float uPinchT;         // axial location [0..1] of focal stenosis or plaque
uniform float uPinchAmount;    // >0 pinches lumen inward (stenosis); <0 eccentric plaque bulge
uniform float uPinchWidth;     // Gaussian half-width along normalized vessel length
varying vec3 vNormalW;
varying vec3 vViewDir;
varying float vAxialT;
varying float vPinchFactor;
void main() {
  vAxialT = aAxialT;
  vec3 pos = position;
  float pf = 0.0;
  if (abs(uPinchAmount) > 0.001 && uPinchT >= 0.0) {
    float d = (aAxialT - uPinchT) / max(uPinchWidth, 0.02);
    pf = exp(-d * d);
    // Displace smoothly along the radial surface normal: inward for stenosis narrowing,
    // outward eccentric bulge for atherosclerotic plaque.
    pos -= normal * (uPinchAmount * pf);
  }
  vPinchFactor = pf;
  vec4 wp = modelMatrix * vec4(pos, 1.0);
  vNormalW = normalize(mat3(modelMatrix) * normal);
  vViewDir = normalize(cameraPosition - wp.xyz);
  gl_Position = projectionMatrix * viewMatrix * wp;
}`;

const FRAG = `
uniform vec3 uColor;
uniform vec3 uFocalColor;      // localized stenosis throat or plaque WSS color
uniform vec3 uWakeColor;       // post-stenotic low/oscillatory recirculation wake color
uniform float uFocalT;         // axial location [0..1] of focal lesion (-1 = uniform vessel)
uniform float uFocalWidth;
uniform float uFocalMode;      // 0 = uniform, 1 = focal stenosis + wake, 2 = focal plaque
uniform float uEmissive;
uniform float uOpacity;
uniform float uDim;
uniform float uHi;
varying vec3 vNormalW;
varying vec3 vViewDir;
varying float vAxialT;
varying float vPinchFactor;
void main() {
  vec3 N = normalize(vNormalW);
  vec3 V = normalize(vViewDir);
  float ndotv = clamp(dot(N, V), 0.0, 1.0);
  float fres = pow(1.0 - ndotv, 2.8);

  vec3 baseCol = uColor;
  if (uFocalMode > 0.5 && uFocalT >= 0.0) {
    float d = (vAxialT - uFocalT) / max(uFocalWidth, 0.03);
    float peak = exp(-d * d);
    if (uFocalMode < 1.5) {
      // Focal stenosis: steep pre-stenotic ramp -> >1000 dyne/cm² throat -> low/oscillatory post-stenotic wake.
      float dWake = (vAxialT - (uFocalT + uFocalWidth * 1.45)) / max(uFocalWidth * 1.25, 0.04);
      float wake = smoothstep(uFocalT + 0.01, uFocalT + uFocalWidth * 0.9, vAxialT) * exp(-dWake * dWake);
      baseCol = mix(baseCol, uWakeColor, wake * 0.85);
      baseCol = mix(baseCol, uFocalColor, peak);
    } else {
      // Focal atheroprone lesion: localized low/oscillatory shear pocket.
      baseCol = mix(baseCol, uFocalColor, peak * 0.92);
    }
  }

  // Balanced endothelial 3D shading: stays faithful to legend colour at the tube body (ndotv ~ 1)
  // while adding gentle cylindrical depth, restrained rim highlight, and subtle wet sheen.
  vec3 keyDir = normalize(vec3(0.42, -0.78, 0.52));
  float diff = max(dot(N, keyDir), 0.0);
  float spec = pow(max(dot(reflect(-keyDir, N), V), 0.0), 42.0) * 0.06;
  float shade = 0.88 + 0.11 * ndotv + 0.03 * diff;
  vec3 col = baseCol * (uEmissive * shade + fres * 0.22 + uHi) + vec3(spec) * (0.3 + 0.7 * uDim);
  col *= uDim;
  gl_FragColor = vec4(col, uOpacity);
}`;

function meanWss(v) {
  return (v.wss[0] + v.wss[1]) / 2;
}

function sampleRadius(v, t) {
  if (Array.isArray(v.radii) && v.radii.length >= 2) {
    const f = Math.max(0, Math.min(1, t)) * (v.radii.length - 1);
    const i0 = Math.floor(f);
    const i1 = Math.min(i0 + 1, v.radii.length - 1);
    const a = f - i0;
    return v.radii[i0] * (1 - a) + v.radii[i1] * a;
  }
  // Gentle physiological proximal -> distal taper when scalar radius only
  const taper = v.group === 'Venous' ? (0.84 + 0.16 * t) : (1.0 - 0.22 * t);
  return v.radius * taper;
}

/**
 * Build a variable-radius tapered tube along `curve` with smooth hemispherical end caps
 * and an `aAxialT` vertex attribute (0 at proximal start -> 1 at distal end) so the vertex
 * and fragment shaders can apply focal stenosis pinching and axial WSS gradients.
 */
function buildTaperedCappedTube(curve, v, tubularSegments, radialSegments) {
  const frames = curve.computeFrenetFrames(tubularSegments, false);
  const pts = curve.getSpacedPoints(tubularSegments);
  const capRings = 3; // smooth rounded hemispherical dome at each end

  const positions = [];
  const normals = [];
  const axialTs = [];
  const indices = [];

  const ringCount = tubularSegments + 1 + capRings * 2;
  const cols = radialSegments + 1;

  function pushRing(center, N, B, Tvec, radius, axialT, capNormalBias = 0) {
    for (let j = 0; j <= radialSegments; j++) {
      const ang = (j / radialSegments) * Math.PI * 2;
      const ca = Math.cos(ang);
      const sa = Math.sin(ang);
      const nx = ca * N.x + sa * B.x;
      const ny = ca * N.y + sa * B.y;
      const nz = ca * N.z + sa * B.z;
      positions.push(center.x + radius * nx, center.y + radius * ny, center.z + radius * nz);
      // Blend outward normal with tangent on spherical end caps
      const bx = nx * Math.cos(capNormalBias) + Tvec.x * Math.sin(capNormalBias);
      const by = ny * Math.cos(capNormalBias) + Tvec.y * Math.sin(capNormalBias);
      const bz = nz * Math.cos(capNormalBias) + Tvec.z * Math.sin(capNormalBias);
      const len = Math.hypot(bx, by, bz) || 1;
      normals.push(bx / len, by / len, bz / len);
      axialTs.push(axialT);
    }
  }

  // Start hemispherical cap (t = 0)
  const r0 = sampleRadius(v, 0);
  const pStart = pts[0], tStart = frames.tangents[0], nStart = frames.normals[0], bStart = frames.binormals[0];
  for (let k = capRings; k >= 1; k--) {
    const phi = (k / capRings) * (Math.PI * 0.5);
    const c = pStart.clone().addScaledVector(tStart, -Math.sin(phi) * r0 * 0.72);
    pushRing(c, nStart, bStart, tStart, Math.max(0.002, Math.cos(phi) * r0), 0.0, -phi);
  }

  // Main variable-radius vessel body
  for (let i = 0; i <= tubularSegments; i++) {
    const t = i / tubularSegments;
    const r = sampleRadius(v, t);
    pushRing(pts[i], frames.normals[i], frames.binormals[i], frames.tangents[i], r, t, 0);
  }

  // End hemispherical cap (t = 1)
  const r1 = sampleRadius(v, 1);
  const pEnd = pts[tubularSegments], tEnd = frames.tangents[tubularSegments],
        nEnd = frames.normals[tubularSegments], bEnd = frames.binormals[tubularSegments];
  for (let k = 1; k <= capRings; k++) {
    const phi = (k / capRings) * (Math.PI * 0.5);
    const c = pEnd.clone().addScaledVector(tEnd, Math.sin(phi) * r1 * 0.72);
    pushRing(c, nEnd, bEnd, tEnd, Math.max(0.002, Math.cos(phi) * r1), 1.0, phi);
  }

  for (let r = 0; r < ringCount - 1; r++) {
    for (let j = 0; j < radialSegments; j++) {
      const a = r * cols + j;
      const b = (r + 1) * cols + j;
      const c = (r + 1) * cols + (j + 1);
      const d = r * cols + (j + 1);
      indices.push(a, b, d, b, c, d);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geo.setAttribute('aAxialT', new THREE.Float32BufferAttribute(axialTs, 1));
  geo.setIndex(indices);
  return geo;
}

function glowTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.28, 'rgba(255,240,210,0.85)');
  grad.addColorStop(0.65, 'rgba(255,180,120,0.22)');
  grad.addColorStop(1, 'rgba(255,180,120,0)');
  g.fillStyle = grad; g.fillRect(0, 0, 64, 64);
  const t = new THREE.Texture(c); t.needsUpdate = true; return t;
}

function softDotTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 32;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  grad.addColorStop(0, 'rgba(255,255,255,0.95)');
  grad.addColorStop(0.45, 'rgba(255,255,255,0.45)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad; g.fillRect(0, 0, 32, 32);
  const t = new THREE.Texture(c); t.needsUpdate = true; return t;
}

const HOTSPOT_COLORS = {
  plaque: new THREE.Color(1.0, 0.85, 0.25),
  stenosis: new THREE.Color(1.0, 0.22, 0.30),
  tumor: new THREE.Color(0.92, 0.32, 0.96),
};

export function buildBed(ctx, spec, wss, seed = 1337) {
  const { THREE: T, colorscale } = ctx;
  const n = 260;
  const pos = new Float32Array(n * 3);
  const col = new Float32Array(n * 3);
  const base = colorscale.colorAt(wss);
  const rnd = () => { seed = (seed * 9301 + 49297) % 233280; return seed / 233280; };
  const [cx, cy, cz] = spec.center; const [sx, sy, sz] = spec.spread;
  for (let i = 0; i < n; i++) {
    const theta = rnd() * Math.PI * 2, phi = Math.acos(2 * rnd() - 1), r = Math.cbrt(rnd());
    pos[i * 3] = cx + r * sx * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = cy + r * sy * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = cz + r * sz * Math.cos(phi);
    const j = 0.82 + rnd() * 0.36;
    col[i * 3] = Math.min(1, base.r * j);
    col[i * 3 + 1] = Math.min(1, base.g * j);
    col[i * 3 + 2] = Math.min(1, base.b * j);
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.BufferAttribute(pos, 3));
  geo.setAttribute('color', new T.BufferAttribute(col, 3));
  const mat = new T.PointsMaterial({
    size: 1.5, map: softDotTexture(), vertexColors: true,
    transparent: true, opacity: 0.78, depthWrite: false, blending: T.AdditiveBlending,
  });
  return new T.Points(geo, mat);
}

export function buildVasculature(ctx, data) {
  const { THREE: T, scene, colorscale } = ctx;
  const group = new T.Group();
  const pickGroup = new T.Group();
  const items = new Map();
  const pickables = [];

  for (const v of data.vessels) {
    const pts = v.path.map((p) => new T.Vector3(p[0], p[1], p[2]));
    const curve = new T.CatmullRomCurve3(pts, false, 'centripetal');
    const tubular = Math.max(40, Math.min(104, pts.length * 9));
    const radial = v.radius > 0.55 ? 14 : 10;
    const geo = buildTaperedCappedTube(curve, v, tubular, radial);
    const baseColor = colorscale.colorAt(meanWss(v));
    const mat = new T.ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: FRAG,
      uniforms: {
        uColor: { value: baseColor.clone() },
        uFocalColor: { value: baseColor.clone() },
        uWakeColor: { value: colorscale.colorAt(1.5) },
        uFocalT: { value: -1.0 },
        uFocalWidth: { value: 0.12 },
        uFocalMode: { value: 0.0 },
        uPinchT: { value: -1.0 },
        uPinchAmount: { value: 0.0 },
        uPinchWidth: { value: 0.09 },
        uEmissive: { value: 1.0 },
        uOpacity: { value: 1.0 },
        uDim: { value: 1.0 },
        uHi: { value: 0.0 },
      },
    });
    const mesh = new T.Mesh(geo, mat);
    mesh.userData = {
      kind: 'vessel', id: v.id, name: v.name, wss: v.wss, regime: v.regime,
      note: v.note, group: v.group, provenance: v.provenance, source: v.source,
      citations: v.citations || [], shearRate: v.shearRate || null,
    };
    group.add(mesh);
    items.set(v.id, { mesh, mat, baseColor, vessel: v, curve });

    // Invisible fat pick-proxy so thin vessels (arterioles, lymphatics, coronaries) are easily hoverable.
    const pradius = Math.max(v.radius * 2.2, 0.55);
    const pgeo = new T.TubeGeometry(curve, Math.max(20, Math.floor(tubular / 2)), pradius, 6, false);
    const pmat = new T.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
    const pmesh = new T.Mesh(pgeo, pmat);
    pmesh.userData = mesh.userData;
    pickGroup.add(pmesh);
    pickables.push(pmesh);
  }

  // Default sinusoidal beds.
  const bedGroup = new T.Group();
  for (const b of data.beds) {
    const bed = buildBed(ctx, b, meanWss(b));
    bed.userData = { kind: 'bed', name: b.name, wss: b.wss, regime: b.regime, note: b.note, citations: b.citations || [] };
    bedGroup.add(bed);
  }
  group.add(bedGroup);
  scene.add(group);
  scene.add(pickGroup);

  // ── Hotspot layer (glowing sprite + 3D pulsing marker ring) ──
  const tex = glowTexture();
  const hotspotGroup = new T.Group();
  scene.add(hotspotGroup);
  const hotspotSprites = [];
  function showHotspots(list) {
    while (hotspotGroup.children.length) hotspotGroup.remove(hotspotGroup.children[0]);
    hotspotSprites.length = 0;
    for (const h of (list || [])) {
      const color = HOTSPOT_COLORS[h.kind] || new T.Color(1, 0.8, 0.3);
      const smat = new T.SpriteMaterial({
        map: tex, color, transparent: true, opacity: 0.92, depthWrite: false, blending: T.AdditiveBlending,
      });
      const sp = new T.Sprite(smat);
      sp.position.set(h.pos[0], h.pos[1], h.pos[2]);
      sp.scale.setScalar(h.kind === 'stenosis' ? 6.5 : 5.0);
      hotspotGroup.add(sp);
      hotspotSprites.push(sp);
    }
  }
  ctx.registerUpdate((dt, t) => {
    for (let i = 0; i < hotspotSprites.length; i++) {
      const s = 1 + Math.sin(t * 3.2 + i) * 0.16;
      hotspotSprites[i].material.opacity = 0.68 + Math.sin(t * 3.2 + i) * 0.24;
      const base = hotspotSprites[i].userData.base || (hotspotSprites[i].userData.base = hotspotSprites[i].scale.x);
      hotspotSprites[i].scale.setScalar(base * s);
    }
  });

  // ── Scenario bed layer ──
  const scenarioBedGroup = new T.Group();
  scene.add(scenarioBedGroup);
  function setScenarioBeds(beds) {
    while (scenarioBedGroup.children.length) scenarioBedGroup.remove(scenarioBedGroup.children[0]);
    for (const b of (beds || [])) {
      const bed = buildBed(ctx, b, b.representativeWss || 1.0);
      scenarioBedGroup.add(bed);
    }
  }

  let highlighted = null;
  return {
    group, items, pickables,
    getBaseColor: (id) => items.get(id)?.baseColor,
    setVesselColor(id, color) { const it = items.get(id); if (it) it.mat.uniforms.uColor.value.copy(color); },
    setVesselDim(id, factor) { const it = items.get(id); if (it) it.mat.uniforms.uDim.value = factor; },
    setAllDim(factor) { for (const it of items.values()) it.mat.uniforms.uDim.value = factor; },
    setFocalEffect(id, { mode = 0, tAlong = -1, color = null, wakeColor = null, pinchFrac = 0, width = 0.11 } = {}) {
      const it = items.get(id);
      if (!it) return;
      const u = it.mat.uniforms;
      u.uFocalMode.value = mode;
      u.uFocalT.value = tAlong;
      u.uFocalWidth.value = width;
      u.uPinchT.value = tAlong;
      const localR = sampleRadius(it.vessel, Math.max(0, Math.min(1, tAlong)));
      u.uPinchAmount.value = localR * pinchFrac;
      u.uPinchWidth.value = width * 0.78;
      if (color) u.uFocalColor.value.copy(color);
      if (wakeColor) u.uWakeColor.value.copy(wakeColor);
    },
    clearAllFocal() {
      for (const it of items.values()) {
        const u = it.mat.uniforms;
        u.uFocalMode.value = 0.0;
        u.uFocalT.value = -1.0;
        u.uPinchT.value = -1.0;
        u.uPinchAmount.value = 0.0;
      }
    },
    setVesselFocus(focusIds, ghostOpacity = 0.14) {
      for (const [id, it] of items.entries()) {
        const keep = !focusIds || focusIds.has(id);
        it.mat.transparent = !keep;
        it.mat.depthWrite = keep;
        it.mat.uniforms.uOpacity.value = keep ? 1.0 : ghostOpacity;
        it.mat.uniforms.uDim.value = keep ? 1.0 : 0.45;
        it.mat.needsUpdate = true;
      }
    },
    clearVesselFocus() {
      for (const it of items.values()) {
        it.mat.transparent = false;
        it.mat.depthWrite = true;
        it.mat.uniforms.uOpacity.value = 1.0;
        it.mat.uniforms.uDim.value = 1.0;
        it.mat.needsUpdate = true;
      }
    },
    resetColors() {
      this.clearAllFocal();
      this.clearVesselFocus();
      for (const it of items.values()) {
        it.mat.uniforms.uColor.value.copy(it.baseColor);
        it.mat.uniforms.uDim.value = 1;
      }
    },
    recomputeColors() {
      const wake = colorscale.colorAt(1.5);
      for (const it of items.values()) {
        it.baseColor = colorscale.colorAt(meanWss(it.vessel));
        it.mat.uniforms.uColor.value.copy(it.baseColor);
        it.mat.uniforms.uWakeColor.value.copy(wake);
      }
    },
    highlight(id) {
      if (highlighted && items.get(highlighted)) items.get(highlighted).mat.uniforms.uHi.value = 0;
      highlighted = id;
      if (id && items.get(id)) items.get(id).mat.uniforms.uHi.value = 0.65;
    },
    showHotspots, setScenarioBeds,
  };
}
