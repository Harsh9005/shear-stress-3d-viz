// anatomy.js — realistic human anatomy: smoothed BodyParts3D skin surface, thoracic rib cage,
// named organs, and beating anatomical heart (CC BY-SA 2.1 Japan; see docs/assets/anatomy/LICENSE).
//
// Uses a refined clinical-atlas Fresnel translucency shader with a soft cutaway window edge
// over the anterior thorax/abdomen so vascular WSS remains the dominant visual signal while
// the body reads cleanly up close.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const ASSETS = 'assets/anatomy/';

const LIGHT_DIRS = `
  const vec3 KEY  = normalize(vec3( 0.42, -0.78,  0.52));
  const vec3 FILL = normalize(vec3(-0.68, -0.32,  0.18));
  const vec3 RIM  = normalize(vec3( 0.12,  0.86, -0.30));
`;

const TISSUE_VERT = `
varying vec3 vNormalW;
varying vec3 vViewDir;
varying vec3 vWorldPos;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  vNormalW = normalize(mat3(modelMatrix) * normal);
  vViewDir = normalize(cameraPosition - wp.xyz);
  gl_Position = projectionMatrix * viewMatrix * wp;
}`;

const TISSUE_FRAG = `
uniform vec3 uColor;
uniform vec3 uRimTint;
uniform float uOpacity;
uniform float uFresnel;
uniform float uAmbient;
uniform float uSpecular;
uniform float uCutRim;     // >0 highlights the anterior cutaway window edge on the skin
varying vec3 vNormalW;
varying vec3 vViewDir;
varying vec3 vWorldPos;
${LIGHT_DIRS}
void main() {
  vec3 V = normalize(vViewDir);
  vec3 N = normalize(vNormalW);
  if (dot(N, V) < 0.0) N = -N;

  float key  = max(dot(N, KEY), 0.0);
  float fill = max(dot(N, FILL), 0.0) * 0.42;
  float rim  = max(dot(N, RIM), 0.0) * 0.34;
  float ndotv = clamp(dot(N, V), 0.0, 1.0);
  float fres = pow(1.0 - ndotv, 2.3);

  vec3 lit = uColor * (uAmbient + key * 0.86 + fill) + uRimTint * (rim + fres * 0.45);
  float spec = pow(max(dot(reflect(-KEY, N), V), 0.0), 34.0) * uSpecular;
  lit += vec3(spec);

  float alpha = clamp(uOpacity + fres * uFresnel, 0.0, 0.96);

  // Crisp subtle edge highlight around the torso cutaway boundary so the anatomical window reads clearly.
  if (uCutRim > 0.5) {
    float dy = abs(vWorldPos.y - (-1.5));
    float dzTop = abs(vWorldPos.z - 46.0);
    float dzBot = abs(vWorldPos.z - (-14.0));
    bool nearY = dy < 1.1 && vWorldPos.z >= -15.0 && vWorldPos.z <= 47.0;
    bool nearZ = (dzTop < 1.1 || dzBot < 1.1) && vWorldPos.y <= -0.5;
    if (nearY || nearZ) {
      float edge = nearY ? (1.0 - dy / 1.1) : (1.0 - min(dzTop, dzBot) / 1.1);
      lit += vec3(0.24, 0.52, 0.68) * edge * 0.42;
      alpha = clamp(alpha + edge * 0.16, 0.0, 0.85);
    }
  }
  gl_FragColor = vec4(lit, alpha);
}`;

function tissueMaterial({
  color, rimTint = 0x8aa8d0, opacity, fresnel = 0.50, ambient = 0.30, specular = 0.24,
  clippingPlanes = null, depthWrite = false, side = THREE.DoubleSide, cutRim = 0.0,
}) {
  const mat = new THREE.ShaderMaterial({
    vertexShader: TISSUE_VERT,
    fragmentShader: TISSUE_FRAG,
    uniforms: {
      uColor: { value: new THREE.Color(color) },
      uRimTint: { value: new THREE.Color(rimTint) },
      uOpacity: { value: opacity },
      uFresnel: { value: fresnel },
      uAmbient: { value: ambient },
      uSpecular: { value: specular },
      uCutRim: { value: cutRim },
    },
    transparent: true,
    side,
    depthWrite,
  });
  if (clippingPlanes) {
    mat.clippingPlanes = clippingPlanes;
    mat.clipIntersection = true;
  }
  return mat;
}

// Muted anatomical-atlas organ tones so saturated WSS colors on vessels stay the sole data channel.
const ORGAN_STYLE = {
  brain:        { color: 0xbfa0ab, rim: 0xd8bfc8, opacity: 0.24, label: 'Brain' },
  right_lung:   { color: 0xa67a88, rim: 0xc29aa6, opacity: 0.15, label: 'R. Lung' },
  left_lung:    { color: 0xa67a88, rim: 0xc29aa6, opacity: 0.15, label: 'L. Lung' },
  liver:        { color: 0x7c4036, rim: 0xa66254, opacity: 0.30, label: 'Liver' },
  spleen:       { color: 0x6b3648, rim: 0x95586d, opacity: 0.32, label: 'Spleen' },
  pancreas:     { color: 0xb09464, rim: 0xcfb88c, opacity: 0.28, label: 'Pancreas' },
  right_kidney: { color: 0x8b483d, rim: 0xb36b5e, opacity: 0.34, label: 'R. Kidney' },
  left_kidney:  { color: 0x8b483d, rim: 0xb36b5e, opacity: 0.34, label: 'L. Kidney' },
};

// Cool clinical studio-glass skin silhouette (replaces muddy brown faceting).
const BODY_COLOR = 0xa9bed8;
const BODY_RIM = 0x76b8d8;
const RIBCAGE_COLOR = 0xcfd9e6;
const HEART_COLOR = 0x992b28;

function makeCutaway(yCut, zTop, zBottom) {
  return [
    new THREE.Plane(new THREE.Vector3(0, 1, 0), -yCut),
    new THREE.Plane(new THREE.Vector3(0, 0, 1), -zTop),
    new THREE.Plane(new THREE.Vector3(0, 0, -1), zBottom),
  ];
}

export function createAnatomy(ctx, data) {
  const { THREE: T, scene, renderer } = ctx;
  const notes = new Map((data && data.organs ? data.organs : []).map((o) => [o.id || o.name, o.note]));
  renderer.localClippingEnabled = true;

  const group = new T.Group();
  group.name = 'anatomy';
  scene.add(group);

  const cutaway = makeCutaway(-1.5, 46, -14);
  const pickables = [];
  const state = {
    body: null, ribcage: null, organs: new Map(), heart: null,
    loaded: false, cutaway: true, cardiacPulse: 0,
  };

  const bodyMaterial = tissueMaterial({
    color: BODY_COLOR, rimTint: BODY_RIM, opacity: 0.028, fresnel: 0.24, ambient: 0.32, specular: 0.14,
    side: T.FrontSide, clippingPlanes: cutaway, cutRim: 1.0,
  });

  const ribcageMaterial = tissueMaterial({
    color: RIBCAGE_COLOR, rimTint: 0xdbe6f4, opacity: 0.075, fresnel: 0.22, ambient: 0.35, specular: 0.20,
    side: T.FrontSide, depthWrite: false,
  });

  const loader = new GLTFLoader();
  const load = (file) => new Promise((resolve, reject) => {
    loader.load(ASSETS + file, (gltf) => resolve(gltf), undefined, (err) => reject(err));
  });

  function meshesOf(gltf) {
    const out = [];
    gltf.scene.traverse((o) => { if (o.isMesh) out.push(o); });
    return out;
  }

  function addBody(gltf) {
    meshesOf(gltf).forEach((o) => {
      o.geometry.computeVertexNormals();
      o.material = bodyMaterial;
      o.renderOrder = -3;
      o.userData = { kind: 'body', name: 'Body surface' };
      state.body = o;
      group.add(o);
    });
  }

  function addRibcage(gltf) {
    const rcGroup = new T.Group();
    rcGroup.name = 'ribcage';
    meshesOf(gltf).forEach((o) => {
      o.geometry.computeVertexNormals();
      o.material = ribcageMaterial;
      o.renderOrder = -1;
      o.userData = { kind: 'skeleton', name: 'Thoracic rib cage' };
      rcGroup.add(o);
    });
    rcGroup.visible = false;
    state.ribcage = rcGroup;
    group.add(rcGroup);
  }

  function addOrgans(gltf) {
    meshesOf(gltf).forEach((o) => {
      const key = (o.name || '').replace(/[^a-z_]/gi, '').toLowerCase();
      const style = ORGAN_STYLE[key] || ORGAN_STYLE[o.parent?.name] || null;
      if (!style) return;
      o.geometry.computeVertexNormals();
      o.material = tissueMaterial({
        color: style.color, rimTint: style.rim, opacity: style.opacity, fresnel: 0.36, specular: 0.28,
      });
      o.renderOrder = 8;
      o.userData = {
        kind: 'organ', id: key, name: style.label,
        note: notes.get(key) || notes.get(style.label) || '',
      };
      state.organs.set(key, o);
      pickables.push(o);
      group.add(o);
    });
  }

  function addHeart(gltf) {
    const mat = tissueMaterial({
      color: HEART_COLOR, rimTint: 0xd96660, opacity: 0.68, fresnel: 0.28, ambient: 0.34, specular: 0.36,
      depthWrite: true,
    });
    meshesOf(gltf).forEach((o) => {
      o.geometry.computeVertexNormals();
      o.material = mat;
      o.renderOrder = 5;
      o.userData = {
        kind: 'organ', id: 'heart', name: 'Heart',
        note: notes.get('heart') || 'Pumps the entire cardiac output through this landscape',
      };
      state.heart = o;
      pickables.push(o);
      group.add(o);
    });
    if (state.heart) {
      state.heart.userData.baseScale = state.heart.scale.clone();
      state.heart.userData.material = mat;
    }
  }

  const ready = Promise.allSettled([
    load('body.glb').then(addBody),
    load('organs.glb').then(addOrgans),
    load('heart.glb').then(addHeart),
    load('ribcage.glb').then(addRibcage),
  ]).then((results) => {
    const failed = results.filter((r) => r.status === 'rejected');
    if (failed.length) {
      console.warn('[anatomy] %d of 4 assets failed to load; continuing without them',
        failed.length, failed.map((f) => f.reason && f.reason.message));
    }
    state.loaded = results.some((r) => r.status === 'fulfilled');
    if (ctx.onAnatomyReady) ctx.onAnatomyReady(api);
    return state.loaded;
  });

  // Physiological cardiac cycle (~72 bpm = 1.2 Hz): sharp systolic peak + gentle diastolic relaxation.
  // Exposed on ctx.state.cardiacPulse so arterial flow particles pulse in sync with the heart.
  ctx.registerUpdate((dt, t) => {
    const h = state.heart;
    const phase = (t * 1.15) % 1.0;
    // Systolic peak around phase=0.18 + mild dicrotic shoulder around 0.42
    const sys = Math.exp(-Math.pow((phase - 0.18) / 0.085, 2));
    const dicrotic = 0.22 * Math.exp(-Math.pow((phase - 0.40) / 0.10, 2));
    const pulse = ctx.reducedMotion ? 0 : Math.min(1.0, sys + dicrotic);
    state.cardiacPulse = pulse;
    ctx.state.cardiacPulse = pulse;
    if (h && !ctx.reducedMotion) {
      h.scale.copy(h.userData.baseScale).multiplyScalar(1 + pulse * 0.036);
    }
  });

  const api = {
    group, pickables, ready, bodyMaterial, ribcageMaterial,
    isLoaded: () => state.loaded,
    organ: (id) => state.organs.get(id) || null,
    organIds: () => [...state.organs.keys()],
    cardiacPulse: () => state.cardiacPulse,
    setVisible(on) { group.visible = !!on; },
    setBodyVisible(on) { if (state.body) state.body.visible = !!on; },
    setRibcageVisible(on) { if (state.ribcage) state.ribcage.visible = !!on; },
    setOrgansVisible(on) {
      for (const m of state.organs.values()) m.visible = !!on;
      if (state.heart) state.heart.visible = !!on;
    },
    setCutaway(on) {
      state.cutaway = !!on;
      bodyMaterial.clippingPlanes = on ? cutaway : null;
      bodyMaterial.uniforms.uCutRim.value = on ? 1.0 : 0.0;
      bodyMaterial.needsUpdate = true;
    },
    isCutaway: () => state.cutaway,
    setBodyOpacity(v) { bodyMaterial.uniforms.uOpacity.value = v; },
    organCenter(id) {
      const m = state.organs.get(id);
      if (!m) return null;
      const box = new T.Box3().setFromObject(m);
      return box.getCenter(new T.Vector3());
    },
    bounds() {
      return group.children.length ? new T.Box3().setFromObject(group) : null;
    },
  };
  return api;
}
