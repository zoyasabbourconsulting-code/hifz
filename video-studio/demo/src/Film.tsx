import { AbsoluteFill, Img, delayRender, continueRender, staticFile, useCurrentFrame } from "remotion";
import geo from "../production/geometry.json";
import { Word, Plan } from "./Drawing";
import { Lockup } from "./Lockup";
import { AR } from "./dna";
import { p } from "./motion";

const INK_GONE = 119;

const wait = delayRender("fonts");
Promise.all(
  (["arabic", "latin"] as const).map(async (s) => {
    const f = new FontFace(AR, `url(${staticFile(`fonts/alexandria-${s}-wght-normal.woff2`)})`, {
      weight: "100 900",
      unicodeRange: s === "arabic" ? "U+0600-06FF, U+0750-077F, U+FB50-FDFF, U+FE70-FEFC" : "U+0000-00FF, U+2000-206F",
    });
    document.fonts.add(await f.load());
  }),
).then(() => continueRender(wait));

/** Paper first (an empty Blender frame from the same camera), then the rendered plates on the same pixels. */
const Ground: React.FC = () => {
  const f = useCurrentFrame();
  const src = f < geo.handoff ? "blank/0104.png" : `plates/${String(f).padStart(4, "0")}.jpg`;
  return <Img src={staticFile(src)} style={{ position: "absolute", width: 1080, height: 1920 }} />;
};

export const Film: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Ground />
      {/* the ink soaks into the rising walls instead of switching off; the camera has barely moved by then */}
      {f < INK_GONE ? (
        <svg width={1080} height={1920} style={{ position: "absolute", opacity: 1 - p(f, 111, INK_GONE) }}>
          <Word />
          <Plan />
        </svg>
      ) : null}
      <Lockup />
    </AbsoluteFill>
  );
};
