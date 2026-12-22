import * as THREE from "three";
import { renderer, scene, camera, applyLight, syncCards, render } from "./engine.js";
import { buildAll } from "./sets.js";
import { TOTAL, SHOTS, LIGHTS, shotAt, camAt, dofAt, worldAt, actorsAt, flashAt, lightKey } from "./story.js";
const LFOCUS = {};

const W = buildAll();
window.TOTAL = TOTAL;
window.SHOTS = SHOTS.map((s) => [s.a, s.b]);
const _v = new THREE.Vector3(), _f = new THREE.Vector3();
window.renderFrame = (f) => {
  const s = shotAt(f), lk = lightKey(f), L = LIGHTS[lk];
  applyLight(L, s.focus || [0, 1, -1.2]);
  worldAt(f, W);
  const c = camAt(f);
  camera.position.set(...c.pos); camera.fov = c.fov; camera.up.set(0, 1, 0);
  camera.lookAt(...c.look);
  camera.rotateZ((c.roll * Math.PI) / 180);
  camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  syncCards(actorsAt(f), camera.position);
  const d = dofAt(f);
  let focus = 5;
  if (d.focus) { camera.getWorldDirection(_f); focus = Math.max(0.3, _v.set(...d.focus).sub(camera.position).dot(_f)); }
  render({ flash: flashAt(f), exposure: L.exposure, sat: L.sat, lift: L.lift, cInf: d.cInf, focus, ink: true });
  return true;
};
window.ready = true;
