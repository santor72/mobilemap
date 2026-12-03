export function equipmentCaption(caption: string | undefined): string {
  return (caption ?? "").replace(/\s+/g, " ").trim();
}

/** Titles are drawn at this zoom and above. Below it the name is a hover only. */
export function equipmentLabelText(
  caption: string | undefined,
  zoom: number,
  minZoom: number,
): string {
  const text = equipmentCaption(caption);
  const threshold = Number.isFinite(minZoom) ? minZoom : 13;
  if (!text || zoom < threshold) return "";
  return text;
}
