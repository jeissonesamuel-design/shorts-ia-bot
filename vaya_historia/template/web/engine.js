// Engine: toon materials, ink contract, cards, post (ink + grade + DOF). Pure renderer; story drives it.
import * as THREE from "three";
import { Pen } from "./toon.js";

const qs = new URLSearchParams(location.search);
export const W = +(qs.get("w") || 1920), H = +(qs.get("h") || Math.round((W * 9) / 16));
export const SC = Math.min(W, H) / 1080;

export const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
renderer.setPixelRatio(1);
renderer.setSize(W, H);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
document.body.appendChild(renderer.domElement);

export const scene = new THREE.Scene();
export const camera = new THREE.PerspectiveCamera(40, W / H, 0.05, 1500);

// ---------- toon materials ----------
const grad = new THREE.DataTexture(new Uint8Array([150, 255]), 2, 1, THREE.RedFormat);
grad.minFilter = grad.magFilter = THREE.NearestFilter; grad.needsUpdate = true;
const mcache = new Map();
export const toon = (color = "#ffffff", map = null, extra = {}) => {
  const k = color + "|" + (map ? map.uuid : "") + "|" + JSON.stringify(extra);
  let m = mcache.get(k);
  if (!m) { m = new THREE.MeshToonMaterial({ color, map, gradientMap: grad, ...extra }); mcache.set(k, m); }
  return m;
};
const rcache = new Map();
/** Clean matte-plastic 3D material for pastel Roblox R6 style (soft shadows, vivid colors). */
export const rbx = (color = "#ffffff", map = null, extra = {}) => {
  const k = "r|" + color + "|" + (map ? map.uuid : "") + "|" + JSON.stringify(extra);
  let m = rcache.get(k);
  if (!m) {
    m = new THREE.MeshStandardMaterial({
      color,
      map,
      roughness: extra.roughness ?? 0.78,
      metalness: extra.metalness ?? 0.02,
      flatShading: extra.flatShading ?? false,
      ...extra,
    });
    rcache.set(k, m);
  }
  return m;
};
export const basic = (color, extra = {}) => new THREE.MeshBasicMaterial({ color, ...extra });

// world-space texel density: tile = metres per texture repeat
export const boxUV = (geo, w, h, d, tile) => {
  const uv = geo.attributes.uv;
  const dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
  for (let f = 0; f < 6; f++) for (let v = 0; v < 4; v++) {
    const i = f * 4 + v;
    uv.setXY(i, (uv.getX(i) * dims[f][0]) / tile, (uv.getY(i) * dims[f][1]) / tile);
  }
  uv.needsUpdate = true;
  return geo;
};
export const add = (parent, geo, mat, x = 0, y = 0, z = 0, o = {}) => {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  if (o.ry) m.rotation.y = o.ry; if (o.rx) m.rotation.x = o.rx; if (o.rz) m.rotation.z = o.rz;
  m.castShadow = o.cast !== false; m.receiveShadow = o.recv !== false;
  if (o.kind) m.userData.kind = o.kind;
  parent.add(m);
  return m;
};
/** textured box sitting on y (bottom at y) */
export const tbox = (parent, w, h, d, mat, x, y, z, tile = 1, o = {}) =>
  add(parent, boxUV(new THREE.BoxGeometry(w, h, d), w, h, d, tile), mat, x, y + h / 2, z, o);
export const cyl = (parent, r0, r1, h, mat, x, y, z, seg = 24, o = {}) =>
  add(parent, new THREE.CylinderGeometry(r0, r1, h, seg), mat, x, y + h / 2, z, o);

// ---------- sky ----------
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  uniforms: { top: { value: new THREE.Color("#5aa9ee") }, hor: { value: new THREE.Color("#cfe6f7") } },
  vertexShader: `varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform vec3 top; uniform vec3 hor; varying vec3 vP; void main(){ float h = clamp(normalize(vP).y*1.6, 0., 1.); gl_FragColor = vec4(mix(hor, top, pow(h, .7)), 1.); }`,
});
export const sky = new THREE.Mesh(new THREE.SphereGeometry(1000, 32, 16), skyMat);
sky.userData.kind = "sky"; sky.frustumCulled = false;
scene.add(sky);

// ---------- lights ----------
export const hemi = new THREE.HemisphereLight("#ffffff", "#8a7a6a", 1.4);
export const sun = new THREE.DirectionalLight("#fff4e0", 2.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02;
sun.shadow.radius = 3;
scene.add(hemi, sun, sun.target);
export const fill = new THREE.PointLight("#ffd9a0", 0, 12, 1.5); // practical lamp
scene.add(fill);
scene.fog = new THREE.Fog("#cfe6f7", 30, 300);

/** light = { top, hor, sky, ground, hemiI, sunCol, sunI, az, el, fog:[near,far], tint, exposure, sat } */
export let LIGHT = null;
export const applyLight = (L, focus = [0, 1, -1.2]) => {
  const safeL = L && typeof L === "object" ? L : {};
  const f = Array.isArray(focus) && focus.length >= 3 ? focus : [0, 1, -1.2];
  LIGHT = safeL;
  skyMat.uniforms.top.value.set(safeL.top || "#5aa9ee"); skyMat.uniforms.hor.value.set(safeL.hor || "#cfe6f7");
  hemi.color.set(safeL.sky || "#ffffff"); hemi.groundColor.set(safeL.ground || "#8a7a6a"); hemi.intensity = safeL.hemiI ?? 1.4;
  sun.color.set(safeL.sunCol || "#fff4e0"); sun.intensity = safeL.sunI ?? 2.2;
  const az = ((safeL.az ?? -25) * Math.PI) / 180, el = ((safeL.el ?? 55) * Math.PI) / 180, R = 40;
  sun.target.position.set(f[0], f[1], f[2]);
  sun.position.set(f[0] + R * Math.cos(el) * Math.sin(az), f[1] + R * Math.sin(el), f[2] + R * Math.cos(el) * Math.cos(az));
  const s = safeL.shadowSize || 12, c = sun.shadow.camera;
  c.left = -s; c.right = s; c.top = s; c.bottom = -s; c.near = 1; c.far = 90; c.updateProjectionMatrix();
  const fog = Array.isArray(safeL.fog) && safeL.fog.length >= 2 ? safeL.fog : [30, 120];
  scene.fog.color.set(safeL.hor || "#cfe6f7"); scene.fog.near = fog[0]; scene.fog.far = fog[1];
  if (safeL.lamp && Array.isArray(safeL.lamp.pos)) {
    fill.position.set(safeL.lamp.pos[0], safeL.lamp.pos[1], safeL.lamp.pos[2]);
    fill.color.set(safeL.lamp.col || "#ffd9a0"); fill.intensity = safeL.lamp.i ?? 0; fill.distance = safeL.lamp.d || 12;
  } else fill.intensity = 0;
};

// ---------- cards (flat 2D characters / fx on planes) ----------
const DESIGN_W = 600, DESIGN_H = 1000;
const cardNormalMat = (map) => new THREE.ShaderMaterial({
  uniforms: { map: { value: map } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D map; varying vec2 vUv; void main(){ if (texture2D(map, vUv).a < .5) discard; gl_FragColor = vec4(.5,.5,1.,0.); }`,
});
export class Card {
  constructor({ cw = DESIGN_W, ch = DESIGN_H, res = 1.8, height = 2.25, shadow = true, blob = true, ground = 0.975 } = {}) {
    this.cw = cw; this.ch = ch; this.res = res;
    this.canvas = document.createElement("canvas");
    this.canvas.width = Math.round(cw * res); this.canvas.height = Math.round(ch * res);
    this.g = this.canvas.getContext("2d");
    this.tex = new THREE.CanvasTexture(this.canvas);
    this.tex.colorSpace = THREE.SRGBColorSpace; this.tex.anisotropy = 4;
    this.tex.generateMipmaps = true; this.tex.minFilter = THREE.LinearMipmapLinearFilter;
    const w = (height * cw) / ch;
    const geo = new THREE.PlaneGeometry(w, height);
    geo.translate(0, height * (ground - 0.5), 0); // origin at the soles
    this.mat = new THREE.MeshBasicMaterial({ map: this.tex, alphaTest: 0.5, alphaToCoverage: true, side: THREE.DoubleSide, fog: true });
    this.mesh = new THREE.Mesh(geo, this.mat);
    this.mesh.userData.kind = "card";
    this.mesh.userData.nmat = cardNormalMat(this.tex);
    this.mesh.castShadow = shadow; this.mesh.receiveShadow = false;
    this.mesh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: this.tex, alphaTest: 0.5 });
    this.root = new THREE.Group(); this.root.add(this.mesh);
    if (blob) {
      this.blob = new THREE.Mesh(new THREE.CircleGeometry(0.5, 24), new THREE.MeshBasicMaterial({ color: "#20151f", transparent: true, opacity: 0.28, depthWrite: false }));
      this.blob.rotation.x = -Math.PI / 2; this.blob.position.y = 0.006; this.blob.userData.kind = "blob";
      this.blob.scale.set(w * 0.55, height * 0.12, 1);
      this.root.add(this.blob);
    }
    this.key = null;
    scene.add(this.root);
  }
  draw(key, fn) {
    if (typeof fn !== "function") return;
    if (key === this.key) return;
    this.key = key;
    const g = this.g;
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, this.canvas.width, this.canvas.height);
    g.setTransform(this.res, 0, 0, this.res, 0, 0);
    fn(new Pen(g), g);
    this.tex.needsUpdate = true;
  }
}
const cards = new Map();
/** spec: {id, pos:[x,y,z], key, draw, s (scale), flip, yaw (fixed; else billboard), tilt (deg, roll in plane),
 *  cw, ch, height, shadow, blob, opacity, ground, lean:[rx] } */
export const syncCards = (specs, camPos) => {
  const seen = new Set();
  if (!Array.isArray(specs)) specs = [];
  for (const raw of specs) {
    if (!raw || typeof raw !== "object") continue;
    let s = raw;
    if (Array.isArray(s.draw) && typeof s.draw[1] === "function") {
      s = { ...s, key: s.key ?? s.draw[0], draw: s.draw[1], cw: s.cw ?? s.draw[2] };
    }
    if (typeof s.draw !== "function" || !Array.isArray(s.pos) || s.pos.length < 3 || !s.pos.every(Number.isFinite)) continue;
    const cw = Number.isFinite(s.cw) && s.cw > 0 ? s.cw : DESIGN_W;
    const ch = Number.isFinite(s.ch) && s.ch > 0 ? s.ch : DESIGN_H;
    const height = Number.isFinite(s.height) && s.height > 0 ? s.height : 2.25;
    const ground = Number.isFinite(s.ground) ? s.ground : 0.975;
    const res = Number.isFinite(s.res) && s.res > 0 ? s.res : 1.8;
    const ck = `${s.id ?? "card"}|${cw}|${ch}|${height}|${ground}|${res}`;
    let c = cards.get(ck);
    if (!c) { c = new Card({ cw, ch, height, shadow: s.shadow !== false, blob: s.blob !== false, res, ground }); cards.set(ck, c); }
    seen.add(ck);
    c.root.visible = true;
    c.draw(s.key ?? ck, s.draw);
    c.root.position.set(s.pos[0], s.pos[1], s.pos[2]);
    const sc = Number.isFinite(s.s) ? s.s : 1;
    c.root.scale.set(sc, sc, sc);
    c.mesh.scale.x = s.flip ? -1 : 1;
    c.root.rotation.set(0, 0, 0);
    c.mesh.rotation.set(s.rx || 0, 0, ((s.tilt || 0) * Math.PI) / 180);
    if (s.face) c.root.lookAt(camPos.x, camPos.y, camPos.z);
    else if (s.yaw !== undefined) c.root.rotation.y = s.yaw;
    else c.root.rotation.y = Math.atan2(camPos.x - s.pos[0], camPos.z - s.pos[2]);
    if (c.blob) { c.blob.visible = s.blob !== false; c.blob.rotation.z = -c.root.rotation.y; }
    c.mat.color.set(s.tint || (LIGHT && LIGHT.tint) || "#ffffff");
  }
  for (const [id, c] of cards) if (!seen.has(id)) c.root.visible = false;
};

// ---------- post ----------
const rtColor = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 });
rtColor.depthTexture = new THREE.DepthTexture(W, H); rtColor.depthTexture.type = THREE.UnsignedIntType;
const rtNorm = new THREE.WebGLRenderTarget(W, H, { type: THREE.UnsignedByteType });
rtNorm.depthTexture = new THREE.DepthTexture(W, H); rtNorm.depthTexture.type = THREE.UnsignedIntType;
const rtGrade = new THREE.WebGLRenderTarget(W, H, { type: THREE.UnsignedByteType });

const FSV = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
const LIN = `float lin(float z){ float n = 2.*z - 1.; return 2.*cN*cF/(cF + cN - n*(cF - cN)); }`;
const gradeMat = new THREE.ShaderMaterial({
  uniforms: {
    tCol: { value: rtColor.texture }, tNrm: { value: rtNorm.texture }, tDep: { value: rtNorm.depthTexture },
    px: { value: new THREE.Vector2(1 / W, 1 / H) }, R: { value: 2.4 * SC }, cN: { value: 0.05 }, cF: { value: 1500 },
    inkCol: { value: new THREE.Color("#1d1420") }, inkOn: { value: 1 }, exposure: { value: 1 }, sat: { value: 1.12 },
    lift: { value: new THREE.Color(0, 0, 0) }, gain: { value: new THREE.Color(1, 1, 1) }, vig: { value: 0.22 }, flash: { value: 0 },
    inkFar: { value: new THREE.Vector2(140, 520) },
  },
  vertexShader: FSV, depthTest: false, depthWrite: false,
  fragmentShader: `
  uniform sampler2D tCol, tNrm, tDep; uniform vec2 px, inkFar; uniform float R, cN, cF, inkOn, exposure, sat, vig, flash;
  uniform vec3 inkCol, lift, gain; varying vec2 vUv;
  ${LIN}
  vec3 toSRGB(vec3 c){ c = max(c, 0.); return mix(c*12.92, 1.055*pow(c, vec3(1./2.4)) - .055, step(.0031308, c)); }
  void main(){
    vec3 col = texture2D(tCol, vUv).rgb;
    vec4 nc = texture2D(tNrm, vUv);
    float ink = 0.;
    if (nc.a > .5 && inkOn > .5) {
      float dc = lin(texture2D(tDep, vUv).r);
      vec3 n0 = nc.rgb*2. - 1.;
      for (int i = 0; i < 8; i++) {
        float a = float(i)*.785398;
        vec2 o = vec2(cos(a), sin(a))*R*px;
        vec4 nn = texture2D(tNrm, vUv + o);
        if (nn.a < .5) continue; // card neighbour: skip
        float dn = lin(texture2D(tDep, vUv + o).r);
        float jump = (dn - dc) / max(dc, .001);
        float e = smoothstep(.035, .07, jump);               // near side of a depth jump
        float cr = 1. - smoothstep(.55, .8, dot(n0, nn.rgb*2. - 1.)); // crease
        ink = max(ink, max(e, cr * (1. - smoothstep(.02, .2, abs(dn-dc)/max(dc,.001)) * 0.)));
      }
      ink *= 1. - smoothstep(inkFar.x, inkFar.y, dc);
    }
    col = mix(col, inkCol*inkCol*0.6, clamp(ink, 0., 1.)*.95);
    col *= exposure;
    col = col*gain + lift*(1. - col);
    float l = dot(col, vec3(.2126, .7152, .0722));
    col = mix(vec3(l), col, sat);
    vec2 q = vUv - .5; q.x *= 1.3;
    col *= 1. - vig*smoothstep(.25, .75, length(q));
    vec3 s = toSRGB(col);
    s = mix(s, vec3(1.), flash);
    gl_FragColor = vec4(s, 1.);
  }`,
});
const dofMat = new THREE.ShaderMaterial({
  uniforms: { tCol: { value: rtGrade.texture }, tDep: { value: rtColor.depthTexture }, px: { value: new THREE.Vector2(1 / W, 1 / H) },
    focus: { value: 5 }, cInf: { value: 0 }, maxC: { value: 24 * SC }, cN: { value: 0.05 }, cF: { value: 1500 } },
  vertexShader: FSV, depthTest: false, depthWrite: false,
  fragmentShader: `
  uniform sampler2D tCol, tDep; uniform vec2 px; uniform float focus, cInf, maxC, cN, cF; varying vec2 vUv;
  ${LIN}
  float coc(vec2 uv){ float d = lin(texture2D(tDep, uv).r); return min(maxC, cInf*abs(1. - focus/d)); }
  void main(){
    float c0 = coc(vUv);
    vec3 acc = texture2D(tCol, vUv).rgb; float wsum = 1.;
    if (c0 > .7) {
      for (int i = 1; i < 48; i++) {
        float fi = float(i), r = sqrt(fi/48.)*c0, a = fi*2.39996;
        vec2 o = vec2(cos(a), sin(a))*r;
        vec2 uv = vUv + o*px;
        float cs = coc(uv);
        float w = smoothstep(-1., .5, min(cs, c0) - r);
        acc += texture2D(tCol, uv).rgb*w; wsum += w;
      }
    }
    gl_FragColor = vec4(acc/wsum, 1.);
  }`,
});
const fsq = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), gradeMat);
const fsScene = new THREE.Scene(); fsScene.add(fsq);
const fsCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

const normalMat = new THREE.ShaderMaterial({
  side: THREE.DoubleSide,
  vertexShader: `varying vec3 vN; void main(){ vN = normalize(normalMatrix*normal); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `varying vec3 vN; void main(){ vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; gl_FragColor = vec4(n*.5+.5, 1.); }`,
});
const swapped = [];
const toNormal = () => {
  scene.traverse((o) => {
    if (!o.isMesh || !o.visible) return;
    const k = o.userData.kind;
    swapped.push([o, o.material, o.visible]);
    if (k === "card") o.material = o.userData.nmat;
    else if (k === "sky" || k === "blob" || k === "noink" || k === "fx") o.visible = false;
    else o.material = normalMat;
  });
};
const fromNormal = () => { for (const [o, m, v] of swapped) { o.material = m; o.visible = v; } swapped.length = 0; };

/** post: { flash, exposure, sat, vig, focus, cInf, ink, lift, gain } */
export const render = (post) => {
  camera.updateMatrixWorld();
  sky.position.copy(camera.position);
  gradeMat.uniforms.cN.value = dofMat.uniforms.cN.value = camera.near;
  gradeMat.uniforms.cF.value = dofMat.uniforms.cF.value = camera.far;
  const useInk = post.ink !== false;
  const dof = (post.cInf || 0) > 0.5;
  // colour
  renderer.setRenderTarget(rtColor); renderer.setClearColor("#000000", 1); renderer.clear(); renderer.render(scene, camera);
  // normals + depth (only needed when comic ink outlines are enabled)
  if (useInk) {
    const fog = scene.fog; scene.fog = null; renderer.shadowMap.autoUpdate = false;
    toNormal();
    renderer.setRenderTarget(rtNorm); renderer.setClearColor(new THREE.Color(0.5, 0.5, 1), 1); renderer.clear(); renderer.render(scene, camera);
    fromNormal();
    scene.fog = fog; renderer.shadowMap.autoUpdate = true;
  }
  // ink + grade
  const u = gradeMat.uniforms;
  u.flash.value = post.flash || 0; u.exposure.value = post.exposure ?? 1; u.sat.value = post.sat ?? 1.12; u.vig.value = post.vig ?? 0.22;
  u.inkOn.value = useInk ? 1 : 0;
  u.lift.value.set(post.lift || "#000000"); u.gain.value.set(post.gain || "#ffffff");
  fsq.material = gradeMat;
  renderer.setRenderTarget(dof ? rtGrade : null); renderer.render(fsScene, fsCam);
  if (dof) {
    dofMat.uniforms.focus.value = post.focus; dofMat.uniforms.cInf.value = post.cInf * SC;
    fsq.material = dofMat; renderer.setRenderTarget(null); renderer.render(fsScene, fsCam);
  }
};
