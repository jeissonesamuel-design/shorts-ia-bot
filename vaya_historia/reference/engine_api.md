# Engine API cheat sheet (template/web)

The engine renders a three.js scene with toon shading, ink outlines and post effects (flash, DOF, saturation). It runs headless through Playwright: `render.mjs` calls `window.renderFrame(f)` for each frame. `main.js` wires `sets.js` and `story.js` together, so normally you only edit those two files.

## Characters: `person2(c)` in cast5.js (via `pp()` in story.js)

`pp(id, [x, y, z], LOOK, f, opts)` draws a cartoon card about 1.9 m tall. The feet are at `pos`, and the face centre is at about **y = 1.45 m**. Hats add about 0.2–0.4 m.

### LOOK fields (all optional)

| Field | Values |
|---|---|
| `build` | `normal`, `slim`, `big`, `woman` |
| `skin` | hex colour, or `SKINS.light / tan / olive / brown / dark / pale` |
| `jaw` | `normal`, `square`, `long`, `round` |
| `nose` | `normal`, `big`, `hook` |
| `hair` | `{style, col}`; style is one of `short curly slick buzz mohawk long bob ponytail none` |
| `hat` + `hatCol` (+ `hatBand`) | `cap beanie helmet balaclava bowler tophat` |
| `beard` + `beardCol` | `moustache goatee full`; also `stubble: true` |
| `top` + `topCol` (+ `shirtCol`) | `shirt suit tux sweater hoodie leather tank track wind swat cheer blouse` |
| Clothing extras | `tie`, `bowtie` (colours); `pants`, `skirt`, `shoes` |
| Accessories (booleans) | `glasses`, `sunglasses`, `scar`, `earring`, `chain`, `headset`, `lipstick`, `holster` |
| Other extras | `tattoo` (`neck / hand / arms`); `tag` (badge colour) |
| Face extras | `brows: normal / heavy` (+ `browCol`); `eyes: narrow`; `bags: true` (tired eye bags); `blush: true`; `sweat: true` |

### opts

| Option | Meaning |
|---|---|
| `expr` | `neutral smile grin laugh happy angry mean sly shock worried sad wow stern tired smug greedy dizzy` |
| `spk` | Mouth group from data.js. The lips move with the dialogue; the narrator gets no mouth. |
| `armL`, `armR` | `A2.down hip point up wave phone hold present explain shrug fist cross letter stop chin head mic clap cheer carry back pom`, or a custom `[elbowDx, elbowDy, handDx, handDy]` |
| `propL`, `propR` (+ `propArg`) | `letter tickets phone clipboard mic pom briefcase folder cash paper cola coffee cuffs sign` (sign text goes in propArg) |
| `legs` + `phase` | `walk` or `run`; use with `walk()` |
| `facing` | −1..1, turns the body |
| `look` | −1..1, eye direction |
| `tilt` | degrees |
| `blink` | 1 = eyes closed (sleep) |
| `jump` | y offset |
| `opacity` | ghosts and hallucinations |
| `shadow: false` | for characters "in bed" |
| `idle` | amount of idle sway |

**Lying in bed:** put the card at `[bedX, -0.55, pillowZ]`. The mattress and blanket boxes hide the body and the head shows on the pillow. Use `blink: 1` plus a `zzz()` fx.

## FX and text (camera-facing cards)

- `fx(id, pos, kd, size)` takes a 300x300 fx:
  - `burst2(t, col)`, `bang(t)`, `exclam()`, `qmark2()`, `dollar()`, `zzz()`, `heart()`;
  - `clock(h, m)`, `phoneRing(t)`, `cuffsFx()`, `envelope(open)`, `chicken(ph, expr)`.
- `tx(id, pos, speech("Soy corrupto…"), size)` draws a speech bubble in world space.
- `hud(id, f, card, dy, widthFrac, scale, {tilt})` pins a card in front of the camera:
  - dy +0.38 is the top, −0.36 the bottom.
  - widthFrac is the share of frame width (0.5 for one word, 0.9 for a long line).
- `TC(text, bg, col)` makes a standard card. `textCard(text, {size, col, bg})` makes a custom one (160–170 for counters).
- `pop(f, startFrame, dur=9)` gives a springy scale-in, 0→1.

## Camera and timing (motion.js)

- `K(frame, pos, look, fov, {roll, ease:"lin"})` defines a camera key. A shot has 2+ keys, interpolated with glide plus a slight creep.
- `kicks: [{f, a}]` adds a camera punch. Use `wobble: k` for dizziness and `blur: f => coc` (8–10) for blurred vision.
- `walk(f, f0, f1, fromPos, toPos, ease)` returns `{pos, moving, phase}`. Pass `legs: w.moving ? "walk" : undefined`.
- Other helpers: `ramp(f, a, b)` (0..1), `back`, `easeOut`, `noise1(t, seed)`.
- `flashAt(f)` draws white flashes on reveal frames. List 3–4 anchor frames.

## Lights (`LIGHTS` in story.js)

Fields: `{top, hor, sky, ground, hemiI, sunCol, sunI, az, el, fog:[near, far], tint, shadowSize, exposure, sat}`.

Ready-made: `room`, `night`, `fair`, `stadium`, `clinic` (sleep example) and `day`, `salon`, `home`, `station` (Eiffel example). Every shot names one of them.

## Sets (engine.js + paint2.js)

- `tbox(parent, w, h, d, mat, x, yBottom, z, tile)` makes a box; y is the BOTTOM.
- `cyl(parent, r0, r1, h, mat, x, yBottom, z, seg, {rx, rz})` makes a cylinder.
- `add(parent, geometry, mat, x, y, z, {cast, kind: "noink", rx, ry, rz})` adds any mesh. `kind: "noink"` means no outline, for glowing or flat things.
- Materials: `toon(colour, texture)` for shaded surfaces; `basic(colour)` for unlit things (windows, lamps, screens).
- Textures (paint2.js): `T.wallpaper(a, b, key)`, `planks(col)`, `checker(a, b, key, n)`, `plaster(col)`, `tiles(base, seam, key, n)`, `wainscot(col)`, `rug()`, `sign(text, {w, h, bg, fg, font})`, `rooftops(night)`, `calendar(month, year)`.
- `ctex(key, w, h, (ctx, rnd) => {...})` builds any canvas texture: posters, facades, crowds, painted landmarks. Use `transparent: true, alphaTest: 0.3` for cut-outs.
- Use `rep(tex, x, y)` to tile a texture.
