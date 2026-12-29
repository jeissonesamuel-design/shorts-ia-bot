"""Director de escenas: la IA solo ELIGE escenas; el codigo 3D es fijo y ya probado."""
from __future__ import annotations

import json
import re
import unicodedata

TIPOS = ["avenida", "heroe", "casas", "telefonos", "miran", "correr", "solo",
         "autobus", "portal", "reloj", "fuente", "noche", "fiesta",
         "cara", "arriba", "cuarto", "hospital", "cancha"]
EXPRESIONES = ["neutral", "smile", "happy", "shock", "wow", "worried", "sad", "angry", "scream", "sly", "sleep", "cold"]

DIRECTOR_SYSTEM = f"""Eres director de un video vertical de TikTok. Recibes una narracion y eliges las escenas.
Devuelve SOLO JSON: {{"escenas": [{{"tipo": "...", "palabra": "...", "expresion": "..."}}]}}
- Entre 12 y 18 escenas, en el orden de la narracion, una cada 2 o 3 segundos.
- "palabra": una palabra EXACTA de la narracion donde empieza esa escena.
- "tipo": {", ".join(TIPOS)}.
  avenida=plano general del pueblo; heroe=primer plano del protagonista; casas=vecinos junto a las casas;
  telefonos=todos con celular; miran=todos quietos mirando a camara; correr=todos huyen;
  solo=el protagonista solo en la calle vacia; autobus=llega un autobus; portal=puerta brillante;
  reloj=torre del reloj; fuente=fuente de la plaza; noche=calle de noche; fiesta=todos celebran;
  cara=rostro del protagonista muy cerca (emocion fuerte); arriba=pueblo visto desde el cielo;
  cuarto=dormitorio; hospital=sala de hospital; cancha=estadio o campo de juego.
- Cambia de lugar a menudo y usa "cara" en los momentos de sorpresa o miedo.
- "expresion": {", ".join(EXPRESIONES)}.
- La escena debe mostrar lo que se dice en ese momento. No repitas el mismo tipo dos veces seguidas."""

CLAVES = [("autobus bus", "autobus"), ("puerta portal", "portal"), ("reloj hora medianoche", "reloj"),
          ("fuente plaza", "fuente"), ("noche oscuro oscuridad luna", "noche"),
          ("corren correr huyen huir", "correr"), ("mira miran miraron ojos observan", "miran"),
          ("solo nadie vacio desaparece desaparecen", "solo"), ("celular telefono pantalla senal", "telefonos"),
          ("rie rien feliz fiesta celebran", "fiesta"), ("casa casas ventana vecinos", "casas"),
          ("cuarto cama dormir dormi casa habitacion desperte", "cuarto"), ("hospital medico doctor enfermo", "hospital"),
          ("estadio cancha pelota partido jugar", "cancha"), ("cielo arriba alto desde", "arriba"),
          ("miedo cara grito vi senti entendi", "cara"), ("yo mi me", "heroe")]


def normal(w: str) -> str:
    n = unicodedata.normalize("NFKD", str(w).lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in n if not unicodedata.combining(c)))


def plan_automatico(narracion: str) -> list[dict]:
    """Sin IA: corta cada ~7 palabras y elige la escena por las palabras dichas."""
    palabras = narracion.split()
    plan, relleno = [], ["avenida", "cara", "casas", "arriba"]
    for i in range(0, len(palabras), 7):
        trozo = [normal(p) for p in palabras[i:i + 7]]
        tipo = next((t for claves, t in CLAVES if set(claves.split()) & set(trozo)), None)
        anterior = plan[-1]["tipo"] if plan else None
        if tipo is None or tipo == anterior:
            tipo = next(t for t in relleno[len(plan) % 4:] + relleno if t != anterior)
        plan.append({"tipo": tipo, "palabra": normal(palabras[i]), "expresion": "worried" if i else "wow"})
    return plan


def limpiar_plan(respuesta: dict) -> list[dict]:
    plan = []
    for e in (respuesta.get("escenas") or [])[:20]:
        if isinstance(e, dict) and e.get("tipo") in TIPOS:
            plan.append({"tipo": e["tipo"], "palabra": normal(e.get("palabra", "")),
                         "expresion": e.get("expresion") if e.get("expresion") in EXPRESIONES else "smile"})
    if len(plan) < 8:
        raise ValueError(f"La IA devolvio solo {len(plan)} escenas validas")
    return plan


def construir_story_js(plan: list[dict]) -> str:
    return PLANTILLA.replace("__PLAN__", json.dumps(plan))


PLANTILLA = r"""// Generado por director.py: plan de escenas + motor fijo
import { camFromKeys, ramp } from "./motion.js";
import { Char, P, makePhoneProp } from "./char3d.js";
import { WO } from "./data.js";

const PLAN = __PLAN__;
const lastSec = WO.length ? WO[WO.length - 1][1] : 40;
export const TOTAL = Math.max(30 * 20, Math.ceil((lastSec + 1.2) * 30));
const T = 1000;
const norm = (w) => String(w).toLowerCase().normalize("NFKD").replace(/[^a-z0-9]/g, "");

// Cada escena empieza cuando se dice su palabra; si no aparece, se reparte el tiempo
const starts = [0];
let idx = 0;
for (let i = 1; i < PLAN.length; i++) {
  const prev = starts[i - 1];
  const even = prev + Math.max(30, Math.round((TOTAL - prev) / (PLAN.length - i + 1)));
  let f = even;
  for (let j = idx; j < WO.length; j++) {
    const wf = Math.round(WO[j][1] * 30);
    if (norm(WO[j][0]) === PLAN[i].palabra && wf >= prev + 30 && wf <= even + 60) { f = wf; idx = j + 1; break; }
  }
  if (f >= TOTAL - 20) break;
  starts.push(f);
}

const base = { fog: [78, 190], tint: "#ffffff", shadowSize: 24, vig: 0.04, ink: false };
export const LIGHTS = {
  townDay:    { ...base, top: "#69b9ff", hor: "#c8e8ff", sky: "#f4f9ff", ground: "#b2bbc6", hemiI: 1.48, sunCol: "#fffaf0", sunI: 1.8, az: -22, el: 56, exposure: 0.93, sat: 1.14 },
  townSunset: { ...base, top: "#6f86d6", hor: "#ffbe9a", sky: "#ffe6d4", ground: "#9aa0b4", hemiI: 1.3, sunCol: "#ffd2a2", sunI: 1.65, az: -36, el: 30, exposure: 0.94, sat: 1.15 },
  townNight:  { ...base, top: "#203060", hor: "#4a649c", sky: "#9cb4e8", ground: "#464a64", hemiI: 1.15, sunCol: "#b8d0ff", sunI: 1.35, az: 30, el: 44, exposure: 0.95, sat: 1.1 },
};

const DEFS = [
  [-2.0, -2.2, "#f6d24e", "#c29448", "short"], [1.8, -3.4, "#f28ea4", "#ca9c50", "fringe"],
  [-0.8, -6.2, "#50ace8", "#4a3020", "short"], [3.1, -5.0, "#86d85e", "#2b2420", "short"],
  [-3.0, -8.0, "#c494e8", "#262630", "side"], [0.9, -9.8, "#f6a04a", "#c09248", "bob"],
  [2.8, -11.5, "#4da2e2", "#4f3220", "short"], [-1.6, -13.0, "#8ad464", "#5a3a22", "fringe"],
];
let CAST = null;
const cast = () => CAST || (CAST = DEFS.map((d) => {
  const ch = new Char({ topCol: d[2], hair: { style: d[4], col: d[3] } });
  const tel = makePhoneProp();
  ch.holdChest(tel, [0, 0.25, 0.34], [0, 0, 0]);
  tel.visible = false;
  return { ch, tel, x: d[0], z: d[1] };
}));

// camara: [posicion inicial, mirada, posicion final, fov]
const CAMS = {
  avenida:   [[T, 4.1, 7.6], [T, 2.6, -22], [T, 3.2, 4.6], 50],
  heroe:     [[T - 2.6, 1.7, 1.6], [T - 2.0, 1.3, -2.2], [T - 2.1, 1.5, 0.6], 40],
  casas:     [[T + 3.2, 2.3, 2.4], [T - 2.0, 1.4, -6.0], [T + 1.8, 2.0, 0.8], 46],
  telefonos: [[T, 2.2, 3.4], [T, 1.3, -5.0], [T, 1.8, 1.8], 44],
  miran:     [[T, 2.0, 2.4], [T, 1.4, -5.0], [T, 1.7, 0.6], 42],
  correr:    [[T + 2.5, 3.0, 5.0], [T, 1.2, -7.0], [T - 1.0, 2.6, 3.6], 50],
  solo:      [[T, 3.6, 5.0], [T, 1.2, -6.0], [T, 2.0, 0.0], 44],
  autobus:   [[T - 1.6, 2.6, 4.8], [T + 0.4, 1.7, -7.0], [T + 0.8, 2.1, 3.6], 48],
  portal:    [[T + 1.0, 2.6, 1.0], [T, 1.6, -14.5], [T + 0.3, 2.0, -4.5], 44],
  reloj:     [[T - 2.0, 5.0, -18], [T - 13.5, 8.2, -34], [T - 4.5, 5.6, -22], 36],
  fuente:    [[T + 2.5, 3.4, -4.0], [T, 1.0, -14], [T - 1.0, 2.6, -7.0], 46],
  noche:     [[T, 2.4, 5.0], [T, 2.0, -16], [T, 1.9, 2.0], 48],
  cara:      [[T + 0.25, 1.5, -0.55], [T, 1.27, -3], [T + 0.08, 1.47, -1.05], 34],
  arriba:    [[T + 9, 17, 9], [T, 0, -13], [T + 5, 14, 5], 48],
  cuarto:    [[1.1, 1.9, 3.9], [0, 1.05, -0.8], [0.4, 1.7, 3.2], 46],
  hospital:  [[401.0, 1.9, 3.9], [400, 1.05, -0.8], [400.3, 1.7, 3.2], 46],
  cancha:    [[302.5, 2.4, 5.5], [300, 1.3, -2], [300.5, 1.9, 4.2], 48],
  fiesta:    [[T - 2.0, 2.6, 3.8], [T, 1.6, -6.0], [T + 2.0, 2.2, 2.6], 46],
};
const LUZ = { noche: "townNight", portal: "townSunset", autobus: "townSunset", solo: "townSunset", reloj: "townSunset" };

const mundo = (f, W, s) => {
  const set = { cuarto: ["bd", 0], hospital: ["hp", 400], cancha: ["sd", 300] }[s.tipo];
  for (const k of ["bd", "sr", "fr", "sd", "hp", "tw"]) W[k].g.visible = k === (set ? set[0] : "tw");
  const tipo = s.tipo, t = ramp(f, s.a, s.b);
  for (const [k, on] of [["bus", "autobus"], ["door", "portal"], ["fountain", "fuente"]])
    if (W.tw[k]) W.tw[k].visible = tipo === on;
  if (W.tw.signGrp) W.tw.signGrp.visible = tipo === "avenida";
  if (W.tw.bus) W.tw.bus.position.x = -12 + 14 * t;
  if (tipo === "reloj") { W.tw.mG.rotation.z = -f * 0.3; W.tw.hG.rotation.z = -f * 0.03; }
  (W.tw.cars || []).forEach((car, i) => { car.position.z = -24 - 9 * i + ((f * 0.05) % 16); });
  cast().forEach((p, i) => {
    if (set) {
      // interiores: solo el protagonista y, si caben, dos personajes mas
      if (i > 2) return;
      p.tel.visible = false;
      const x = [0, -1.2, 1.3][i], z = [0.2, -0.5, -0.4][i];
      const pose = i === 0 && tipo === "cancha" ? P.run(f) : i === 0 ? P.idle(f) : P.idle(f + 40 * i);
      p.ch.set(f + i * 11, { pos: [set[1] + x, 0, z], rot: [0, 0.5, -0.5][i], pose, expr: s.expresion });
      return;
    }
    if (tipo === "cara" && i > 0 && p.z > -6) return;
    if (tipo === "solo" && i > 0) return;
    const ph = f + i * 11;
    let x = p.x, z = p.z, rot = 0, pose = P.idle(ph);
    if (tipo === "avenida" || tipo === "casas") { pose = P.walk(ph, 0.7); z += t * 0.9; }
    if (tipo === "telefonos") pose = P.holdFront(ph, 0);
    if (tipo === "correr") { pose = P.run(ph); rot = Math.PI; z -= t * 6; }
    if (tipo === "fiesta") pose = i % 2 ? P.cheer() : P.wave(ph);
    if (tipo === "autobus" || tipo === "portal") { x = p.x < 0 ? -3.3 + (i % 3) * 0.4 : 3.0 + (i % 2) * 0.4; rot = x < 0 ? 0.7 : -0.7; }
    if (tipo === "fuente") { x = (i % 2 ? 2.6 : -2.6) + p.x * 0.3; }
    if (tipo === "solo") { x = 0; z = -5; pose = P.headScratch(); }
    if (tipo === "cara" && i === 0) { x = 0; z = -3; }
    p.tel.visible = tipo === "telefonos";
    p.ch.set(ph, { pos: [T + x, 0, z], rot, pose, expr: s.expresion });
  });
};

export const SHOTS = starts.map((a, i) => {
  const s = { ...PLAN[i], a, b: i + 1 < starts.length ? starts[i + 1] : TOTAL };
  const [p0, look, p1, fov] = CAMS[s.tipo];
  s.light = LUZ[s.tipo] || "townDay";
  s.cam = [{ f: s.a, pos: p0, look, fov }, { f: s.b, pos: p1, look, fov: fov - 2 }];
  return s;
});

export const shotAt = (f) => SHOTS.filter((s) => f >= s.a && f < s.b).pop() || SHOTS[SHOTS.length - 1];
export const camAt = (f) => camFromKeys(shotAt(f).cam, f, { kicks: [] });
export const lightKey = (f) => shotAt(f).light;
export const dofAt = () => ({ cInf: 0 });
export const flashAt = () => 0;
export const worldAt = (f, W) => mundo(f, W, shotAt(f));
export const actorsAt = () => [];
"""
