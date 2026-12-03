import type { OpticalScheme } from "../api/client";

export type SchemeEnd = OpticalScheme["links"][number]["a"];

export function endKey(e: {
  kind: string;
  ref: string | null;
  side: number;
  port?: number;
}): string {
  if (e.kind === "fiber") return `fiber:${e.ref}:${e.side}`;
  if (
    e.kind === "cross" ||
    e.kind === "splitter" ||
    e.kind === "device" ||
    e.kind === "mux"
  ) {
    return `${e.kind}:${e.ref}:${e.side}:${e.port ?? 0}`;
  }
  return "";
}

/** Walk patch cords inside a node from equipment/cross ports until fibers (GIS schemeReach). */
export function schemeReach(
  allLinks: OpticalScheme["links"],
  muxes: Array<{ id: string; wavelengths: number[] }>,
  starts: string[],
  known: number | null = null,
  stopAtCross = false,
): { ends: Set<string>; links: Set<string>; lambda: number | null } {
  const byEnd = new Map<string, Array<{ linkId: string; other: SchemeEnd }>>();
  for (const link of allLinks) {
    for (const [e, other] of [
      [link.a, link.b],
      [link.b, link.a],
    ] as const) {
      const k = endKey(e);
      if (!k) continue;
      const list = byEnd.get(k) ?? [];
      list.push({ linkId: link.id, other });
      byEnd.set(k, list);
    }
  }
  const ends = new Set<string>();
  const links = new Set<string>();
  const queue = starts.map((key) => ({ key, root: true }));
  let lambda = known;
  while (queue.length) {
    const { key: k, root } = queue.shift()!;
    if (!k || ends.has(k)) continue;
    ends.add(k);
    const [kind, ref, side, port] = k.split(":");
    if (kind === "device" && !root) continue;
    if (stopAtCross && kind === "cross") continue;
    for (const on of byEnd.get(k) ?? []) {
      links.add(on.linkId);
      queue.push({ key: endKey(on.other), root: false });
    }
    if (kind === "cross") {
      queue.push({ key: `cross:${ref}:${3 - Number(side)}:${port}`, root: false });
    }
    if (kind === "mux") {
      const m = muxes.find((x) => x.id === ref);
      if (!m) continue;
      if (side === "2") {
        lambda ??= m.wavelengths[Number(port) - 1] ?? null;
        queue.push({ key: `mux:${ref}:1:1`, root: false });
      } else if (lambda !== null && m.wavelengths.includes(lambda)) {
        queue.push({
          key: `mux:${ref}:2:${m.wavelengths.indexOf(lambda) + 1}`,
          root: false,
        });
      }
    }
  }
  return { ends, links, lambda };
}

export function fiberFromReach(
  scheme: OpticalScheme,
  starts: string[],
): { fiberId: string; side: number; lambda: number | null } | null {
  const muxes = scheme.muxes.map((m) => ({
    id: String(m.id),
    wavelengths: Array.isArray(m.wavelengths)
      ? m.wavelengths.map((v) => Number(v))
      : [],
  }));
  const linkCount = (key: string) =>
    scheme.links.filter((l) => endKey(l.a) === key || endKey(l.b) === key).length;
  const stopAtCross = starts.some(
    (k) => k.startsWith("device:") && linkCount(k) > 1,
  );
  const reached = schemeReach(scheme.links, muxes, starts, null, stopAtCross);
  if (stopAtCross) return null;
  for (const k of reached.ends) {
    if (!k.startsWith("fiber:")) continue;
    const parts = k.split(":");
    const fiberId = parts[1];
    const side = Number(parts[2]);
    if (fiberId && (side === 1 || side === 2)) {
      return { fiberId, side, lambda: reached.lambda };
    }
  }
  return null;
}

export function describeEnd(scheme: OpticalScheme, e: SchemeEnd): string {
  if (e.kind === "fiber") {
    for (const end of scheme.ends) {
      const fiber = end.fibers.find((f) => f.id === e.ref);
      if (fiber) return `ОВ ${fiber.number} · ${end.name || end.other.title || "кабель"}`;
    }
    return "волокно";
  }
  if (e.kind === "cross") {
    const cross = scheme.crosses.find((c) => String(c.id) === e.ref);
    const labels = (cross?.portLabels as Record<string, string> | undefined) ?? {};
    const note = labels[String(e.port)] || "";
    return `кросс порт ${e.port}${note ? ` «${note}»` : ""}`;
  }
  if (e.kind === "splitter") {
    const s = scheme.splitters.find((x) => String(x.id) === e.ref);
    const labels = (s?.portLabels as Record<string, string> | undefined) ?? {};
    const note = labels[`${e.side}:${e.port}`] || "";
    const name = e.side === 1 ? "вход" : "выход";
    return `делитель ${name} ${e.port}${note ? ` «${note}»` : ""}`;
  }
  if (e.kind === "device") {
    const d = scheme.devices.find((x) => String(x.id) === e.ref);
    const ports = Array.isArray(d?.ports) ? d.ports : [];
    const port = ports[e.port - 1] as { name?: string; label?: string } | undefined;
    const title = String(d?.name || d?.model || "оборудование");
    const pname = port?.name || `порт ${e.port}`;
    const plabel = port?.label ? ` (${port.label})` : "";
    return `${title} · ${pname}${plabel}`;
  }
  if (e.kind === "mux") {
    const m = scheme.muxes.find((x) => String(x.id) === e.ref);
    const waves = Array.isArray(m?.wavelengths) ? m.wavelengths : [];
    if (e.side === 1) return "CWDM COM";
    return `CWDM ${waves[e.port - 1] ?? e.port} нм`;
  }
  return "конец";
}

/** Where a fiber end at this node is patched to (equipment/cross/…). */
export function fiberArrivalLabel(
  scheme: OpticalScheme,
  fiberId: string,
  side: number,
): string | null {
  const key = `fiber:${fiberId}:${side}`;
  for (const link of scheme.links) {
    if (endKey(link.a) === key) return describeEnd(scheme, link.b);
    if (endKey(link.b) === key) return describeEnd(scheme, link.a);
  }
  return null;
}
