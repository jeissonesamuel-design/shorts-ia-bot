// Motion helpers: easing, camera keys with creep + kicks, idle life, blinks, walks. All pure functions of the frame.
export const clamp01 = (x) => Math.max(0, Math.min(1, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const lerp3 = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
export const smooth = (x) => { const u = clamp01(x); return u * u * (3 - 2 * u); };
export const glide = (x) => { const u = clamp01(x); return u * u * u * (u * (6 * u - 15) + 10); };
export const easeOut = (x) => 1 - (1 - clamp01(x)) ** 3;
export const easeIn = (x) => clamp01(x) ** 3;
export const back = (x, s = 1.70158) => { const u = clamp01(x) - 1; return 1 + u * u * ((s + 1) * u + s); };
export const spring = (x, k = 4) => { const u = Math.max(0, x); return 1 - Math.exp(-k * u) * Math.cos(2.4 * Math.PI * u); };
export const ramp = (f, a, b) => (b === a ? (f >= b ? 1 : 0) : clamp01((f - a) / (b - a)));
export const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
export const noise1 = (t, seed = 0) => {
  const i = Math.floor(t), fr = t - i, u = fr * fr * (3 - 2 * fr);
  return lerp(hash(i + seed * 57.3), hash(i + 1 + seed * 57.3), u) * 2 - 1;
};
export const q = (x, s = 0.05) => Math.round(x / s) * s;

const catmull = (p0, p1, p2, p3, t) => p1.map((_, i) => {
  const a = p0[i], b = p1[i], c = p2[i], d = p3[i], t2 = t * t, t3 = t2 * t;
  return 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
});

/** keys: [{f, pos, look, fov, roll, dur?, ease?, via?:[[x,y,z]...]}]; the move INTO key i runs over keys[i].dur frames ending at keys[i].f
 *  (default: the whole gap). Holds creep. */
export const camFromKeys = (keys, f, { creep = 0.035, kicks = [] } = {}) => {
  if (!Array.isArray(keys) || keys.length === 0) return { pos: [0, 1.5, 2.2], look: [0, 1.2, -1.2], fov: 40, roll: 0 };
  let i = 0;
  while (i < keys.length - 1 && f >= keys[i + 1].f) i++;
  const A = keys[i] || {}, B = keys[Math.min(i + 1, keys.length - 1)] || A;
  const aPos = Array.isArray(A.pos) && A.pos.length >= 3 ? A.pos : [0, 1.5, 2.2];
  const aLook = Array.isArray(A.look) && A.look.length >= 3 ? A.look : [0, 1.2, -1.2];
  let pos = aPos, look = aLook, fov = A.fov ?? 40, roll = A.roll ?? 0;
  if (B !== A) {
    const bPos = Array.isArray(B.pos) && B.pos.length >= 3 ? B.pos : aPos;
    const bLook = Array.isArray(B.look) && B.look.length >= 3 ? B.look : aLook;
    const dur = B.dur ?? (B.f - A.f), s = B.f - dur;
    const ez = B.ease === "out" ? easeOut : B.ease === "in" ? easeIn : B.ease === "lin" ? clamp01 : glide;
    const t = dur > 0 ? ez((f - s) / dur) : (f >= B.f ? 1 : 0);
    if (Array.isArray(B.via) && B.via.length > 0) {
      const pts = [aPos, ...B.via, bPos], n = pts.length - 1, x = t * n, k = Math.min(n - 1, Math.floor(x));
      pos = catmull(pts[Math.max(0, k - 1)], pts[k], pts[k + 1], pts[Math.min(n, k + 2)], x - k);
    } else pos = lerp3(aPos, bPos, t);
    look = lerp3(aLook, bLook, t); fov = lerp(A.fov ?? 40, B.fov ?? 40, t); roll = lerp(A.roll ?? 0, B.roll ?? 0, t);
  }
  // creep: slow push along the view axis + a breathing drift, so nothing is ever static
  const dir = [look[0] - pos[0], look[1] - pos[1], look[2] - pos[2]], L = Math.hypot(...dir) || 1;
  const f0 = Number.isFinite(keys[0]?.f) ? keys[0].f : 0;
  const c = creep * (f - f0) / 30;
  pos = [pos[0] + (dir[0] / L) * c + 0.012 * noise1(f / 40, 1), pos[1] + 0.01 * noise1(f / 45, 2), pos[2] + (dir[2] / L) * c + 0.012 * noise1(f / 50, 3)];
  if (Array.isArray(kicks)) {
    for (const k of kicks) {
      if (!k || !Number.isFinite(k.f)) continue;
      const u = (f - k.f) / 7;
      if (u >= 0 && u < 1) { const a = (k.a || 0) * (1 - u) * Math.sin(u * Math.PI * 3); pos = [pos[0] + a * 0.03, pos[1] + a * 0.05, pos[2]]; roll += a * 1.2; }
    }
  }
  return { pos, look, fov, roll };
};

/** idle life for a card: tiny sway (deg) and bob (m) */
export const idle = (f, seed = 0, amt = 1) => ({
  tilt: amt * 1.6 * Math.sin(f / 23 + seed * 2.1) + amt * 0.6 * noise1(f / 30, seed),
  bob: amt * 0.008 * Math.sin(f / 11 + seed),
  look: 0.4 * noise1(f / 60, seed + 9),
});
/** 0 open, 0.5 half, 1 closed; ~every 2.5-4 s */
export const blinkAt = (f, seed = 0) => {
  const period = 80 + Math.floor(hash(seed) * 40), ph = (f + Math.floor(hash(seed + 3) * period)) % period;
  return ph === 0 || ph === 3 ? 0.5 : ph === 1 || ph === 2 ? 1 : 0;
};
/** walk from a to b between frames f0..f1: position + step phase (2 steps per cycle) */
export const walk = (f, f0, f1, a, b, ease = smooth) => {
  const t = ease(ramp(f, f0, f1)), dist = Math.hypot(b[0] - a[0], b[2] - a[2]);
  return { pos: lerp3(a, b, t), phase: (t * dist) / 1.4, moving: f > f0 && f < f1 };
};
