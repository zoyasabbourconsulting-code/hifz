import { Composition } from "remotion";
import { Film } from "./Film";
import geo from "../production/geometry.json";
export const Root: React.FC = () => (
  <Composition id="Khatt" component={Film} durationInFrames={geo.frames} fps={geo.fps} width={geo.frame[0]} height={geo.frame[1]} />
);
