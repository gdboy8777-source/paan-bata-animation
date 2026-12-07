# Animator's audit — পানের বাটা

Nineteen-minute hand-coded 2D film. This is the animator's pass over it: every fault I could find,
the cause in the code (not just the symptom), and the fix. Two rounds are recorded — the first over
the delivered build, the second over the first round's own output, because several of round 1's
"fixes" were cosmetic and one of them (progressive text) introduced a visible regression.

Everything in the *Fixed* tables is in the repo and re-appliable with one command:

```bash
python3 fixes/apply.py --check        # verify all 17 patches are present
python3 fixes/apply.py                # re-apply to a clean src/film/film.tsx (idempotent)
./node_modules/.bin/tsc --noEmit && npm run build
node tools/audit-timeline.mjs         # caption-track audit, no render needed
node tools/render-stills.mjs "[1500,3000,4240]" audit/after
GH_TOKEN=... bash tools/ship.sh       # push, watch the render, verify the release
```

The patches used to exist only as hand-edits inside an 8 600-line minified source. That is why they
are now a script with named anchors: the work is reviewable, rebasable, and cannot silently vanish —
which is exactly what happened to it twice while this audit was being written.

---

## 1. The delivered build, measured

I measured the published render instead of trusting the workflow log.

| | measured | target | verdict |
|---|---|---|---|
| Render wall-clock | 26.1 min, 13/13 chunks, merge 1.0 min | — | pass |
| Slowest chunk | 24.9 min vs a 300 min timeout | < 80 % of timeout | pass (12× margin) |
| Output | 1920×1080, 34 835 frames, 1161.37 s, h264 + aac | 30 fps, 1080p | pass |
| A/V sync | −3.04 s → −3.18 s lead (the 3 s `LEAD_IN`), **0.144 s drift over 19 min** | < 0.25 s | pass |
| Loudness | **−21.34 LUFS**, −3.09 dBTP, LRA 6.7 | −14 LUFS, −1.5 dBTP | **fail** |

Two of these were reported wrongly in an earlier draft of this document:

**The render pipeline is not broken.** The draft claimed the Actions render never completed. It did:
run `47696279244`, green, 26 minutes, 13 parallel chunks, release `render-1` with a 442.3 MB master.
The earlier check only looked at the *authenticated* API with an expired token, so an empty list was
read as "never ran". Unauthenticated it is plainly there.

**Sync is not broken either.** The old `tools/check-sync.mjs` printed `-9223958s`, a byte-vs-frame
units bug, not a finding. Rewritten to cross-correlate the muxed AAC against
`source-assets/narration.wav` coarse-to-fine (64 s windows, correlation floor 0.50, drift measured
*relative* to the first reliable window so the intentional lead-in is not counted as error):

```
PASS: audio in sync (drift 0.144s across the film)
```

The tool is also tested against a deliberately time-stretched file, where it correctly fails at
0.710 s. What *is* a real defect is the loudness: −21.3 LUFS is ~7 dB quiet for YouTube, the platform
will not lift it, and the peak sat at −3.1 dBTP with no true-peak management.

---

## 1b. Render #2 — pushed, and what it proved

Pushed to `main` (`f951d19`+), run `47823768853`, 2026-12-07. 13/13 chunks green, longest chunk
14 min 2 s, merge 1 min 31 s, **23 min 31 s wall clock**. Artifact verified by download, not the log:

| | render #1 | render #2 | expected |
|---|---|---|---|
| duration / frames | 1161.37 s / 34 835 | 1161.37 s / 34 835 | unchanged |
| resolution / fps | 1920×1080 / 30 | 1920×1080 / 30 | unchanged |
| audio | aac 48 kHz stereo | aac 48 kHz stereo | unchanged |
| **loudness** | −21.34 LUFS / −3.09 dBTP | **−21.34 LUFS / −3.09 dBTP** | −14.3 / −1.7 |
| file size | 442.3 MB | 502.2 MB | — |

**The loudness pass did not run, and every job was still green.** A step that is not in the workflow
cannot fail. Mechanism: the merge job's steps were edited while a `git stash` was open, the stash was
later dropped to unblock replaying the patches, and the committed `render.yml` was the pre-edit
version. Nothing in CI checked that the step existed, and the publish step ended in `|| true`, so a
quiet master went straight to a release.

Fixed in this commit, and the fix is itself verified rather than asserted:

- merge-job steps restored (`Loudness-normalise`, `Verify`);
- **the merge job now checks the repo out** — it previously ran with no checkout at all, so it could
  not have called `tools/*.py` even if the step had been present;
- the loudness step fails on an empty limiter output (`[ -s stage3.mp4 ]`);
- the measured gate (−15…−13 LUFS, TP ≤ −1 dBTP) is what decides whether a release exists;
- `.github/workflows/ci.yml` now runs `fixes/apply.py --check` on every push, so a lost patch is a
  red build rather than a silent release.

**Not yet re-rendered.** The numbers above describe the artifact that is live now, not a claim about
the next run.

---

## 2. Round 1 — the delivered build

| # | Fault (what you see) | Cause in code | Fix |
|---|---|---|---|
| 1 | **No audio.** The player was silent. | The film requested `audio/narration.mp3` plus 24 SFX/ambience/music beds that were never shipped. | `narration.wav` → `public/audio/narration.mp3`; 24 beds generated by `tools/make_sfx.py`. |
| 2 | Characters **sliced by the frame edge** in two- and three-shots. | Hand-keyed camera values ignore where the cast stands. | `autoFrame()` safe-framing pass: pans/zooms out until nobody is cut, 46 px margin, weighted so it does not pop. |
| 3 | Captions **lagged the voice** by up to 0.5 s on back-to-back lines. | `zM()` returned the *first* overlapping caption instead of the newest. | Search newest-first. |
| 4 | Seated people **floating above the mat**. | Mat prop at y = 975–990, seat line at y = 915. | Mat at y = 928 (still ~20 px of air left — see §4). |
| 5 | **Night scenes muddy**, faces grey. | 46 % night wash over characters *plus* the lamp glow drawn on top of faces. | Wash to 34 %; lamp behind the cast (superseded by V7 below). |
| 6 | **Chapter cards on top of faces.** | Card anchored at y = 120, which is head height. | Top safe area, smaller type. |
| 7 | Source existed only as a minified bundle. | — | Rebuilt as a real Remotion project with an Actions pipeline. |

Round 1 shipped as `0909477` and produced `render-1`.

---

## 3. Round 2 — auditing the audit

### 3.1 Dialogue presentation

The style kit is explicit: **no subtitles — speech bubbles**, `#FFFAF0`, 5 px ink border, 38 px
radius, hard offset shadow, Hind Siliguri 600/46, a tail pointing at the speaker through the live
camera, a coloured name pill, pop-in spring, ±0.9° noise rotation. The build had a **bottom-centre
subtitle plate** — and in a film named after an object, that plate sat on the paan-bata in every
close-up of it.

| # | Fault | Cause | Fix |
|---|---|---|---|
| S1 | Subtitle plate instead of speech bubbles; covers the hero prop. | `fR` was a single bottom-anchored `<div>`. | `fR` rewritten: measured text, candidate scoring that avoids *every* face, tail projected through the live camera onto the speaker's crown. |
| S2 | Plate placed by a fixed rule, not by who is on screen. | No knowledge of cast positions. | Six candidate anchors scored on self-cover, listener-cover and distance; 36 px safe margin. |
| V3 | **Villagers never lip-synced.** | `E.w === um(l.look)` compared a generic caption id (`"neighbor"`) to a puppet's look id (`"vill3"`). | `SPEAKER_ALIAS` + `speakerOf(shot, cue)` resolves the one puppet actually delivering the line. |
| V4 | Two puppets sharing a look id flapped together. | Same comparison, other direction. | `speakerOf` returns a single cast key; lip-sync is scoped to it. |
| V5 | Doctor and villager lines got **no name pill**; `chhoto` was labelled "আমি" even when someone else spoke. | Speaker table incomplete and mis-keyed. | Table completed for every `w:` id in `CAPTIONS`, incl. `mituBride`, `rafiqGroom`, `vill1-3`, `doc`. |
| V11 | Name pill floated detached from the plate. | Absolutely positioned without a shared frame. | Pill is a child of the plate, offset −26 px, padded to the measured name width. |
| C3 | Long lines **outgrew the frame**; short lines got a plate far wider than the text. | Width estimated from character count. | Canvas-measured text (font-load flush + headless fallback), clamped 380–1000 px, plate anchored by the edge nearest the head. |

### 3.2 Regressions round 1's own fix introduced (caught in round 2)

| # | Fault | Cause | Fix |
|---|---|---|---|
| V11a | At 50 s a **full-size plate held four words**, rest blank. | Words revealed over a flat 78 % of the line — on a 9.9 s narration line that leaves 80 % of the words missing halfway. | Reveal duration capped to a reading pace (~6.5 words/s) with a 0.55 s floor; **narration shows in full immediately** (nobody on screen is speaking it, so a blank plate reads as a render fault), dialogue still reveals word-by-word to track the mouth. |
| V12 | At every chapter change the **card was buried in three lines of dialogue** (frame 3000 was unreadable). | Card and captions are both driven by the shot's `at`. | Bubble yields while a card is on screen (0.15 → 4.1 s into the shot). |
| V11c | A 30-word narration line became a **4-line slab, 1000 px wide, eating everyone's hair**. | One font size for two different jobs. | Narration gets a quieter plate: 38/52 px, max 820 px wide. Dialogue keeps the spec's 46/62 px. |
| V11d | Two one-word interjections (0.4 s and 0.6 s) would **fade out before their only word appeared**. | The 0.55 s reveal floor could exceed the line length. | Reveal clamped to 90 % of the line — checked across all 78 dialogue cues, 0 remaining. |
| V12a | Tail tip printed **into the hair** on "above the head" placements. | 46 px clearance is the tail's base width, not its reach. | Crown clearance 60 px; tail is a flush strip pinned to the plate edge. |

### 3.3 Props

| # | Fault | Cause | Fix |
|---|---|---|---|
| V8 | At 50 s the paan-bata — the object the film is named after — **is not in the shot**. Villagers talk about it; it is nowhere on screen. | Props are authored per shot by hand (`prop: "bata"` on a cast member, or an `items` entry). A shot can forget the object and nothing checks. | **Open.** Needs a continuity pass: a carried prop should be inherited down the shot chain. Not attempted, because it changes blocking in ~10 shots and has to be looked at frame by frame. |

### 3.4 Performance and continuity

| # | Fault | Cause | Fix |
|---|---|---|---|
| S7 | **Sitting down and standing up were hard cuts** — a standing figure teleports to a cushion-dome. | Seated was a boolean *pose*; legs, hems and skirt were drawn conditionally on it. | `cs()` exposes a `standU` ramp from per-key `seatOn`/`seatOff` (0.55 s), threaded through `_M` to the puppet. Seat height `vM * (1 - standU)`, legs fade in, skirt and hems morph between the seated dome and the standing skirt on the same top edge. |
| V6 | **Grade snapped on every cut** — a noon → night cut stamped a 34 % blue wash on one frame. | `lR[shot.tone]` read directly in the render. | Grade cross-fades over 0.55 s either side of the cut. |
| V7 | Night scenes read **hot and muddy**: the lamp's 560 px `#FFC97A` disc was painted *over* the faces. | The lamp glow was the last child of the scene group. | Lamp moved behind the cast, `screen` blend, 0.34 (night) / 0.5 (day). It lights the wall, not the skin. |
| V9 | Characters **read as stickers** — no visible ground contact. | One ellipse at 16 % alpha on warm wood: effectively invisible. | Two shapes: 30 % contact shadow under the feet plus a wider 17 % cast shadow pushed left (key light from the right, per the kit). The overlap gives the spec's toon crescent with no gradient. |
| A1/A2 | Camera sat still through **99 s shots**; a one-line exchange had no move at all. | Camera keys were hand-authored per shot and long shots simply had none. | `subBeats()` derives up to 6 camera keys from the caption beats (12 s minimum, WeakMap-cached), used only where a shot declares no `camAbs`. |

### 3.5 Delivery

| # | Fault | Cause | Fix |
|---|---|---|---|
| AU7 | **−21.3 LUFS / −3.1 dBTP**, no true-peak management. | Levels set once by ear; nothing measured the master. | Merge job normalises: three measure → gain → over-sampled (192 kHz) look-ahead limiter passes, video stream-copied. Measured on the real narration: **−14.31 LUFS / −1.66 dBTP / LRA 4.5**. `loudnorm` alone was tested and rejected (single-pass → −0.39 dBTP, two-pass → −15.4 LUFS). |
| AU8 | The release was published **without verifying the file**. | No probe step, and `gh release create … \|\| true`. | `Verify` step: frames, resolution, fps, audio stream, loudness, duration floor — the job fails instead of publishing a bad master. |
| R3/R4 | See §1b: the step existed in the working tree but not in the commit, and the merge job had no checkout. | Workflow edited behind a stash that was dropped. | Steps restored, checkout added, CI gate on `fixes/apply.py --check`. |

---

## 4. Still open — needs art authoring or a blocking pass, not a patch

- **V8, the bata missing from the 50 s shot** (§3.3). Continuity pass over the shot list.
- **Seated characters hover ~20 px above the mat.** The seated pose ends at y = −34; the mat's face
  plane sits at −24…+32 × item scale. The dome overlaps the cushion edge but never compresses into
  it. Fix is a squash-and-contact keyed to `standU`.
- **Seated pose is a cushion dome with no legs.** `standU` now animates into and out of it, but the
  dome itself is unchanged. Proper seated legs is a drawing job.
- **One face template for everyone.** Only brows, lids and mouth vary by emotion — hence the "same
  doll in different colours" read.
- **Hair is a coloured hood.** No hairline, ears or nape, so a hijab, a sari pallu and a bob share
  one silhouette.
- **Hands are mitten discs.** No fingers; props are gripped by overlap, not contact.
- **Backgrounds are three flat planes** with no atmospheric separation at 1.45 parallax.
- **Chapters use hard dips** where the kit implies motivated transitions.
- Lip-sync is an open/closed mouth cycle without visemes — fine at 30 fps, cannot carry a close-up.
- 38 caption lines run above 17 chars/s (worst 22.4 at 198.2 s). They are readable but tight; a
  re-time of those lines against the waveform is the next pass.

## 5. Files

```
fixes/apply.py                  17 anchored, idempotent patches (the reviewable source of truth)
fixes/_bubble_block.txt         replacement fR speech-bubble renderer
fixes/_subbeat_block.txt        subBeats() camera derivation
tools/audit-timeline.mjs        caption-track audit: speakers, overlaps, gaps, reading load
tools/check-sync.mjs            coarse-to-fine A/V drift measurement
tools/measure-loudness.py       EBU R128 read-out (workflow + by hand)
tools/loudness-gain.py          target − measured → clamped gain
tools/ship.sh                   validate token → push → watch the run → verify the release
.github/workflows/render.yml    chunks → merge → loudness pass → verify gate → release
.github/workflows/ci.yml        patches + tsc + build + caption audit, ~1 min
audit/after/*.png               evidence stills for each row
```
