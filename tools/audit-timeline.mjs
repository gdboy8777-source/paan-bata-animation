#!/usr/bin/env node
/**
 * tools/audit-timeline.mjs — static audit of the caption track, no render needed.
 *
 *   node tools/audit-timeline.mjs            # report
 *   node tools/audit-timeline.mjs --strict   # exit 1 on a real defect (used by CI)
 *
 * Reads the CAPTIONS literal straight out of src/film/film.tsx (it is a plain
 * literal, so this needs no bundler and no browser).  Checks, in the order they
 * actually break a film:
 *
 *   · every dialogue cue names a speaker that has a name pill  (silent-bubble bug)
 *   · no two cues overlap                                     (double-stacked plates)
 *   · no gap in the track                                     (dead air on screen)
 *   · no line too long to read before it disappears
 *   · coverage: what fraction of the runtime has a line
 */
import fs from 'node:fs';
import path from 'node:path';

const SRC = path.resolve('src/film/film.tsx');
const strict = process.argv.includes('--strict');

/** pull `NAME = [ ... ]` out of the source by brace matching */
function literal(src, name) {
  const key = new RegExp(`\\b${name}\\s*=\\s*\\[`);
  const m = key.exec(src);
  if (!m) throw new Error(`could not find ${name} = [`);
  let i = m.index + m[0].length - 1;
  let depth = 0;
  for (let k = i; k < src.length; k++) {
    if (src[k] === '[') depth++;
    else if (src[k] === ']' && --depth === 0) return src.slice(i, k + 1);
  }
  throw new Error(`unbalanced literal for ${name}`);
}

/** the literals are JS with unquoted keys — normalise, then JSON.parse */
function parse(js) {
  return JSON.parse(
    js
      .replace(/,(\s*[}\]])/g, '$1')
      .replace(/([{,]\s*)([A-Za-z_$][\w$]*)\s*:/g, '$1"$2":'),
  );
}

const src = fs.readFileSync(SRC, 'utf8');
const cues = parse(literal(src, 'CAPTIONS')).sort((a, b) => a.s - b.s);

// the name-pill table (cR) — keys a dialogue cue is allowed to use
const pillIds = new Set();
{
  const m = /cR\s*=\s*\{([\s\S]*?)\n\s*\},/.exec(src);
  if (m) for (const k of m[1].matchAll(/([A-Za-z_$][\w$]*)\s*:\s*\{/g)) pillIds.add(k[1]);
}
const aliases = new Set();
{
  const m = /SPEAKER_ALIAS\s*=\s*\{([\s\S]*?)\n\s*\},/.exec(src);
  if (m) for (const k of m[1].matchAll(/([A-Za-z_$][\w$]*)\s*:/g)) aliases.add(k[1]);
}

const problems = [];
const warn = [];

// ── 1. speakers with no name pill ───────────────────────────────────────────
const speakers = [...new Set(cues.filter((c) => c.w).map((c) => c.w))];
const noPill = speakers.filter((s) => !pillIds.has(s) && !aliases.has(s));
if (noPill.length) problems.push(`speakers with no name pill: ${noPill.join(', ')}`);

// ── 2. overlaps ─────────────────────────────────────────────────────────────
const overlaps = [];
for (let i = 1; i < cues.length; i++) {
  if (cues[i].s < cues[i - 1].e - 1e-6) {
    overlaps.push(`#${cues[i - 1].i} ${cues[i - 1].s.toFixed(2)}-${cues[i - 1].e.toFixed(2)} vs #${cues[i].i} ${cues[i].s.toFixed(2)}`);
  }
}
if (overlaps.length) problems.push(`overlapping cues (${overlaps.length}): ${overlaps.slice(0, 5).join('; ')}`);

// ── 3. gaps ─────────────────────────────────────────────────────────────────
let biggest = { gap: 0, at: 0 };
for (let i = 1; i < cues.length; i++) {
  const gap = cues[i].s - cues[i - 1].e;
  if (gap > biggest.gap) biggest = { gap, at: cues[i - 1].e };
}
if (biggest.gap > 3) warn.push(`longest silence ${biggest.gap.toFixed(2)}s at ${biggest.at.toFixed(1)}s`);

// ── 4. reading load ─────────────────────────────────────────────────────────
// ~14 characters/second is comfortable for Bengali at 46px in a bubble.
const heavy = cues
  .map((c) => ({...c, cps: c.t.length / Math.max(0.4, c.e - c.s)}))
  .filter((c) => c.cps > 17)
  .sort((a, b) => b.cps - a.cps);
if (heavy.length > 3) warn.push(`${heavy.length} lines above 17 chars/s (worst ${heavy[0].cps.toFixed(1)} at ${heavy[0].s.toFixed(1)}s)`);

// ── 5. coverage ─────────────────────────────────────────────────────────────
const span = cues.at(-1).e - cues[0].s;
const speech = cues.reduce((a, c) => a + (c.e - c.s), 0);
const longest = cues.reduce((a, c) => (c.e - c.s > a.e - a.s ? c : a));

console.log(`cues        : ${cues.length}  (${cues.filter((c) => c.w).length} dialogue, ${cues.filter((c) => !c.w).length} narration)`);
console.log(`speakers    : ${speakers.length}  -> ${speakers.join(', ')}`);
console.log(`runtime     : ${span.toFixed(1)}s`);
console.log(`coverage    : ${((speech / span) * 100).toFixed(1)}% of the runtime has a line`);
console.log(`longest cue : ${(longest.e - longest.s).toFixed(1)}s  #${longest.i}`);
console.log(`longest gap : ${biggest.gap.toFixed(2)}s  at ${biggest.at.toFixed(1)}s`);
console.log(`densest     : ${heavy.length ? `${heavy[0].cps.toFixed(1)} chars/s  #${heavy[0].i}` : 'none above threshold'}`);

for (const w of warn) console.log(`WARN  ${w}`);
for (const p of problems) console.log(`FAIL  ${p}`);

if (!problems.length) console.log('PASS  caption track is consistent');
process.exit(problems.length && strict ? 1 : 0);
