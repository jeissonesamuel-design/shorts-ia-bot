import * as THREE from "three";
import { renderer, scene, camera, applyLight, syncCards, render } from "./engine.js";
import { buildAll } from "./sets.js";
import { Char } from "./char3d.js";
import { TOTAL, SHOTS, LIGHTS, shotAt, camAt, dofAt, worldAt, actorsAt, flashAt, lightKey } from "./story.js";
const LFOCUS = {};

const DEFAULT_LIGHT = { top: "#e8d8b8", hor: "#e8d8b8", sky: "#fff4e4", ground: "#9a6a40", hemiI: 1.4, sunCol: "#fff0d8", sunI: 2.1, az: -30, el: 58, fog: [30, 90], tint: "#fff9f2", shadowSize: 10, exposure: 1.0, sat: 1.1 };

const W = buildAll();
const safeShots = Array.isArray(SHOTS) ? SHOTS : [];
window.TOTAL = Number.isFinite(TOTAL) && TOTAL > 0 ? TOTAL : 1;
window.SHOTS = safeShots.map((s) => [s?.a ?? 0, s?.b ?? 0]);
const _v = new THREE.Vector3(), _f = new THREE.Vector3();
window.renderFrame = (f) => {
  const s = (typeof shotAt === "function" ? shotAt(f) : null) || safeShots[0] || {};
  const lk = typeof lightKey === "function" ? lightKey(f) : s.light;
  const L = (LIGHTS && LIGHTS[lk]) || (LIGHTS && Object.values(LIGHTS)[0]) || DEFAULT_LIGHT;
  const c = (typeof camAt === "function" ? camAt(f) : null) || {};
  const pos = Array.isArray(c.pos) && c.pos.length >= 3 && c.pos.every(Number.isFinite) ? c.pos : [0, 1.5, 2.2];
  const look = Array.isArray(c.look) && c.look.length >= 3 && c.look.every(Number.isFinite) ? c.look : [0, 1.2, -1.2];
  applyLight(L, s.focus || look);
  if (typeof Char?.hideAll === "function") Char.hideAll();
  if (typeof worldAt === "function") worldAt(f, W);
  camera.position.set(pos[0], pos[1], pos[2]);
  camera.fov = Number.isFinite(c.fov) && c.fov > 1 && c.fov < 170 ? c.fov : 40;
  camera.up.set(0, 1, 0);
  camera.lookAt(look[0], look[1], look[2]);
  camera.rotateZ(((Number.isFinite(c.roll) ? c.roll : 0) * Math.PI) / 180);
  camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  const actors = typeof actorsAt === "function" ? actorsAt(f) : [];
  syncCards(Array.isArray(actors) ? actors : [], camera.position);
  const d = (typeof dofAt === "function" ? dofAt(f) : null) || {};
  let focus = 5;
  if (Array.isArray(d.focus) && d.focus.length >= 3) {
    camera.getWorldDirection(_f);
    focus = Math.max(0.3, _v.set(d.focus[0], d.focus[1], d.focus[2]).sub(camera.position).dot(_f));
  }
  const flash = typeof flashAt === "function" ? (Number.isFinite(flashAt(f)) ? flashAt(f) : 0) : 0;
  render({ flash, exposure: L.exposure, sat: L.sat, lift: L.lift, vig: L.vig, cInf: d.cInf || 0, focus, ink: L.ink !== false });
  return true;
};
window.ready = true;
