# Framing rules for vertical 9:16 (learned the hard way)

The vertical frame is NARROW. At fov 36 and 3 m from the subject, the visible width is only about 1.1 m. Most "empty shot" bugs come from this.

## Distances and heights

- **Close-up (face):** camera at y ≈ 1.5, 1.3–1.6 m in front of the character, look at y ≈ 1.40–1.45, fov 28–32. Do not put the camera at 1.65+ or closer than about 1.2 m: it cuts the forehead and the eyes fill the frame.
- **Medium shot:** 2.2–3 m away, look at y ≈ 1.2–1.35, fov 36–42.
- **Wide or establishing shot:** 3–5 m away, fov 44–50; a low camera (y 1.0) looking up makes landmarks heroic.

## Two characters in one shot

- Keep them ≤ 0.6 m apart on x, put the camera midway between them, and keep it ≥ 2.8 m away (fov 36–38).
- Five or more characters (a crowd, people around a table) don't fit at once: use a camera PAN across them (keys move along x).

## Moving characters (walk or run)

- Make the camera keys follow the same path with `ease: "lin"` and the same start and end frames. Otherwise the character leaves the frame.

## Text cards (`hud`)

- Top at dy 0.38–0.42, bottom at −0.34 to −0.38. Never place two cards at the same dy at the same time.
- About 26 characters max at widthFrac 0.9. Shorten the text rather than shrinking it.
- Cards are camera-facing and placed 1.2 m in front of the lens, so they work at any camera pitch.

## Text painted in the world (signs, contracts, banners)

- Center it (`textAlign = "center"`). Big fonts (60–80 px on a 1200 px canvas).
- Keep the whole line within the frame width at that distance. Otherwise also show the key words as a `hud` card.

## Other gotchas

- **Speech bubbles:** place them between the two speakers and below the top cards. Keep them small (0.4) and show them only while that line is spoken.
- **Foreground objects:** don't put pillars or lamps between the camera path and the characters.
- **Hiding props:** objects you hide or show (`world(f, W)`) must be reset in `worldAt` before each shot's world().
- **Missing anchors:** if a `wf()` word is not found, it falls back to the `after` time. Check the printed word list for Vosk's spelling ("guiness", "recorte", "watson").
