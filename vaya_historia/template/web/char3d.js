import * as THREE from "three";
import { scene, toon, basic } from "./engine.js";

export const P = {
  idle:      () => ({ lArm: [0.05, 0, 0.12],  rArm: [0.05, 0, -0.12], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0, 0, 0] }),
  handsHead: () => ({ lArm: [-2.4, 0, 0.55],  rArm: [-2.4, 0, -0.55], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0.08, 0, 0] }),
  shrug:     () => ({ lArm: [-0.9, 0, 0.95],  rArm: [-0.9, 0, -0.95], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0, 0, 0.12] }),
  point: (side = "R") =>
    side === "L"
      ? { lArm: [-1.45, 0, 0.15], rArm: [0.08, 0, -0.15], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0, 0.15, 0] }
      : { lArm: [0.08, 0, 0.15],  rArm: [-1.45, 0, -0.15], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0, -0.15, 0] },
  hold:      () => ({ lArm: [-0.85, 0, 0.25], rArm: [-0.85, 0, -0.25], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [0.05, 0, 0] }),
  cheer:     () => ({ lArm: [-2.85, 0, 0.35], rArm: [-2.85, 0, -0.35], lLeg: [0, 0, 0], rLeg: [0, 0, 0], head: [-0.12, 0, 0] }),
};

const ALL_CHARS = [];

export class Char {
  static hideAll() {
    for (const c of ALL_CHARS) c.group.visible = false;
  }

  constructor(opts = {}) {
    this.opts = opts;
    const g = new THREE.Group();
    g.visible = false;

    const skinM  = toon(opts.skin    || "#e8be96");
    const topM   = toon(opts.topCol  || "#4a6fa5");
    const pantM  = toon(opts.pants   || "#2e3540");
    const shoeM  = toon(opts.shoes   || "#222226");
    const hairM  = toon((opts.hair && opts.hair.col) || "#3a281c");
    const hatM   = toon(opts.hatCol  || "#425030");
    const eyeM   = basic("#111111");
    const mouthM = basic("#2b1111");

    // Piernas
    const mkLeg = (x) => {
      const piv = new THREE.Group();
      piv.position.set(x, 0.72, 0);
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.08, 0.66, 10), pantM);
      leg.position.y = -0.33;
      const shoe = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.12, 0.28), shoeM);
      shoe.position.set(0, -0.66, 0.06);
      piv.add(leg, shoe);
      g.add(piv);
      return piv;
    };
    this.legL = mkLeg(-0.13);
    this.legR = mkLeg(0.13);

    // Torso
    const torso = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.60, 0.26), topM);
    torso.position.y = 1.02;
    g.add(torso);

    // Brazos
    const mkArm = (x) => {
      const piv = new THREE.Group();
      piv.position.set(x, 1.26, 0);
      const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.065, 0.44, 10), topM);
      sleeve.position.y = -0.22;
      const hand = new THREE.Mesh(new THREE.SphereGeometry(0.075, 10, 8), skinM);
      hand.position.y = -0.48;
      piv.add(sleeve, hand);
      g.add(piv);
      return piv;
    };
    this.armL = mkArm(-0.31);
    this.armR = mkArm(0.31);

    // Cabeza
    this.headPiv = new THREE.Group();
    this.headPiv.position.set(0, 1.36, 0);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 14), skinM);
    head.position.y = 0.19;
    this.headPiv.add(head);

    // Ojos y cejas
    const eyeGeo = new THREE.SphereGeometry(0.028, 8, 8);
    this.eyeL = new THREE.Mesh(eyeGeo, eyeM);
    this.eyeR = new THREE.Mesh(eyeGeo, eyeM);
    this.eyeL.position.set(-0.075, 0.21, 0.195);
    this.eyeR.position.set(0.075, 0.21, 0.195);
    this.headPiv.add(this.eyeL, this.eyeR);

    const browGeo = new THREE.BoxGeometry(0.08, 0.02, 0.02);
    this.browL = new THREE.Mesh(browGeo, hairM);
    this.browR = new THREE.Mesh(browGeo, hairM);
    this.browL.position.set(-0.075, 0.275, 0.195);
    this.browR.position.set(0.075, 0.275, 0.195);
    this.headPiv.add(this.browL, this.browR);

    // Boca
    this.mouth = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.03, 0.02), mouthM);
    this.mouth.position.set(0, 0.115, 0.202);
    this.headPiv.add(this.mouth);

    // Pelo base
    if (!opts.hair || opts.hair.style !== "none") {
      const hairCap = new THREE.Mesh(
        new THREE.SphereGeometry(0.228, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.55),
        hairM
      );
      hairCap.position.y = 0.20;
      this.headPiv.add(hairCap);
    }

    // Sombrero / Casco
    if (opts.hat === "cap") {
      const crown = new THREE.Mesh(new THREE.SphereGeometry(0.235, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.52), hatM);
      crown.position.y = 0.21;
      const brim = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.035, 0.22), hatM);
      brim.position.set(0, 0.22, 0.22);
      this.headPiv.add(crown, brim);
    } else if (opts.hat === "helmet") {
      const dome = new THREE.Mesh(new THREE.SphereGeometry(0.255, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.56), hatM);
      dome.position.y = 0.20;
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.275, 0.29, 0.04, 16), hatM);
      rim.position.y = 0.21;
      this.headPiv.add(dome, rim);
    }

    g.add(this.headPiv);
    scene.add(g);
    this.group = g;
    ALL_CHARS.push(this);
  }

  set(f, { pos = [0, 0, 0], rot = 0, pose = P.idle(), expr = "neutral" } = {}) {
    this.group.visible = true;
    const sway = Math.sin(f * 0.08) * 0.025;
    this.group.position.set(pos[0], pos[1], pos[2]);
    this.group.rotation.y = rot;

    const p = pose || P.idle();
    this.armL.rotation.set(p.lArm[0] + sway, p.lArm[1], p.lArm[2]);
    this.armR.rotation.set(p.rArm[0] - sway, p.rArm[1], p.rArm[2]);
    this.legL.rotation.set(p.lLeg[0], p.lLeg[1], p.lLeg[2]);
    this.legR.rotation.set(p.rLeg[0], p.rLeg[1], p.rLeg[2]);
    this.headPiv.rotation.set(p.head[0] + sway * 0.5, p.head[1], p.head[2]);

    // Expresiones
    this.browL.rotation.z = 0;
    this.browR.rotation.z = 0;
    this.mouth.scale.set(1, 1, 1);
    this.eyeL.scale.set(1, 1, 1);
    this.eyeR.scale.set(1, 1, 1);

    if (expr === "shock") {
      this.mouth.scale.set(0.75, 3.0, 1);
      this.eyeL.scale.set(1.25, 1.25, 1);
      this.eyeR.scale.set(1.25, 1.25, 1);
    } else if (expr === "worried" || expr === "sad") {
      this.browL.rotation.z = 0.25;
      this.browR.rotation.z = -0.25;
      this.mouth.scale.set(0.85, 0.7, 1);
    } else if (expr === "grin" || expr === "laugh") {
      this.mouth.scale.set(1.4, expr === "laugh" ? 2.4 : 1.5, 1);
    } else if (expr === "sly") {
      this.browL.rotation.z = -0.22;
      this.browR.rotation.z = 0.15;
      this.mouth.scale.set(1.15, 0.8, 1);
    }
  }
}
