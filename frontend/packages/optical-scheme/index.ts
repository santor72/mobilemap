export type { OpticalScheme, FiberTrace } from "./types";
export { fiberColor } from "./palette";
export type { FiberColor } from "./palette";
export * from "./reach";
export {
  ROW,
  BAR_DEPTH,
  layout,
  splicePath,
  escape,
  portMark,
  fiberRowSvg,
  gearBodiesSvg,
  gearPortsSvg,
  linkedEndKeys,
  buildSchemeSvgContent,
} from "./svg";
export type {
  Anchor,
  CableEnd,
  SchemeSvgOptions,
  SchemeSvgContent,
} from "./svg";
