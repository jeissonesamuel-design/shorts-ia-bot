---
name: shorts-animados-vaya-historia
description: "Make vertical (1080x1920) animated cartoon Shorts in Spanish with 3D characters, 3D sets, text cards, ElevenLabs narration and music. Use for any request to create, script or render this kind of short."
---

# Animated story/curiosity Shorts ("Vaya Historia" format)

Output: one MP4, 1080x1920, 30 fps, **30–45 s (hard limit: never over 45 s)**. The narrator tells a REAL story with a killer hook and a twist. One or two short dialogue lines are spoken by on-screen cartoon characters, with lip sync. Every key fact pops up as a bold text card. The music sits about 20 dB under the voice. The whole pipeline is automated: script → voices → timing → 3D shots → render → audio → mix → MP4.

Talk to the user in their language. The VIDEO language (voices, on-screen text, title, description) is Spanish. Work autonomously. Show a draft only when it is useful.

## 0. Setup (once per machine)

```bash
cp -r <skill>/template ~/shorts/<slug> && cd ~/shorts/<slug> && ./setup.sh
```

Requirements:
- node 18+, python3, ffmpeg.
- `setup.sh` installs three@0.160 and playwright (chromium). It also installs vosk, numpy and pillow, and downloads the Vosk Spanish model to `models/`.
- If the network blocks alphacephei.com, ask the user to attach `vosk-model-small-es-0.3.zip`.

Smoke test:

```bash
W=540 H=960 node render.mjs /tmp/t "100,800,1500" 540
```

This renders the bundled example (Randy Gardner). Look at the frames.

### 0b. 3D characters module (once per project)

The characters are REAL 3D posable toy-style dolls, not flat cards. They can be seen from the back or the side, they sit, lie down, walk and run. A prop placed in a hand moves with that hand. Every new project needs:
1. `web/char3d.js`: write it from the appendix at the end of this file (copy it verbatim).
2. In `web/index.html`, the importmap must also contain `"three/addons/":"./node_modules/three/examples/jsm/"`.

## 1. Pick the topic (research first)

Before you write:
- Use web search to see what is trending, and to VERIFY every number, date and name with 1–2 searches.
- Write your own version. Never copy another creator's script.
- If a fact is uncertain, soften it ("intentó venderla otra vez", not "la vendió dos veces").

## 2. Script

Total spoken length: about 100–130 words for the narrator, plus 1–2 dialogue lines of one short sentence each. After speed-up this lands at 30–45 s. If the draft is longer, CUT context and setup, never the hook or the twist. Measure the final mix duration; if it is over 45 s, trim the script and regenerate before delivering.

Structure:
1. **Hook:** open with a surprising fact or a "¿Qué pasa si…?" question, and show it as a big text card at the start.
2. **Setup:** who, when, why — only 1–2 concrete details (they become text cards).
3. **Escalation:** the plan or the days step by step, fast.
4. **Dialogue moment (optional, max 2):** put them where a character's reaction is funnier or more vivid than narration. Examples: "¡Eh, tú! ¿Qué haces ahí parado?… Ah. Es una señal." or "¿Un soborno? Entonces sí que es un funcionario de verdad."
5. **Twist:** "Pero aquí viene lo raro / el giro…" followed by an unexpected consequence.
6. **Ending:** a short closing line.

Writing rules:
- Write numbers as words for TTS ("mil novecientos sesenta y cuatro").
- Use "…" for dramatic pauses.

## 3. Voices (ElevenLabs connector)

Use `creative_generate_speech` with model `eleven_v4` and `generations_count: 1`. Make one call for the full narration and one call per dialogue line. Launch them all in parallel. When `creative_get_flow_run_status` reports them complete, download each `content_url` with curl to `dlg/<name>0.mp3`.

Inline v4 direction tags work, e.g. `[susurrando, con complicidad]`, `[agotado, confuso]`, `[sorprendido, luego aliviado]`.

Voice IDs that worked (they must exist in the user's account; otherwise pick with `creative_list_voices`):

| Role | Voice | ID |
|---|---|---|
| Narrator (energetic, punchy) | Juanjo Viral | `30jLfQdV8RTduXvosh02` |
| Young guy | Efrayn | `1MxuWc12WPRxDkgfT3kj` |
| Deep / older man | Kurry Caché | `zuKOnzM8OJyC1IQIhCHR` |
| Rogue / con man | Johnny The Rogue | `HMCmDsbKeaSZp5LMOYKR` |
| Rough | Leónidas | `YKrm0N1EAM9Bw27j8kuD` |
| Female | NATALIA | `zJtOCbdQjTZt7YZtkRDP` |
| Neutral man | Fernando | `qCpeKeRp8nkdJgckZbTo` |

Never re-call a generation "to retry": it charges again.

**Word timings: use ElevenLabs' own timestamps (preferred).** The completed `creative_get_flow_run_status` result includes `media[0].words` with the exact start and end of every word. Bracket tags like `[rápido]` show up there as words; skip them. Then:
- Speed up the take with `atempo` only. Do NOT use `silenceremove`, because it shifts the timings: `ffmpeg -i dlg/narr0.mp3 -af atempo=1.05 dlg/narr.mp3`. Use 1.04–1.10.
- Write `dlg/narr.json` as `[{word (accent-free lowercase), start: t/R, end: next_t/R - 0.02, conf: 1}]`, where R is the atempo factor.
- Keep the original spelled words (accents, punctuation) in `web/words_raw.js` as `RAW`, plus `CHUNKS` (2–5 word caption groups that break on punctuation or pauses over 0.25 s) for karaoke captions.

Fallback, only if no timestamps are available:

```bash
scripts/prep_voice.sh narr 1.12      # narrator 1.10–1.15
scripts/prep_voice.sh r1 1.05        # dialogue 1.03–1.06
```

This uses Vosk, which mishears names. If the Vosk model can't be downloaded, run `silencedetect` and spread each phrase's words across its speech segment in proportion to their length.

## 4. Assemble the voice track (`plan.json`)

Cut the narration at sentence ends (use the word end times from step 3) and insert the dialogue clips between the pieces.

Fields of `plan.json`:
- `sources`: each speaker's audio file.
- `clips`: `[source, start_s, end_s]` for each piece; 99 means "to the end".
- `plan`: the order of clips. A number in the list is silence in seconds; use 0.25–0.35 around dialogue.
- `mouth_groups`: which clip sources animate which on-screen mouth.

Run:

```bash
python3 scripts/assemble.py
```

It writes:
- `voice.wav`
- `work/words_out.json`
- `web/data.js`, with MOUTH (per-frame lip levels 0–3 per speaker) and WO (word timeline).

It also prints **TOTAL frames**, every clip's output time, and every word with its OUTPUT time. Use those to anchor the story.

## 5. Build the video: `web/sets.js` + `web/story.js`

Read `reference/engine_api.md` (cast, props, poses, fx, helpers) and `reference/framing.md` (the rules that fix most visual bugs) first. Then copy the example and adapt it:
- `template/web/{sets,story}.js`: "11 días sin dormir" (bedroom, night street, science fair, stadium, hospital).

### `sets.js`

`buildAll()` returns named sets. Each set is a `THREE.Group` **1000 m apart** on x (x=0, 1000, 2000…). At 100 m apart, a 200–400 m ground plane from one set showed up in the next set (green grass under Venus, a city inside the Sagrada Familia shot). Keep every ground plane smaller than the gap.

Build everything as real 3D objects with toon materials: beds, vans, helicopters, horses, towers, planets. The engine draws ink outlines on all meshes automatically. Useful extras:
- `InstancedMesh` for crowds, cars or debris (hundreds of objects).
- Low-poly `IcosahedronGeometry` with `flatShading` and vertex colors for planets.
- Canvas textures for screens, calendars and signs.

Expose every object the story animates, and give it a sensible default (hidden or reset) in a `reset(W)` that runs at the top of `worldAt`.

Building blocks:
- Floors and walls: `tbox`, `room()`.
- Painted textures: `T.wallpaper / planks / checker / plaster / tiles / wainscot / rug / sign(text)`.
- Custom canvas textures: `ctex(key, w, h, draw)` for posters, facades, crowds, landmarks.
- Landmarks look great as one canvas-painted transparent plane (see `eiffelTex`).

Expose objects the story animates, e.g. `{ g, sg }` (a sign to hide) or `{ hG, mG }` (clock hands).

### `story.js`

- Set `TOTAL` from the assemble output.
- Build a `D` table of anchors: `wf("word", afterSeconds)` gives the frame of the first output word with that prefix at or after that time. Words are accent-free, lowercase, prefix match. Use the printed timeline for the `after` values.
- Define characters with `char3d.js` (see "3D characters" below). Create them lazily, once, inside `worldAt`, never at import time.
- Make 14–18 shots, each 2.5–6 s long. A shot is `{ a, b, light, cam: [K(f, pos, look, fov, {roll})...], kicks, wobble, blur, actors(f), world(f, W) }`. Shot boundaries sit about 2–4 frames before the anchor word.
- Each shot has a `world(f, W, C)` that poses the 3D characters and props.
- `actors(f)` returns only 2D overlays: fx `fx(...)`, world-anchored cards `tx(...)` and screen cards `hud(...)`.
- `worldAt` = `Char.hideAll(); reset(W); shot.world(f, W, C)`.
- Dialogue: give the speaking character `spk: "<mouth group>"` and the lips move automatically.
- Text cards appear on the anchor word with `pop(f, D.word)`:
  - `TC("TEXT", bg)` for normal cards.
  - `textCard("DÍA 4", {size:160,...})` for big counters.
  - Place them with `hud(id, f, card, dy, widthFrac)`: dy ≈ +0.38 top, −0.36 bottom, 0 centre.
  - Max about 26 characters. One or two cards on screen at once.
- Every shot needs motion:
  - a camera push-in (two keys);
  - optional `kicks` (camera punch on a reveal), `wobble` (dizzy), `blur: f => strength` (blurred vision);
  - `flashAt` white flashes on 3–4 big beats;
  - expression changes on the beat;
  - arm-pose changes (`A2.point`, `A2.cheer`, `A2.head`…);
  - `walk()` for moves;
  - `opacity` for ghosts or hallucinations.

### 3D characters (`char3d.js`)

```js
import { Char, P } from "./char3d.js";
const pepe = new Char({ topCol:"#3f7ad8", pants:"#1d1e2e", hair:{style:"short", col:"#3a2418"} });
// in a shot's world(f, W, C):
pepe.set(f, { pos:[x,y,z], rot: yawRadians, pose: P.walk(f), expr: "smile", talk: MOUTH_level, look:[yaw,pitch] });
```

**Look options:**
- Body: `skin`, `topCol`, `pants`, `shoes`.
- `top`: `"hoodie"` or `"pyjama"`.
- `short` (short sleeves), `shorts`, `belly`.
- `hair.style`: `short`, `spiky`, `bob`, `long`, `ponytail`, `bald`, `none`.
- `hat`: `helmet` (hard hat), `cap` or `beanie`, with `hatCol`.
- `glasses`.
- `mask: "#1d1d22"` for a balaclava.

**Expressions:** `neutral`, `smile`, `grin`, `laugh`, `shock`, `wow`, `worried`, `sad`, `angry`, `scream`, `sly`, `sleep`, `cold` (chattering teeth). `talk` (0–3) opens the mouth for lip-sync. Pass `MOUTH` levels for a speaking character.

**Poses (`P.*`):** `idle(f)`, `walk(f, speed)`, `run(f)`, `sit()` (put a stool or chair under the hips at y≈0.36), `lie()`, `point("R")`, `up()`, `cheer()`, `wave(f)`, `hold()` (both hands forward), `holdUp()` (carrying overhead), `headScratch()`, `handsHead()`, `shrug()`, `kick()`, `hammer(f)`, `reach(side, fwd, out, elbow)`.
- Combine them: `P.mix(a, b, t)`.
- Custom pose: `P.with({ armR:[forward, out, twist, elbow], legL:[forward, out, knee], torso:[pitch,yaw,roll], head:[yaw,pitch,roll], hipY, root:[pitch,roll] })`. All angles are in degrees.

**Facing:** `rot` 0 faces +z (toward a camera at +z), `rot: Math.PI` shows the back, ±π/2 shows the profile. USE back and side views: "walking toward the bank" is shot from behind, "hammering on the tower" in 3/4 view.

**Lying in bed:** `pose: P.lie()`, `pos: [x, mattressTop + 0.13, zHead + 1.5]`. The head points to −z, the face looks up, and the chin is tucked so a camera at the feet sees the face. The duvet must be about 0.3 m thick to cover the body. Spinning in bed ("la croqueta"): add `rot: f * k`, which rotates around the body's long axis.

**Hands that really do the action (the user insists on this):**
- `pepe.hold("R", prop, offset, rot)` parents a prop (fork, hammer, book, leash) to the hand, so it follows every pose. A hammer needs `rot:[Math.PI,0,0]` so its head sticks out beyond the fist.
- For big props held in both hands (a bed, a book, a box), each frame put the object at the midpoint of `pepe.hand("L")` and `pepe.hand("R")`, rotated so its long side runs across the body.
- For milk, sparks or leashes, start the effect at `pepe.hand("R")`.

**Animals and other characters:** build them from spheres, capsules and cones in `sets.js`, with groups for the head and jaw. A talking animal opens its jaw by moving it DOWN (`jaw.position.y -= 0.11*k`) and shows a dark mouth interior. Turn its head toward whoever it is talking to.

**Scale:** `scale: 2` makes a hero shot of a tiny character in a huge set read clearly.

## 6. Test renders (always, before the full render)

```bash
W=540 H=960 node render.mjs /tmp/t "60,150,260,…one frame per shot…" 540 && python3 scripts/contact.py /tmp/t
```

Look at `/tmp/contact.jpg`. Check:
- Are faces inside the frame and not too close?
- Are both characters of a two-shot visible?
- Are cards readable and not cut?
- Is the landmark or sign visible?

Fix, then re-test only the shots that changed. Usually 2–3 rounds.

## 7. Full render, audio, master

```bash
./render_par.sh <TOTAL> 2                 # 2 parallel browsers, ~1.5–2 fps at 1080x1920 (≈15–20 min for 75 s)
cp <skill>/template/cues.py cues.py       # then edit the cues for this story
python3 scripts/audio.py cues.py          # music + SFX stems
./finish.sh <name>                        # EQ, mix, -14 LUFS, encode -> out/<name>.mp4
```

Run the audio steps while the render runs.

`cues.py`:
- **SEC** music sections: level 2 for the hook, reveals and twist; level 1 for narration; level 0 under dialogue.
- **BRAAMS:** hit times for the hook and twist.
- **`sfx_cues()`:** one SFX per card or beat, timed with `ws("word", after)` (seconds). Use: pop on every card, whoosh before cuts, thunk and sting on reveals, kaching for money, ticks for clocks, crickets for awkward silence, wahwah for fails, cheer for wins.

Loudness rules (the user complained twice; keep them):
- Music ≈ −20 dB under the voice (`mix.py` gm = 0.075). It should be audible but never compete with speech.
- SFX ≈ −11 dB.
- Final master −14 LUFS.
- No guitar plucks.
- If the user says the music is too loud, lower `gm` (0.05) and remux only the audio:

```bash
ffmpeg -i out/x.mp4 -i audio/master.wav -map 0:v -map 1:a -c:v copy -c:a aac out/x_v2.mp4
```

## 8. Deliver and schedule

Send the MP4 to the user.

Title formula: a question or claim, one CAPS word, an emoji, and #shorts. Example: "¿Qué pasa si NO DUERMES 11 días? 😵 (caso real) #shorts".

Description: 2–3 sentences that tease the twist without revealing it, a question to drive comments, and 5–6 hashtags. Check that the hashtags are plain ASCII.


## Checklist before delivering
- [ ] Facts verified; the twist is true.
- [ ] Final duration is 30–45 s (never over 45 s).
- [ ] Every shot moves; no shot is longer than about 6 s.
- [ ] Contact sheet checked: no cut faces, cards or characters.
- [ ] Dialogue lips move; the narrator has no on-screen mouth.
- [ ] Music about −20 dB under the voice; −14 LUFS.
- [ ] Title, description and hashtags written.
- [ ] Characters are 3D (char3d), with hands visibly doing each action, and back/side views where the story calls for them.

## Appendix: `web/char3d.js` (write this file verbatim)

```js
// char3d.js — real 3D articulated cartoon characters (chunky toy style), posable, with face expressions,
// lip-sync, props in the hands, and any camera angle (front, side, back, top).
//   import { Char, P } from "./char3d.js";
//   const pepe = new Char({ skin, hair:{style,col}, top, topCol, pants, shoes, hat, hatCol, glasses, mask });
//   // every frame (worldAt):  Char.hideAll();  pepe.set(f, { pos:[x,y,z], rot:0, pose:P.walk(f), expr:"smile", talk:0..3, look:[yaw,pitch] });
//   pepe.hand("R") -> THREE.Vector3 world position of the right hand;  pepe.hold("R", object3d) parents a prop to the hand.
// Units: metres. Height ≈ 1.55 m. rot = yaw in radians (0 = facing +z, i.e. toward a camera placed at +z).
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { toon, basic, scene } from "./engine.js";

const D2R = Math.PI / 180;
const rbox = (w, h, d, r = 0.04) => new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2 - 0.001, h / 2 - 0.001, d / 2 - 0.001));
const mesh = (parent, geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; parent.add(m); return m; };
const grp = (parent, x = 0, y = 0, z = 0) => { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); return g; };
const shade = (hex, k) => { const c = new THREE.Color(hex); c.multiplyScalar(k); return "#" + c.getHexString(); };

const faceCache = new Map();
const faceTex = (key, draw) => {
  let t = faceCache.get(key); if (t) return t;
  const c = document.createElement("canvas"); c.width = 512; c.height = 376; const g = c.getContext("2d");
  draw(g); t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; faceCache.set(key, t); return t;
};
export const EXPR = {
  neutral: { eyes: "open", brows: "flat", mouth: "flat" },
  smile: { eyes: "open", brows: "up", mouth: "smile" },
  grin: { eyes: "happy", brows: "up", mouth: "grin" },
  laugh: { eyes: "happy", brows: "up", mouth: "laugh" },
  shock: { eyes: "wide", brows: "high", mouth: "O" },
  wow: { eyes: "wide", brows: "high", mouth: "smileOpen" },
  worried: { eyes: "open", brows: "worried", mouth: "wavy" },
  sad: { eyes: "half", brows: "worried", mouth: "frown" },
  angry: { eyes: "open", brows: "angry", mouth: "shout" },
  scream: { eyes: "wide", brows: "angry", mouth: "scream" },
  sly: { eyes: "half", brows: "sly", mouth: "smirk" },
  sleep: { eyes: "closed", brows: "flat", mouth: "flat" },
  cold: { eyes: "open", brows: "worried", mouth: "chatter" },
};
const drawFace = (g, e, blink, talk, skin, blush) => {
  g.clearRect(0, 0, 512, 376);
  const ink = "#1d1420", L = 168, R = 344, EY = 128;
  if (blush) { g.fillStyle = "rgba(240,110,110,0.35)"; for (const x of [L - 50, R + 50]) { g.beginPath(); g.ellipse(x, EY + 90, 40, 22, 0, 0, 7); g.fill(); } }
  const eyes = blink ? "closed" : e.eyes;
  for (const x of [L, R]) {
    g.lineWidth = 12; g.strokeStyle = ink; g.lineCap = "round";
    if (eyes === "closed") { g.beginPath(); g.arc(x, EY - 10, 36, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke(); continue; }
    if (eyes === "happy") { g.beginPath(); g.arc(x, EY + 20, 36, 1.15 * Math.PI, 1.85 * Math.PI); g.stroke(); continue; }
    const r = eyes === "wide" ? 60 : 50, ry = eyes === "half" ? r * 0.55 : r;
    g.fillStyle = "#ffffff"; g.beginPath(); g.ellipse(x, EY, r * 0.9, ry, 0, 0, 7); g.fill(); g.lineWidth = 6; g.stroke();
    g.fillStyle = ink; g.beginPath(); g.ellipse(x + 2, EY + (eyes === "half" ? 4 : 2), r * 0.42, Math.min(ry, r * 0.5), 0, 0, 7); g.fill();
    g.fillStyle = "#ffffff"; g.beginPath(); g.arc(x + 13, EY - 12, 9, 0, 7); g.fill();
    if (eyes === "half") { g.fillStyle = skin; g.fillRect(x - r - 4, EY - r - 10, 2 * r + 8, r * 0.75); g.lineWidth = 7; g.beginPath(); g.moveTo(x - r * 0.95, EY - ry * 0.55); g.lineTo(x + r * 0.95, EY - ry * 0.55); g.stroke(); }
  }
  g.lineWidth = 14; g.strokeStyle = ink;
  const brow = (x, s) => { const b = e.brows, y = EY - 72; let a = 0, dy = 0;
    if (b === "up") dy = -6; if (b === "high") dy = -16; if (b === "worried") a = 0.35 * s; if (b === "angry") a = -0.4 * s; if (b === "sly") a = s < 0 ? -0.3 : 0.15;
    g.save(); g.translate(x, y + dy); g.rotate(a); g.beginPath(); g.moveTo(-36, 0); g.quadraticCurveTo(0, -10, 36, 0); g.stroke(); g.restore(); };
  brow(L, -1); brow(R, 1);
  const MX = 256, MY = 292; g.lineWidth = 11; g.save(); g.translate(MX, MY); g.scale(1.45, 1.45); g.translate(-MX, -MY); g.strokeStyle = ink;
  let m = e.mouth; if (talk > 0) m = "talk" + Math.min(3, Math.round(talk));
  const open = (w, h, teeth) => { g.fillStyle = "#5a1a24"; g.beginPath(); g.ellipse(MX, MY, w, h, 0, 0, 7); g.fill(); g.stroke(); if (teeth) { g.fillStyle = "#ffffff"; g.fillRect(MX - w * 0.6, MY - h + 3, w * 1.2, Math.min(12, h * 0.4)); } g.fillStyle = "#e06070"; g.beginPath(); g.ellipse(MX, MY + h * 0.5, w * 0.55, h * 0.35, 0, 0, Math.PI); g.fill(); };
  switch (m) {
    case "flat": g.beginPath(); g.moveTo(MX - 22, MY); g.lineTo(MX + 22, MY); g.stroke(); break;
    case "smile": g.beginPath(); g.arc(MX, MY - 22, 30, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke(); break;
    case "smirk": g.beginPath(); g.moveTo(MX - 22, MY + 2); g.quadraticCurveTo(MX + 8, MY + 8, MX + 26, MY - 8); g.stroke(); break;
    case "frown": g.beginPath(); g.arc(MX, MY + 26, 26, 1.2 * Math.PI, 1.8 * Math.PI); g.stroke(); break;
    case "wavy": g.beginPath(); g.moveTo(MX - 26, MY); for (let i = 0; i <= 4; i++) g.lineTo(MX - 26 + i * 13, MY + (i % 2 ? -6 : 4)); g.stroke(); break;
    case "chatter": g.fillStyle = "#ffffff"; g.fillRect(MX - 26, MY - 9, 52, 18); g.strokeRect(MX - 26, MY - 9, 52, 18); g.beginPath(); g.moveTo(MX - 26, MY); g.lineTo(MX + 26, MY); g.stroke(); break;
    case "grin": g.fillStyle = "#ffffff"; g.beginPath(); g.moveTo(MX - 34, MY - 12); g.quadraticCurveTo(MX, MY + 34, MX + 34, MY - 12); g.closePath(); g.fill(); g.stroke(); break;
    case "smileOpen": open(24, 20, true); break;
    case "laugh": open(30, 26, true); break;
    case "O": open(16, 22); break;
    case "shout": open(30, 22, true); break;
    case "scream": open(36, 36, true); break;
    case "talk1": open(16, 8); break; case "talk2": open(20, 15, true); break; case "talk3": open(24, 22, true); break;
    default: g.beginPath(); g.moveTo(MX - 22, MY); g.lineTo(MX + 22, MY); g.stroke();
  }
  g.restore();
};

const base = () => ({ torso: [0, 0, 0], head: [0, 0, 0], armL: [0, 8, 0, 8], armR: [0, 8, 0, 8], legL: [0, 0, 0], legR: [0, 0, 0], hipY: 0, root: [0, 0] });
const mix = (a, b, t) => { const o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((v, i) => v + ((b[k] ? b[k][i] : v) - v) * t) : a[k] + ((b[k] ?? a[k]) - a[k]) * t; return o; };
const with_ = (o) => ({ ...base(), ...o });
export const P = {
  stand: () => base(),
  idle: (f) => with_({ torso: [1.5 * Math.sin(f / 25), 0, 1.2 * Math.sin(f / 31)], head: [3 * Math.sin(f / 40), 0, 0], armL: [2 * Math.sin(f / 25), 8, 0, 10], armR: [-2 * Math.sin(f / 25), 8, 0, 10] }),
  walk: (f, speed = 1) => { const s = Math.sin((f / 30) * Math.PI * 2 * 1.6 * speed), c = Math.cos((f / 30) * Math.PI * 2 * 1.6 * speed);
    return with_({ torso: [4, 0, 0], armL: [-35 * s, 8, 0, 20], armR: [35 * s, 8, 0, 20], legL: [32 * s, 0, Math.max(0, -40 * c)], legR: [-32 * s, 0, Math.max(0, 40 * c)], hipY: -0.02 * Math.abs(c) }); },
  run: (f) => { const s = Math.sin((f / 30) * Math.PI * 2 * 2.6), c = Math.cos((f / 30) * Math.PI * 2 * 2.6);
    return with_({ torso: [14, 0, 0], armL: [-60 * s, 12, 0, 85], armR: [60 * s, 12, 0, 85], legL: [55 * s, 0, Math.max(10, -80 * c)], legR: [-55 * s, 0, Math.max(10, 80 * c)], hipY: 0.05 * Math.abs(s) }); },
  sit: (o = {}) => with_({ legL: [88, 4, 88], legR: [88, -4, 88], hipY: -0.36, armL: [25, 8, 0, 40], armR: [25, 8, 0, 40], ...o }),
  lie: (o = {}) => with_({ root: [-90, 0], head: [0, 32, 0], armL: [0, 6, 0, 5], armR: [0, 6, 0, 5], ...o }),
  point: (side = "R") => with_({ [side === "R" ? "armR" : "armL"]: [85, 10, 0, 0], head: [side === "R" ? -10 : 10, 0, 0] }),
  up: () => with_({ armL: [170, 15, 0, 5], armR: [170, 15, 0, 5] }),
  cheer: () => with_({ armL: [150, 40, 0, 20], armR: [150, 40, 0, 20], head: [0, -10, 0] }),
  wave: (f) => with_({ armR: [150, 30 + 15 * Math.sin(f / 3), 0, 30] }),
  hold: () => with_({ armL: [55, 18, 0, 45], armR: [55, 18, 0, 45] }),
  holdUp: () => with_({ armL: [160, 25, 0, 30], armR: [160, 25, 0, 30] }),
  headScratch: () => with_({ armR: [150, 40, 0, 120], head: [0, 8, -8] }),
  handsHead: () => with_({ armL: [150, 45, 0, 130], armR: [150, 45, 0, 130], head: [0, 8, 0] }),
  shrug: () => with_({ armL: [20, 45, 0, 90], armR: [20, 45, 0, 90], head: [0, 0, 8] }),
  kick: () => with_({ torso: [-15, 0, 0], legR: [95, 0, 0], legL: [-10, 0, 0], armL: [40, 50, 0, 20], armR: [-30, 40, 0, 10] }),
  hammer: (f) => with_({ armR: [100 + 50 * Math.max(0, Math.sin(f / 3)), 10, 0, 60], torso: [8, 0, 0] }),
  reach: (side = "R", fwd = 60, out = 10, el = 10) => with_({ [side === "R" ? "armR" : "armL"]: [fwd, out, 0, el], torso: [10, 0, 0] }),
  mix, with: with_,
};

const ALL = [];
export class Char {
  constructor(look = {}, parent = scene) {
    const L = { skin: "#f0c8a0", hair: { style: "short", col: "#3a2418" }, top: "hoodie", topCol: "#3f7ad8", pants: "#2a3a5a", shoes: "#f4f4f4", ...look };
    this.L = L; this.root = grp(parent); this.root.visible = false; ALL.push(this);
    const skin = toon(L.skin), top = toon(L.topCol), pants = toon(L.pants), shoes = toon(L.shoes);
    const sleeve = L.short ? skin : top, leg = L.shorts ? skin : pants;
    this.hips = grp(this.root, 0, 0.72, 0);
    mesh(this.hips, rbox(0.36, 0.16, 0.22, 0.05), pants, 0, -0.02, 0);
    this.leg = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R", hip = grp(this.hips, s * 0.1, -0.06, 0);
      mesh(hip, rbox(0.15, 0.34, 0.17, 0.05), L.shorts ? pants : leg, 0, -0.15, 0);
      const knee = grp(hip, 0, -0.32, 0);
      mesh(knee, rbox(0.14, 0.3, 0.15, 0.05), leg, 0, -0.14, 0);
      mesh(knee, rbox(0.15, 0.09, 0.24, 0.04), shoes, 0, -0.31, 0.04);
      this.leg[k] = { hip, knee };
    }
    this.torso = grp(this.hips, 0, 0.04, 0);
    mesh(this.torso, rbox(0.42, 0.46, 0.26, 0.09), top, 0, 0.24, 0);
    if (L.top === "hoodie") { mesh(this.torso, rbox(0.3, 0.06, 0.2, 0.03), toon(shade(L.topCol, 0.85)), 0, 0.48, -0.03); mesh(this.torso, new THREE.BoxGeometry(0.2, 0.1, 0.02), toon(shade(L.topCol, 0.82)), 0, 0.12, 0.13); }
    if (L.top === "pyjama") for (const y of [0.1, 0.22, 0.34]) mesh(this.torso, new THREE.SphereGeometry(0.018, 8, 6), toon("#ffffff"), 0, y, 0.135);
    if (L.belly) mesh(this.torso, new THREE.SphereGeometry(0.2, 16, 12), top, 0, 0.18, 0.06).scale.set(1, 0.9, 0.7);
    this.neck = grp(this.torso, 0, 0.5, 0);
    mesh(this.neck, new THREE.CylinderGeometry(0.06, 0.07, 0.08, 10), skin, 0, 0.03, 0);
    this.head = grp(this.neck, 0, 0.2, 0);
    const HR = 0.21;
    mesh(this.head, new THREE.SphereGeometry(HR, 28, 20), L.mask ? toon(L.mask) : skin, 0, 0, 0).scale.set(1.0, 0.98, 0.95);
    for (const s of [-1, 1]) mesh(this.head, new THREE.SphereGeometry(0.045, 10, 8), L.mask ? toon(L.mask) : skin, s * 0.195, -0.01, 0).scale.set(0.6, 1, 0.9);
    mesh(this.head, new THREE.SphereGeometry(0.026, 10, 8), L.mask ? toon(L.mask) : toon(shade(L.skin, 0.93)), 0, -0.018, 0.2);
    this.faceMat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, alphaTest: 0.02 });
    const fg = new THREE.SphereGeometry(HR * 1.012, 32, 16, Math.PI * 0.5 - 0.72, 1.44, Math.PI * 0.5 - 0.5, 1.05);
    this.face = new THREE.Mesh(fg, this.faceMat); this.face.scale.set(1.0, 0.98, 0.95); this.face.userData.kind = "noink"; this.face.renderOrder = 2; this.head.add(this.face);
    const hcol = toon(L.hair?.col || "#3a2418");
    const st = L.hair?.style || "short";
    if (st !== "none" && st !== "bald" && !L.mask) {
      const cap = mesh(this.head, new THREE.SphereGeometry(HR * 1.06, 24, 14, 0, Math.PI * 2, 0, Math.PI * 0.5), hcol, 0, 0.0, -0.025);
      cap.rotation.x = -0.62;
      if (st === "short" || st === "spiky") { const fr = mesh(this.head, rbox(0.3, 0.06, 0.07, 0.03), hcol, 0, 0.165, 0.11); fr.rotation.x = -0.7; }
      if (st === "spiky") for (let i = 0; i < 6; i++) mesh(this.head, new THREE.ConeGeometry(0.05, 0.12, 6), hcol, -0.12 + i * 0.05, 0.19, -0.02 + (i % 2) * 0.05);
      if (st === "bob" || st === "long") { mesh(this.head, rbox(0.44, st === "long" ? 0.42 : 0.26, 0.3, 0.1), hcol, 0, st === "long" ? -0.08 : 0.0, -0.08); }
      if (st === "ponytail") mesh(this.head, new THREE.SphereGeometry(0.08, 10, 8), hcol, 0, 0.05, -0.22).scale.set(1, 1.4, 1);
    }
    if (L.hat === "helmet") { mesh(this.head, new THREE.SphereGeometry(HR * 1.1, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#f2c13a"), 0, 0.09, -0.01); mesh(this.head, new THREE.CylinderGeometry(HR * 1.22, HR * 1.22, 0.025, 24), toon(L.hatCol || "#f2c13a"), 0, 0.1, 0.02); }
    if (L.hat === "cap") { mesh(this.head, new THREE.SphereGeometry(HR * 1.08, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#c0302a"), 0, 0.08, 0); mesh(this.head, rbox(0.26, 0.03, 0.16, 0.01), toon(L.hatCol || "#c0302a"), 0, 0.05, 0.24); }
    if (L.hat === "beanie") mesh(this.head, new THREE.SphereGeometry(HR * 1.09, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#3a4048"), 0, 0.07, 0);
    if (L.glasses) for (const s of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.012, 6, 16), toon("#1d1420")); r.position.set(s * 0.075, 0.035, 0.19); this.head.add(r); }
    this.arm = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R", sh = grp(this.torso, s * 0.27, 0.42, 0);
      mesh(sh, new THREE.SphereGeometry(0.075, 12, 10), sleeve === skin ? top : sleeve, 0, 0, 0);
      mesh(sh, rbox(0.12, 0.28, 0.13, 0.05), sleeve, 0, -0.13, 0);
      const el = grp(sh, 0, -0.27, 0);
      mesh(el, rbox(0.11, 0.24, 0.12, 0.05), L.short ? skin : sleeve, 0, -0.11, 0);
      const hand = grp(el, 0, -0.27, 0);
      mesh(hand, new THREE.SphereGeometry(0.07, 14, 10), skin, 0, 0, 0).scale.set(0.95, 1.05, 0.9);
      mesh(hand, new THREE.SphereGeometry(0.03, 8, 6), skin, s * -0.05, 0.02, 0.03);
      const grip = grp(hand, 0, -0.03, 0.04);
      this.arm[k] = { sh, el, hand, grip };
    }
  }
  static hideAll() { for (const c of ALL) c.root.visible = false; }
  set(f, o = {}) {
    const r = this.root; r.visible = true;
    r.position.set(...(o.pos || [0, 0, 0])); r.rotation.set(0, o.rot || 0, 0); r.scale.setScalar(o.scale || 1);
    const p = { ...base(), ...(o.pose || P.idle(f)) };
    r.rotation.x = p.root[0] * D2R; r.rotation.z = p.root[1] * D2R;
    this.hips.position.y = 0.72 + p.hipY;
    this.torso.rotation.set(p.torso[0] * D2R, p.torso[1] * D2R, p.torso[2] * D2R);
    const lk = o.look || [0, 0];
    this.head.rotation.set((p.head[1] + lk[1]) * D2R, (p.head[0] + lk[0]) * D2R, p.head[2] * D2R, "YXZ");
    for (const k of ["L", "R"]) {
      const a = p["arm" + k], s = k === "L" ? -1 : 1, A = this.arm[k];
      A.sh.rotation.set(-a[0] * D2R, a[2] * D2R * s, a[1] * D2R * s, "XZY");
      A.el.rotation.set(-a[3] * D2R, 0, 0);
      const l = p["leg" + k], G = this.leg[k];
      G.hip.rotation.set(-l[0] * D2R, 0, l[1] * D2R * s); G.knee.rotation.set(l[2] * D2R, 0, 0);
    }
    const e = typeof o.expr === "object" ? o.expr : EXPR[o.expr || "neutral"] || EXPR.neutral;
    const blink = o.blink ?? ((f % 97) < 3);
    const talk = o.talk || 0;
    const key = [e.eyes, e.brows, e.mouth, blink ? 1 : 0, Math.round(talk), o.blush ? 1 : 0, this.L.skin].join("|");
    this.faceMat.map = faceTex(key, (g) => drawFace(g, e, blink, talk, this.L.skin, o.blush)); this.faceMat.needsUpdate = true;
    r.updateMatrixWorld(true);
    return this;
  }
  hand(k = "R") { return this.arm[k].grip.getWorldPosition(new THREE.Vector3()); }
  hold(k, obj, off = [0, 0, 0], rot = [0, 0, 0]) { if (obj.parent !== this.arm[k].grip) this.arm[k].grip.add(obj); obj.position.set(...off); obj.rotation.set(...rot); obj.visible = true; return obj; }
  headPos() { return this.head.getWorldPosition(new THREE.Vector3()); }
}
```