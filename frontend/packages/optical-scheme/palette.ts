export type FiberColor = {
  name: string;
  hex: string;
};

const FIBER_PALETTE: Record<number, FiberColor> = {
  1: { name: "белый", hex: "#eeeeee" },
  2: { name: "красный", hex: "#ff0000" },
  3: { name: "черный", hex: "#000001" },
  4: { name: "желтый", hex: "#ffff00" },
  5: { name: "синий", hex: "#0000ff" },
  6: { name: "зеленый", hex: "#00ff00" },
  7: { name: "оранжевый", hex: "#ff8000" },
  8: { name: "серый", hex: "#c0c0c0" },
  9: { name: "коричневый", hex: "#804000" },
  10: { name: "бирюзовый", hex: "#30d5c8" },
  11: { name: "фиолетовый", hex: "#800080" },
  12: { name: "розовый", hex: "#ff80ff" },
  30: { name: "натуральный", hex: "#dedbde" },
  34: { name: "голубой", hex: "#6ccff7" },
};

export function fiberColor(code: number): FiberColor {
  return FIBER_PALETTE[code] ?? { name: "нет данных", hex: "#000000" };
}
