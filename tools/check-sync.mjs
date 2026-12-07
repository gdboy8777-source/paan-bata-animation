#!/usr/bin/env node
/**
 * tools/check-sync.mjs — measure A/V sync on a rendered master.
 *
 *   node tools/check-sync.mjs out/paan-bata.mp4 source-assets/narration.wav
 *
 * Why this tool exists: the previous version reported "-9223958 s" on a perfectly
 * in-sync render. Three separate bugs were responsible:
 *
 *   1. it compared a byte offset to a frame offset (missing a /(2*channels) and a
 *      /sampleRate), so the number had the wrong units entirely;
 *   2. it measured the ABSOLUTE offset from the start of the file, which counts the
 *      intentional 3 s LEAD_IN as error — a correct render can never score well;
 *   3. it brute-forced O(n*m) correlation, which took ~20 minutes and would never
 *      be run twice.
 *
 * This version: coarse-to-fine, measures DRIFT relative to the first reliable
 * window (so a constant offset cancels), and refuses to average in windows whose
 * correlation is too weak to mean anything.
 */
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const SR = 8000;            // analysis rate: enough for speech envelopes
const WIN = 64;             // seconds per measured window
const MIN_CORR = 0.5;       // below this the window is noise — do not report it
const DRIFT_LIMIT = 0.25;   // seconds of drift allowed across the whole film

const [, , video, narration] = process.argv;
if (!video || !narration) {
  console.error('usage: node tools/check-sync.mjs <video.mp4> <narration.wav>');
  process.exit(2);
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sync-'));

const pcm = (input, out, extra = []) => {
  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error', '-i', input,
    '-vn', '-ac', '1', '-ar', String(SR), '-f', 'f32le', ...extra, out,
  ]);
  return Float32Array.from(new Float32Array(fs.readFileSync(out).buffer.slice(0)));
};

// ── 1. decode both to mono float at SR ──────────────────────────────────────
const film = pcm(video, path.join(tmp, 'film.f32'));
const ref = pcm(narration, path.join(tmp, 'ref.f32'));

// ── 2. amplitude envelope, 10 ms hop ────────────────────────────────────────
const hop = SR / 100;
const env = (a) => {
  const n = Math.floor(a.length / hop);
  const e = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0;
    for (let k = 0; k < hop; k++) { const v = a[i * hop + k]; s += v * v; }
    e[i] = Math.sqrt(s / hop);
  }
  return e;
};
const ef = env(film), er = env(ref);
const toSec = (i) => i / 100;

// ── 3. normalised correlation of the reference against a film window ───────
const windowFor = (startIdx, len) => {
  let lo = -Infinity, hi = Infinity;
  return [startIdx, startIdx + len];
};
const corr = (a, b) => {
  const n = Math.min(a.length, b.length);
  if (n < 100) return 0;
  let ma = 0, mb = 0;
  for (let i = 0; i < n; i++) { ma += a[i]; mb += b[i]; }
  ma /= n; mb /= n;
  let num = 0, da = 0, db = 0;
  for (let i = 0; i < n; i++) {
    const x = a[i] - ma, y = b[i] - mb;
    num += x * y; da += x * x; db += y * y;
  }
  return da > 0 && db > 0 ? num / Math.sqrt(da * db) : 0;
};

// reference envelope slice for a window of the FILM, widened by the search span
const slice = (e, fromSec, dur) => {
  const i0 = Math.max(0, Math.round(fromSec * 100));
  return e.subarray(i0, Math.min(e.length, i0 + Math.round(dur * 100)));
};

/**
 * best correlation offset (seconds, film time - narration time) for the film
 * window starting at `from` seconds. Coarse pass at 200 ms steps, then 10 ms.
 */
const bestOffset = (from, dur = WIN, span = 6) => {
  const target = slice(ef, from, dur);
  if (target.length < 100) return null;
  const coarse = [];
  for (let o = -span; o <= span; o += 0.2) {
    const r = slice(er, from - o, dur);
    if (r.length < target.length * 0.9) continue;
    coarse.push([o, corr(target, r)]);
  }
  if (!coarse.length) return null;
  coarse.sort((a, b) => b[1] - a[1]);
  const [, ] = [];
  let best = coarse[0];
  for (let o = best[0] - 0.2; o <= best[0] + 0.2; o += 0.01) {
    const r = slice(er, from - o, dur);
    if (r.length < target.length * 0.9) continue;
    const c = corr(target, r);
    if (c > best[1]) best = [o, c];
  }
  return {offset: best[0], corr: best[1], at: from};
};

// ── 4. sample windows across the film ──────────────────────────────────────
const filmDur = toSec(ef.length);
const nWin = Math.max(3, Math.min(12, Math.floor(filmDur / 150)));
const step = Math.max(WIN, (filmDur - 10) / nWin);
const raw = [];
for (let t = 5; t < filmDur - WIN - 1; t += step) {
  const r = bestOffset(t);
  if (r && r.corr >= MIN_CORR) raw.push(r);
}

if (!raw.length) {
  console.error('FAIL: no window correlated above', MIN_CORR, '— audio may be missing or unrelated');
  process.exit(1);
}

// ── 5. drift is measured RELATIVE to the first reliable window ─────────────
const base = raw[0];
const drift = raw.map((r) => ({...r, rel: r.offset - base.offset}));
const maxDrift = Math.max(...drift.map((d) => Math.abs(d.rel)));

console.log(`windows measured : ${raw.length} of ~${nWin} (correlation >= ${MIN_CORR})`);
for (const d of drift) {
  console.log(
    `  ${String(d.at.toFixed(1)).padStart(7)}s  offset ${d.offset.toFixed(3)}s` +
    `  drift ${(d.rel >= 0 ? '+' : '') + d.rel.toFixed(3)}s  corr ${d.corr.toFixed(2)}`,
  );
}
console.log(`constant lead    : ${base.offset.toFixed(3)}s  (LEAD_IN is 3 s by design)`);
console.log(`drift across film: ${maxDrift.toFixed(3)}s  (limit ${DRIFT_LIMIT}s)`);

if (raw.length < 3) {
  console.log('WARNING: fewer than 3 reliable windows — drift estimate is weak, listen to the film before shipping');
}
if (maxDrift > DRIFT_LIMIT) {
  console.error('FAIL: audio drifts out of sync');
  process.exit(1);
}
console.log(`PASS: audio in sync (drift ${maxDrift.toFixed(3)}s across the film)`);
