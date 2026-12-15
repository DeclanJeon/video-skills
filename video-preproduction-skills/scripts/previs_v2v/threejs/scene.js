// Shared by the headless renderer and the web viewer (DES-50). World is Z-up, metres, right-handed.
// The mannequin faces local -Y; facing_deg rotates counter-clockwise about +Z.
import * as THREE from "three";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

const BODY = [0.75, 0.75, 0.75, 1];
const MARKER = [0.95, 0.35, 0.25, 1];
const WHITE = [0.98, 0.98, 0.98, 1];
const BASE_HEIGHT = 1.9;
const BACKGROUND = [0.55, 0.58, 0.62];
const DEFAULT_PIN_COLORS = [
  [[0.85, 0.22, 0.22, 1], WHITE],
  [[0.18, 0.42, 0.85, 1], WHITE],
  [[0.18, 0.68, 0.35, 1], WHITE],
  [[0.88, 0.62, 0.14, 1], WHITE],
];

const mat = (rgba) => new THREE.MeshLambertMaterial({ color: new THREE.Color().setRGB(rgba[0], rgba[1], rgba[2], THREE.SRGBColorSpace) });

function mesh(geometry, rgba, position, scale, parent) {
  const m = new THREE.Mesh(geometry, mat(rgba));
  m.position.set(...position);
  m.scale.set(...scale);
  parent.add(m);
  return m;
}

const cylinder = () => new THREE.CylinderGeometry(1, 1, 2, 24).rotateX(Math.PI / 2);
const sphere = () => new THREE.SphereGeometry(1, 24, 16);
const cube = () => new THREE.BoxGeometry(2, 2, 2);

function limb(joints, kind, side, parent, anchor, upper, lower) {
  const j1 = new THREE.Group();
  j1.position.set(...anchor);
  parent.add(j1);
  joints[`${kind}_${side}`] = j1;
  mesh(cylinder(), BODY, [0, 0, -upper / 2], [0.05, 0.05, upper / 2], j1);
  const j2 = new THREE.Group();
  j2.position.set(0, 0, -upper);
  j1.add(j2);
  joints[`${kind === "shoulder" ? "elbow" : "knee"}_${side}`] = j2;
  mesh(cylinder(), BODY, [0, 0, -lower / 2], [0.04, 0.04, lower / 2], j2);
  mesh(sphere(), BODY, [0, 0, -lower - 0.04], [0.045, 0.03, 0.06], j2);
}

export function buildMannequin(height) {
  const root = new THREE.Group();
  const joints = {};
  const hip = new THREE.Group();
  hip.position.set(0, 0, 0.95);
  root.add(hip);
  mesh(cylinder(), BODY, [0, 0, 0.25], [0.17, 0.11, 0.30], hip);
  mesh(cylinder(), BODY, [0, 0, 0.55], [0.20, 0.12, 0.25], hip);
  mesh(cylinder(), BODY, [0, 0, 0.78], [0.045, 0.045, 0.05], hip);
  mesh(sphere(), BODY, [0, 0, 0.95], [0.11, 0.12, 0.14], hip);
  const nose = mesh(new THREE.ConeGeometry(0.03, 0.07, 16).rotateX(-Math.PI / 2), MARKER, [0, -0.15, 0.95], [1, 1, 1], hip);
  nose.name = "FACING_MARKER";
  limb(joints, "shoulder", "L", hip, [-0.24, 0, 0.68], 0.30, 0.27);
  limb(joints, "shoulder", "R", hip, [0.24, 0, 0.68], 0.30, 0.27);
  limb(joints, "hip", "L", hip, [-0.09, 0, 0.0], 0.44, 0.44);
  limb(joints, "hip", "R", hip, [0.09, 0, 0.0], 0.44, 0.44);
  root.scale.setScalar(height / BASE_HEIGHT);
  return { root, joints };
}

export function buildPin(height = 1.75, colorPair = DEFAULT_PIN_COLORS[0]) {
  // DES-63 §3.1: limbless striped pin + eye-height white facing dot on local -Y, grounded at z=0
  const root = new THREE.Group();
  const scale = height / 1.75;
  const bodyR = 0.18 * scale;
  const bodyH = 0.78 * height;
  const bands = 4;
  const bandH = bodyH / bands;
  for (let i = 0; i < bands; i++) {
    const rgba = colorPair[i % 2] || colorPair[0];
    mesh(cylinder(), rgba, [0, 0, bandH * (i + 0.5)], [bodyR, bodyR * 0.72, bandH / 2], root);
  }
  const headR = 0.11 * scale;
  mesh(sphere(), colorPair[0], [0, 0, 0.89 * height], [headR, headR, headR], root);
  const dot = mesh(sphere(), WHITE, [0, -(headR + 0.01), 0.88 * height], [0.032 * scale, 0.018 * scale, 0.032 * scale], root);
  dot.name = "FACING_MARKER";
  return { root, joints: {} };
}

export function buildPill(height = 0.24, colorPair = DEFAULT_PIN_COLORS[0]) {
  // DES-63 §3.1: limbless striped capsule for products/crowd + eye-height white facing dot on local -Y
  const root = new THREE.Group();
  const radius = Math.max(0.06, 0.25 * height);
  const cylH = Math.max(0.02, height - 2 * radius);
  const bands = 3;
  const bandH = cylH / bands;
  mesh(sphere(), colorPair[0], [0, 0, radius], [radius, radius, radius], root);
  for (let i = 0; i < bands; i++) {
    const rgba = colorPair[(i + 1) % 2] || colorPair[0];
    mesh(cylinder(), rgba, [0, 0, radius + bandH * (i + 0.5)], [radius, radius, bandH / 2], root);
  }
  mesh(sphere(), colorPair[0], [0, 0, radius + cylH], [radius, radius, radius], root);
  const dotR = Math.max(0.015, radius * 0.22);
  const dot = mesh(sphere(), WHITE, [0, -(radius + 0.01), 0.78 * height], [dotR, dotR * 0.6, dotR], root);
  dot.name = "FACING_MARKER";
  return { root, joints: {} };
}

const PROPS = {
  cup: () => [cylinder(), [0.055, 0.055, 0.07]],
  box: () => [cube(), [0.07, 0.07, 0.07]],
  ball: () => [sphere(), [0.07, 0.07, 0.07]],
  phone: () => [cube(), [0.035, 0.008, 0.07]],
};

function attachProp(joints, hand, kind, rgba) {
  const [geometry, scale] = PROPS[kind]();
  mesh(geometry, rgba ?? [0.9, 0.35, 0.25, 1], [0, -0.03, -0.33], scale, joints[`elbow_${hand}`]);
}

function box(name, center, size, rgba, scene) {
  const m = mesh(new THREE.BoxGeometry(1, 1, 1), rgba, center, size, scene);
  m.name = name;
  return m;
}

export function createScene(script) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color().setRGB(...BACKGROUND, THREE.SRGBColorSpace);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f96, 1.5));
  const sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.position.set(-4, -6, 10);
  scene.add(sun);
  box("floor", [0, 0, -0.05], [60, 60, 0.1], [0.45, 0.45, 0.45, 1], scene);
  const standinMode = script.standin_mode || "mannequin";
  const plainFloor = standinMode === "pin" || standinMode === "pill" || standinMode === "empty_set";
  if (!plainFloor) {
    for (let i = -10; i <= 10; i++) {
      for (let j = -10; j <= 10; j++) {
        if ((i + j) % 2 === 0) box(`tile_${i}_${j}`, [i * 1.5, j * 1.5, 0.003], [1.5, 1.5, 0.006], [0.62, 0.62, 0.62, 1], scene);
      }
    }
  }
  const boxes = {};
  if (standinMode !== "empty_set") {
    for (const [id, row] of Object.entries(script.boxes)) boxes[id] = box(id, [0, 0, 0], row.size_m, row.color_rgba, scene);
  }
  const mannequins = {};
  if (standinMode !== "empty_set") {
    let colorIdx = 0;
    for (const [id, cfg] of Object.entries(script.mannequins)) {
      const mode = cfg.standin_mode || standinMode;
      const colorPair = cfg.color_pair || DEFAULT_PIN_COLORS[colorIdx % DEFAULT_PIN_COLORS.length];
      colorIdx += 1;
      let m;
      if (mode === "pin") {
        m = buildPin(cfg.height_m, colorPair);
      } else if (mode === "pill") {
        m = buildPill(cfg.height_m, colorPair);
      } else {
        m = buildMannequin(cfg.height_m);
        for (const p of cfg.props) attachProp(m.joints, p.hand, p.kind, p.color_rgba);
      }
      scene.add(m.root);
      mannequins[id] = m;
    }
  }
  for (const o of script.obstacles) {
    const gray = plainFloor ? [0.58, 0.58, 0.58, 1] : o.color_rgba;
    box(o.id, [o.position[0], o.position[1], o.position[2] + o.size_m[2] / 2], o.size_m, gray, scene);
  }
  const [w, h] = script.resolution;
  const camera = new THREE.PerspectiveCamera(30, w / h, script.camera.clip_start_m, script.camera.clip_end_m);
  return { scene, camera, boxes, mannequins };
}

export function applyFrame(state, script, index) {
  const frame = script.frames[Math.max(0, Math.min(index, script.frames.length - 1))];
  const [w, h] = script.resolution;
  const { camera } = state;
  camera.position.set(...frame.camera.position);
  camera.up.set(0, 0, 1);
  camera.lookAt(new THREE.Vector3(...frame.camera.target));
  camera.rotateZ(THREE.MathUtils.degToRad(script.camera.roll_deg));
  const sensorH = (script.camera.sensor_width_mm * h) / w;
  camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(sensorH / (2 * frame.camera.lens_mm)));
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  for (const [id, at] of Object.entries(frame.boxes)) {
    if (state.boxes[id]) state.boxes[id].position.set(...at);
  }
  for (const [id, row] of Object.entries(frame.mannequins)) {
    const m = state.mannequins[id];
    if (!m) continue;
    m.root.position.set(...row.position);
    m.root.rotation.set(0, 0, THREE.MathUtils.degToRad(row.facing_deg));
    for (const [name, joint] of Object.entries(m.joints)) joint.rotation.set(row.joints[name] ?? 0, 0, 0);
  }
  return frame;
}

export { THREE };
