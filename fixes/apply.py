#!/usr/bin/env python3
"""
fixes/apply.py — re-apply every code fix from AUDIT_REPORT.md to src/film/film.tsx.

    python3 fixes/apply.py            # apply (idempotent)
    python3 fixes/apply.py --check    # verify every patch is present, change nothing

Why this exists: the fixes were first made by hand against a minified bundle, which
means they were unreviewable and unreproducible. Each edit below is an explicit
anchor -> replacement, so you can read exactly what changed and re-run it after a
rebase. It is idempotent: applying twice is a no-op.

Order matters — later patches reference helpers introduced by earlier ones.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILM = ROOT / "src" / "film" / "film.tsx"

BUBBLE = (Path(__file__).parent / "_bubble_block.txt").read_text(encoding="utf-8")
SUBBEAT = (Path(__file__).parent / "_subbeat_block.txt").read_text(encoding="utf-8")

# ─────────────────────────────────────────────────────────────────────────────
#  each entry: (id, title, [(anchor, replacement), ...])
# ─────────────────────────────────────────────────────────────────────────────
PATCHES = []

# ── S3/V5: name plates keyed to the real speakers ────────────────────────────
PATCHES.append(("S3/V5", "complete the speaker table + speakerOf() bridge", [(
    '''  cR = {
    shiuli: { n: "শিউলি", c: "#4d7aa6" },
    mitu: { n: "মিতু", c: "#3f8f73" },
    rafiq: { n: "রফিক", c: "#3f6d4e" },
    ma: { n: "মা", c: "#8d7a9a" },
    phupu: { n: "ফুফু", c: "#c99a3a" },
    neighbor: { n: "প্রতিবেশী", c: "#8b69b0" },
    chhoto: { n: "আমি", c: "#d9653f" },
    baba: { n: "মিতুর বাবা", c: "#8f6a46" },
  },
''',
    '''  // AUDIT FIX V5: the old table was missing the doctor and every villager
  // variant, so those lines got no pill at all; and it mapped chhoto -> "আমি" /
  // phupu -> "ফুফু" even when a different character was on screen. Keyed to the
  // real `w:` ids in CAPTIONS now.
  cR = {
    shiuli: { n: "শিউলি", c: "#4d7aa6" },
    mitu: { n: "মিতু", c: "#3f8f73" },
    mituBride: { n: "মিতু", c: "#c7313f" },
    rafiq: { n: "রফিক", c: "#3f6d4e" },
    rafiqGroom: { n: "রফিক", c: "#3f6d4e" },
    ma: { n: "মা", c: "#8d7a9a" },
    phupu: { n: "ফুফু", c: "#c99a3a" },
    neighbor: { n: "প্রতিবেশী", c: "#8b69b0" },
    neighbor2: { n: "প্রতিবেশী", c: "#8b69b0" },
    vill1: { n: "পাড়ার মেয়ে", c: "#8b69b0" },
    vill2: { n: "পাড়ার বউ", c: "#9a7bb8" },
    vill3: { n: "পাড়ার বউ", c: "#9a7bb8" },
    chhoto: { n: "আমি", c: "#d9653f" },
    baba: { n: "মিতুর বাবা", c: "#8f6a46" },
    doc: { n: "ডাক্তার", c: "#3f7f9a" },
  },
  // AUDIT FIX V3/V4: CAPTIONS uses generic speaker ids ("neighbor") while the
  // puppets carry specific look ids ("vill3") — this is the missing bridge.
  SPEAKER_ALIAS = {
    neighbor: ["vill1", "vill2", "vill3", "neighbor", "neighbor2"],
    vill1: ["vill1"], vill2: ["vill2"], vill3: ["vill3"],
    neighbor2: ["neighbor2"],
    doc: ["doc"], baba: ["baba"], phupu: ["phupu"],
  },
  // which puppet in this shot is actually delivering line `c`?
  speakerOf = (shot, c) => {
    if (!c || !c.w) return null;
    const keys = Object.keys(shot.cast || {});
    const alias = SPEAKER_ALIAS[c.w] || [c.w];
    for (const a of alias) {
      const hit = keys.find((k) => shot.cast[k].look === a);
      if (hit) return hit;
    }
    return keys.find((k) => shot.cast[k].look === c.w) || null;
  },
''')]))

# ── V3/V4: lip-sync resolves one speaker ─────────────────────────────────────
PATCHES.append(("V3/V4", "lip-sync fires for exactly one puppet", [(
    '''    C = !!E && E.w === um(l.look),''',
    '''    // AUDIT FIX V3/V4: the old test compared a generic caption speaker id
    // ("neighbor") to a puppet's look id ("vill3"), so villagers NEVER lip-synced;
    // and any two puppets sharing a look id flapped together.
    C = !!E && speakerOf(t, E) === r,''')]))

# ── S7: seat timing fields on cs() ───────────────────────────────────────────
PATCHES.append(("S7a", "cs(): expose a stand-up ramp", [(
    '''function cs(t, r, a) {
  const i = t.cast[r],
    l = RM(i, a),
    d = !!To(i.keys, "seat", a)?.key.seat,
    h = p6[i.look],
    p = (i.scale ?? 1) * (0.9 + (l.y - 915) * 0.0016),
    y = l.y - (405 - (d ? AM : 0)) * p * (h.size ?? 1);
  return { spec: i, p: l, seated: d, scale: p, head: { x: l.x, y } };
}''',
    '''function cs(t, r, a) {
  const i = t.cast[r],
    l = RM(i, a),
    // AUDIT FIX S7: a puppet can declare WHEN it sits / stands.
    //   { seat: true,  seatOn:  12.5 }  -> standing at 12.5s, seated 0.55s later
    //   { seat: false, seatOff: 140.0 } -> starts standing up at 140s
    _seatOn = i.keys.filter((k) => k.seatOn !== void 0).map((k) => k.seatOn).filter((v) => v <= a).pop(),
    _seatOff = i.keys.filter((k) => k.seatOff !== void 0).map((k) => k.seatOff).filter((v) => v <= a).pop(),
    _sitProg = _seatOn === void 0 ? 1 : Math.max(0, Math.min(1, (a - _seatOn) / 0.55)),
    _standProg = _seatOff === void 0 ? 0 : Math.max(0, Math.min(1, (a - _seatOff) / 0.55)),
    d = !!To(i.keys, "seat", a)?.key.seat,
    h = p6[i.look],
    p = (i.scale ?? 1) * (0.9 + (l.y - 915) * 0.0016),
    y = l.y - (405 - (d ? AM : 0)) * p * (h.size ?? 1);
  const standU = d ? Math.max(0, Math.min(1, 1 - _sitProg + _standProg)) : 1;
  return { spec: i, p: l, seated: d, standU, scale: p, head: { x: l.x, y } };
}''')]))

# ── S7: thread standU through _M ─────────────────────────────────────────────
PATCHES.append(("S7b", "_M(): thread standU to the puppet", [(
    '''  const i = a / FPS - LEAD_IN,
    { spec: l, p: u, seated: d, scale: h, head: p } = cs(t, r, i),''',
    '''  const i = a / FPS - LEAD_IN,
    { spec: l, p: u, seated: d, standU: su, scale: h, head: p } = cs(t, r, i),'''),
(
    '''    walk: u.moving ? (i - u.moving.t0) * FPS + u.moving.id * 91 : 0,
    seated: d,''',
    '''    walk: u.moving ? (i - u.moving.t0) * FPS + u.moving.id * 91 : 0,
    seated: d,
    standU: su,''')]))

# ── S7: puppet body follows standU ───────────────────────────────────────────
PATCHES.append(("S7c", "puppet: legs, skirt and hems follow the stand-up ramp", [(
    '''      v = t.seated ? vM : 0,''',
    '''      // AUDIT FIX S7: 1 = standing, 0 = fully seated. Seat height and the body
      // path both interpolate on it, so sitting down / standing up becomes a
      // move instead of a cut.
      v = vM * (1 - (t.standU ?? (t.seated ? 0 : 1))),'''),
(
    '''            !t.seated &&
              [-1, 1].map((O) => {
                const _ = h * 18 * O,
                  D = t.walk ? Math.max(0, h * O) * 12 : 0;''',
    '''            // AUDIT FIX S7: legs stay drawn through the stand-up transition
            t.standU > 0.001 &&
              [-1, 1].map((O) => {
                const _ = (h * 18 + (t.standU < 1 ? t.standU * 3 : 0)) * O,
                  D = t.walk ? Math.max(0, h * O) * 12 : 0;'''),
(
    '''                    transform: `translate(${O * 24 + _},${-D})`,
                    children: [''',
    '''                    transform: `translate(${O * 24 + _},${-D})`,
                    opacity: Math.min(1, t.standU * 1.4),
                    children: ['''),
(
    '''    const A = a.bottom === "lungi",
      R = A ? `url(#chk-${a.bottomColor.slice(1)}-${i})` : a.bottomColor,
      k = t.seated
        ? "M -50,-162 Q -118,-150 -128,-96 Q -70,-86 0,-86 Q 70,-86 128,-96 Q 118,-150 50,-162 Z"
        : a.bottom === "pants"
          ? ""
          : A
            ? "M -50,-158 L 50,-158 L 62,-48 L -62,-48 Z"
            : `M -50,-162 Q -76,-100 -84,${b} L 84,${b} Q 76,-100 50,-162 Z`;''',
    '''    const A = a.bottom === "lungi",
      R = A ? `url(#chk-${a.bottomColor.slice(1)}-${i})` : a.bottomColor,
      su = t.standU ?? (t.seated ? 0 : 1),
      // the seated dome and the standing skirt share the same top edge, so
      // blending them is a lower-edge morph — no cross-fade needed
      skirtSeated =
        "M -50,-162 Q -118,-150 -128,-96 Q -70,-86 0,-86 Q 70,-86 128,-96 Q 118,-150 50,-162 Z",
      skirtStanding =
        a.bottom === "pants"
          ? ""
          : A
            ? "M -50,-158 L 50,-158 L 62,-48 L -62,-48 Z"
            : `M -50,-162 Q -76,-100 -84,${b} L 84,${b} Q 76,-100 50,-162 Z`,
      k = su >= 0.85 ? skirtStanding : skirtSeated;'''),
(
    '''                      !t.seated &&
                        A &&
                        c.jsx("path", {
                          d: "M -61,-58 L 61,-58 L 62,-48 L -62,-48 Z",
                          fill: a.hem,
                          stroke: Le,
                          strokeWidth: 3,
                        }),
                      !t.seated &&
                        !A &&
                        c.jsx("path", {
                          d: `M -83,${b - 10} L 83,${b - 10} L 84,${b} L -84,${b} Z`,
                          fill: a.hem,
                          stroke: Le,
                          strokeWidth: 3,
                        }),''',
    '''                      // AUDIT FIX S7: hems follow the same stand-up ramp
                      su > 0.5 &&
                        A &&
                        c.jsx("path", {
                          d: "M -61,-58 L 61,-58 L 62,-48 L -62,-48 Z",
                          fill: a.hem,
                          stroke: Le,
                          strokeWidth: 3,
                          opacity: Math.min(1, (su - 0.5) * 2),
                        }),
                      su > 0.5 &&
                        !A &&
                        c.jsx("path", {
                          d: `M -83,${b - 10} L 83,${b - 10} L 84,${b} L -84,${b} Z`,
                          fill: a.hem,
                          stroke: Le,
                          strokeWidth: 3,
                          opacity: Math.min(1, (su - 0.5) * 2),
                        }),''')]))

# ── V9: a contact shadow so puppets stop reading as stickers ─────────────────
PATCHES.append(("V9", "ground shadow: contact + cast crescent", [(
    '''        c.jsx("ellipse", {
          cx: 0,
          cy: 6,
          rx: t.seated ? 120 : 92,
          ry: 15,
          fill: Oe.shadow,
        }),''',
    '''        // AUDIT FIX V9: a single 16%-alpha plum ellipse vanished on the warm
        // wood floor, so every character looked pasted on. Two shapes now:
        // a tight contact shadow under the feet plus a wider cast shadow pushed
        // to the LEFT (key light is from the right, per the style kit) — the
        // overlap reads as the spec's toon crescent. Still only 2 ellipses.
        c.jsx("ellipse", {
          cx: 0,
          cy: 7,
          rx: t.seated ? 96 : 74,
          ry: 12,
          fill: "rgba(58,26,40,0.30)",
        }),
        c.jsx("ellipse", {
          cx: -34,
          cy: 4,
          rx: t.seated ? 132 : 104,
          ry: 15,
          fill: "rgba(110,52,72,0.17)",
        }),''')]))

# ── S1/S2/S3/V1/C3/V11: the bubble itself ───────────────────────────────────
def replace_fr(src):
    a = src.index("  fR = ({ tn: t }) => {")
    b = src.index("  dR = ({ f: t }) => {")
    return src[:a] + BUBBLE.lstrip("\n") + src[b:]

PATCHES.append(("S1/S2/V1/V11", "subtitle plate -> spec'd speech bubbles", [
    ("__FUNCTION_REPLACE__", "fR"),
]))
PATCHES.append(("S1call", "pass the frame to fR", [(
    '''r && i > -0.2 && i < NARRATION_SECONDS + 0.5 && c.jsx(fR, { tn: i }),''',
    '''r && i > -0.2 && i < NARRATION_SECONDS + 0.5 && c.jsx(fR, { tn: i, f: a }),''')]))

# ── V7: lamp glow behind the cast ────────────────────────────────────────────
PATCHES.append(("V7", "the practical lamp lights the wall, not the faces", [(
    '''            S.filter((F) => F.z === "front").map((F, V) =>
              c.jsx(W5, { it: F, f: t, t: l }, V),
            ),
            c.jsx("rect", {
              x: -1200,
              y: -900,
              width: 4800,
              height: 3200,
              fill: `rgba(${E.color},${E.a})`,
            }),
            A &&
              M &&
              c.jsx("circle", {
                cx: M[0],
                cy: M[1],
                r: d.tone === "night" ? 560 : 420,
                fill: "url(#lampg)",
                opacity: d.tone === "night" ? 0.6 : 0.85,
              }),
          ],
        }),''',
    '''            c.jsx("rect", {
              x: -1200,
              y: -900,
              width: 4800,
              height: 3200,
              fill: `rgba(${E.color},${E.a})`,
            }),
            // AUDIT FIX V7: the lamp used to be the LAST child, i.e. a 560px
            // #FFC97A disc painted over faces — which is why night scenes read
            // "muddy/hot" even after the tint was dropped to 34%. It is now
            // BEHIND everyone, so it lights the wall and not the skin.
            A &&
              M &&
              c.jsx("circle", {
                cx: M[0],
                cy: M[1],
                r: d.tone === "night" ? 560 : 420,
                fill: "url(#lampg)",
                opacity: d.tone === "night" ? 0.34 : 0.5,
                style: { mixBlendMode: "screen" },
              }),
            S.filter((F) => F.z === "front").map((F, V) =>
              c.jsx(W5, { it: F, f: t, t: l }, V),
            ),
          ],
        }),''')]))

# ── V6: grade cross-fades across a cut ──────────────────────────────────────
PATCHES.append(("V6", "colour grade eases instead of snapping", [(
    '''    const S = d.items ?? [],
      E = lR[d.tone],''',
    '''    const S = d.items ?? [],
      // AUDIT FIX V6: `lR[d.tone]` used to snap, so a noon -> night cut stamped a
      // 34% blue wash on ONE frame. Now it cross-fades over 0.55s either side.
      _prevShot = SHOTS[u - 1],
      _prevTone = _prevShot && _prevShot.tone !== d.tone ? lR[_prevShot.tone] : null,
      _nextShot = SHOTS[u + 1],
      _nextTone = _nextShot && _nextShot.tone !== d.tone ? lR[_nextShot.tone] : null,
      _inRamp = _prevTone ? Math.max(0, Math.min(1, (l - d.at) / 0.55)) : 1,
      _outRamp = _nextTone ? Math.max(0, Math.min(1, (Ro(u) - l) / 0.55)) : 1,
      _cur = lR[d.tone],
      _mixTo = (other, w) => ({ color: _cur.color, a: _cur.a + (other.a - _cur.a) * w }),
      _grade = _prevTone && _inRamp < 1
        ? _mixTo(_prevTone, 1 - _inRamp)
        : _nextTone && _outRamp < 1
          ? _mixTo(_nextTone, 1 - _outRamp)
          : _cur,
      E = _grade,''')]))

# ── A1/A2: sub-beat camera ──────────────────────────────────────────────────
PATCHES.append(("A1/A2", "derive camera sub-beats from the caption beats", [(
    "function DM(t, r, a) {",
    SUBBEAT.lstrip("\n") + "function DM(t, r, a) {",
), (
    '''  let u;
  t.camAbs
    ? (u = t.camAbs)
    : (u = (''',
    '''  let u;
  const derived = subBeats(t, r);
  derived
    ? (u = derived)
    : (u = (''')]))


def main():
    check = "--check" in sys.argv
    src = FILM.read_text(encoding="utf-8")
    applied, present, missing = 0, 0, []

    for pid, title, edits in PATCHES:
        for anchor, repl in edits:
            if anchor == "__FUNCTION_REPLACE__":
                marker = "bubbleWords = (txt)"
                if marker in src:
                    present += 1
                elif check:
                    missing.append(f"{pid} {title}")
                else:
                    src = replace_fr(src)
                    applied += 1
                continue
            if repl in src:           # already applied
                present += 1
                continue
            if check:
                missing.append(f"{pid} {title}")
                continue
            if anchor not in src:
                print(f"  !! {pid}: anchor not found — {title}")
                missing.append(f"{pid} {title}")
                continue
            src = src.replace(anchor, repl, 1)
            applied += 1

    if check:
        print(f"{present}/{sum(len(e) for _, _, e in PATCHES)} patches present")
        for m in missing:
            print(f"  MISSING: {m}")
        return 0 if not missing else 1

    FILM.write_text(src, encoding="utf-8")
    print(f"applied {applied} edit(s), {present} already present -> {FILM.relative_to(ROOT)}")
    if missing:
        print("NOT APPLIED (anchor drifted — check manually):")
        for m in missing:
            print(f"  {m}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
