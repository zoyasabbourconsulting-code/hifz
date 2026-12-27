import { useCurrentFrame } from "remotion";
import geo from "../production/geometry.json";
import glyphs from "./glyphs.json";
import { C, AR } from "./dna";
import { arrive, leave, mix, p, settle, travel } from "./motion";

// Arabic here is a key into pre-shaped outlines in visual order, so no rtl container is needed.
const Y = 1010; // the spine wall, and the baseline stroke of the word
const S = 0.31; // font units -> px
const BAR = 153.76 * S;
const [TAH, , KHAH] = glyphs.words["خـط"];
const HOME = geo.trees[0]; // where the dot of the khah will be planted

/** Frame-by-frame state of the kashida: left end, right end, thickness. */
const bar = (f: number) => {
  const gap = 34 - 16 * p(f, 12, 19, travel) + mix(0, 306, settle(p(f, 19, 45))); // draw back, then let go
  const w = TAH.advance * S + KHAH.advance * S + gap;
  const left = 540 - w / 2;
  const t = p(f, 44, 60, travel);
  return {
    gap, left,
    x0: mix(left + 40 * S, 230 - geo.wallOuter / 2, t),
    x1: mix(left + w - 46 * S, 850 + geo.wallOuter / 2, t),
    h: mix(BAR, geo.wallOuter, t),
  };
};

export const Word: React.FC = () => {
  const f = useCurrentFrame();
  const b = bar(f);
  const base = Y + BAR / 2;
  const sink = p(f, 38, 53, leave); // the letters drain down into the line
  const khahX = b.left + TAH.advance * S + b.gap;
  const dot = KHAH.dots!.box;
  const from = [khahX + ((dot[0] + dot[2]) / 2) * S, base - ((dot[1] + dot[3]) / 2) * S];
  const fly = p(f, 44, 66, travel);
  const at = [mix(from[0], HOME[0], fly), mix(from[1], HOME[1], fly) - Math.sin(fly * Math.PI) * 70];
  const body = (d: string, x: number, drop: number) => (
    <path d={d} fill={C.ink} transform={`translate(${x} ${base + drop}) scale(${S} ${-S})`} />
  );
  return (
    <g>
      <clipPath id="above"><rect x={0} y={0} width={1080} height={Y + b.h / 2} /></clipPath>
      {f < 54 ? (
        <g clipPath="url(#above)">
          {body(TAH.body!.d, b.left, sink * 270)}
          {body(KHAH.body!.d, khahX, p(f, 40, 55, leave) * 180)}
        </g>
      ) : null}
      <rect x={b.x0} y={Y - b.h / 2} width={b.x1 - b.x0} height={b.h} fill={C.ink} />
      <circle cx={at[0]} cy={at[1]} r={mix(80 * S, HOME[2], p(f, 56, 74, arrive))} fill={f < 44 ? C.ink : C.tree}
        style={{ fill: `color-mix(in srgb, ${C.tree} ${p(f, 50, 72) * 100}%, ${C.ink})` }} />
      <text x={540} y={1112} textAnchor="middle" fill={C.ink} fontFamily={AR} fontWeight={400} fontSize={44}
        opacity={p(f, 6, 14) * (1 - p(f, 44, 52))}>a line</text>
    </g>
  );
};

const poly = (pts: number[][]) => pts.map(([x, y]) => `${x},${y}`).join(" ");
const len = (pts: number[][]) => pts.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]), 0);
const NORTH = [[230, 1010], [230, 620], [640, 620], [640, 760], [850, 760], [850, 1010]];
const SOUTH = [[850, 1010], [850, 1300], [230, 1300], [230, 1010]];

const Stroke: React.FC<{ pts: number[][]; w: number; t: number; cap?: "square" | "butt" }> = ({ pts, w, t, cap = "butt" }) => {
  const L = len(pts);
  return t <= 0 ? null : (
    <polyline points={poly(pts)} fill="none" stroke={C.ink} strokeWidth={w} strokeLinejoin="miter" strokeLinecap={cap}
      strokeDasharray={`${L} ${L}`} strokeDashoffset={L * (1 - t)} />
  );
};

export const Plan: React.FC = () => {
  const f = useCurrentFrame();
  const d = p(f, 72, 88, travel);
  return (
    <g>
      {/* both ends of the same line keep travelling until they meet */}
      <Stroke pts={NORTH} w={geo.wallOuter} t={p(f, 58, 86, travel)} />
      <Stroke pts={SOUTH} w={geo.wallOuter} t={p(f, 59, 84, travel)} />
      {geo.partitions.map((s, i) => <Stroke key={i} pts={s} w={geo.wallInner} t={p(f, 72 + i * 3, 86 + i * 3, travel)} />)}
      {geo.trees.slice(1).map(([x, y, r], i) => (
        <circle key={i} cx={x} cy={y} r={r * settle(p(f, 78 + i * 3.25, 93 + i * 3.25))} fill={C.tree} />
      ))}
      {/* 620 px at 3 cm per px = 18.60 m */}
      <g opacity={1 - p(f, 103, 106)} stroke={C.ink} strokeWidth={2.5}>
        <line x1={850} x2={mix(850, 230, d)} y1={540} y2={540} />
        <line x1={850} x2={850} y1={526} y2={554} opacity={p(f, 71, 73)} />
        <line x1={230} x2={230} y1={526} y2={554} opacity={p(f, 86, 88)} />
        <text x={540} y={516} textAnchor="middle" stroke="none" fill={C.ink} fontFamily={AR} fontWeight={400} fontSize={38}
          style={{ fontVariantNumeric: "tabular-nums" }} opacity={p(f, 71, 74)}>{(18.6 * d).toFixed(2)} m</text>
      </g>
    </g>
  );
};
