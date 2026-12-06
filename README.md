# পানের বাটা · The Paan-Bata

19-minute 2D animated film built in code (Remotion + React + SVG, "Chhaya-Cut" style), timed to the real narration.

```
src/film/film.tsx        captions (timed to narration) · 48 shots · puppets · rooms · camera · audio mixing
src/remotion/            Remotion entry (Root.tsx, index.ts)
src/App.tsx              web player + shot list
public/audio/            narration.mp3  (from source-assets/narration.wav)
public/sfx/              24 ambience / foley / music beds   (tools/make_sfx.py)
source-assets/           original narration.wav, script.txt, style.zip (reference style)
tools/                   make_sfx.py · render-stills.mjs (frame audit)
AUDIT.md                 animator's audit + fixes
```

## Remote render (GitHub Actions)
Push to `main` (or Actions → *Render film (MP4)* → Run workflow). 13 runners render ~97 s chunks in parallel,
a final job merges them (+ narration, SFX, music) into `paan-bata.mp4` → workflow artifact **and** a GitHub Release.

## Local
```bash
npm install
npm run dev                                   # web player
npx remotion studio src/remotion/index.ts     # studio
npx remotion render src/remotion/index.ts PaanBata out/paan-bata.mp4
node tools/render-stills.mjs "[1200,5000]" out/stills   # audit specific frames
```
