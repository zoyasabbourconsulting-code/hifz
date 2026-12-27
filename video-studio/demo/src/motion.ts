import { Easing, interpolate } from "remotion";
type E = (t: number) => number;
export const arrive = Easing.bezier(0.16, 1, 0.3, 1);
export const leave = Easing.bezier(0.7, 0, 0.84, 0);
export const travel = Easing.bezier(0.65, 0, 0.18, 1);
/** Clamped progress between two frames. */
export const p = (f: number, a: number, b: number, e: E = (t) => t) =>
  interpolate(f, [a, b], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: e });
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
/** Heavy settle: arrives, overshoots under 3 %, rests. Same curve as blender/scene.py. */
export const settle = (x: number) => {
  const t = Math.min(1, Math.max(0, x)) ** 1.7; // mass has to be accelerated first
  return 1 - Math.exp(-6.2 * t) * Math.cos(7 * t) * (1 - t);
};
