import { useCurrentFrame } from "remotion";
import glyphs from "./glyphs.json";
import { AR, C } from "./dna";
import { arrive, mix, p, settle } from "./motion";

const S = 0.142;
const [TAH, , KHAH, BEH] = glyphs.words["بخـط"];
const RIGHT = 902;
const BASE = 492;

/** Words are lit like the windows below them: amber first, then the colour of the evening. Right to left. */
const Lit: React.FC<{ children: string; at: number }> = ({ children, at }) => {
  const f = useCurrentFrame();
  return (
    <span style={{ display: "inline-block", marginInlineEnd: "0.27em", opacity: p(f, at, at + 7),
      color: `color-mix(in srgb, ${C.light} ${p(f, at + 5, at + 20) * 100}%, ${C.amber})` }}>{children}</span>
  );
};

export const Lockup: React.FC = () => {
  const f = useCurrentFrame();
  if (f < 218) return null;
  // the last word stretches along its kashida, exactly as the first one did
  const gap = mix(16, 372, settle(p(f, 236, 262)));
  const o = p(f, 230, 236);
  const beh = RIGHT - BEH.advance * S;
  const khah = beh - KHAH.advance * S;
  const tah = khah - gap - TAH.advance * S;
  const glyph = (d: string, x: number) => <path d={d} transform={`translate(${x} ${BASE}) scale(${S} ${-S})`} />;
  const fill = `color-mix(in srgb, ${C.light} ${p(f, 262, 280) * 100}%, ${C.amber})`;
  return (
    <>
      <div dir="rtl" lang="ar" style={{ position: "absolute", top: 222, right: 1080 - RIGHT, fontFamily: AR, fontWeight: 600, fontSize: 104, lineHeight: 1.4, whiteSpace: "nowrap" }}>
        <Lit at={220}>كل</Lit><Lit at={224}>أثرٍ</Lit><Lit at={228}>يبدأ</Lit>
      </div>
      <svg width={1080} height={700} style={{ position: "absolute" }}>
        <g fill={fill} opacity={o}>
          {glyph(BEH.body!.d, beh)}{glyph(BEH.dots!.d, beh)}{glyph(KHAH.body!.d, khah)}{glyph(KHAH.dots!.d, khah)}
          <rect x={tah + (TAH.advance - 10) * S} y={BASE - 153.76 * S} width={gap + 20 * S} height={153.76 * S} />
          {glyph(TAH.body!.d, tah)}
        </g>
      </svg>
      <div lang="en" style={{ position: "absolute", top: 548, right: 1080 - RIGHT, fontFamily: AR, fontWeight: 300, fontSize: 43, color: C.light, clipPath: `inset(-20% 0 -20% ${100 - p(f, 229, 246, arrive) * 100}%)` }}>
        Every landmark begins as a line
      </div>
    </>
  );
};
