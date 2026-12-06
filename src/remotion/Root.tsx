import React from "react";
import { Composition } from "remotion";
import { Film, FPS, HEIGHT, TOTAL_FRAMES, WIDTH } from "../film/film";

// Render:  npx remotion render src/remotion/index.ts PaanBata out/paan-bata.mp4
export const RemotionRoot: React.FC = () => (
  <Composition
    id="PaanBata"
    component={Film}
    durationInFrames={TOTAL_FRAMES}
    fps={FPS}
    width={WIDTH}
    height={HEIGHT}
    defaultProps={{ audio: true, captions: true }}
  />
);
