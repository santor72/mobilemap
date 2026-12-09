import { fiberColor } from "./palette";
import { endKey, fiberArrivalLabel } from "./reach";
import type { OpticalScheme } from "./types";

export type Anchor = {
  key: string;
  x: number;
  y: number;
  /** Outward horizontal normal for splice stubs (−1 left, +1 right). */
  nx: number;
  fiberId?: string;
  side?: number;
  title: string;
};
export type CableEnd = OpticalScheme["ends"][number];

/** Row pitch for a fiber hit-target (GIS uses 20). */
export const ROW = 16;
/** Depth of cable bar: number column + color module. */
export const BAR_DEPTH = 52;

export function layout(scheme: OpticalScheme): {
  W: number;
  H: number;
  anchors: Map<string, Anchor>;
  bars: Array<{
    end: CableEnd;
    x: number;
    y: number;
    w: number;
    h: number;
    vertical: boolean;
  }>;
} {
  const W = Math.max(scheme.node.width || 1000, 640);
  const H = Math.max(scheme.node.height || 1000, 640);
  const pad = 48;
  const byEdge: Record<number, CableEnd[]> = { 1: [], 2: [], 3: [], 4: [] };
  for (const end of scheme.ends) {
    const edge = [1, 2, 3, 4].includes(end.edge) ? end.edge : 1;
    byEdge[edge].push(end);
  }
  for (const edge of [1, 2, 3, 4]) {
    byEdge[edge].sort(
      (a, b) =>
        (a.order ?? 10_000) - (b.order ?? 10_000) ||
        a.cableId.localeCompare(b.cableId),
    );
  }
  const anchors = new Map<string, Anchor>();
  const bars: Array<{
    end: CableEnd;
    x: number;
    y: number;
    w: number;
    h: number;
    vertical: boolean;
  }> = [];

  const placeEdge = (edge: number, list: CableEnd[]) => {
    let cursor = pad;
    for (const end of list) {
      const n = Math.max(1, end.fibers.length);
      const fiberSpan = n * ROW;
      const gap = end.offset ?? 12;
      cursor += gap;
      const vertical = edge === 1 || edge === 3;
      let x = 0;
      let y = 0;
      let w = BAR_DEPTH;
      let h = fiberSpan;
      if (edge === 1) {
        x = 8;
        y = cursor;
        w = BAR_DEPTH;
        h = fiberSpan;
      } else if (edge === 3) {
        x = W - BAR_DEPTH - 8;
        y = cursor;
        w = BAR_DEPTH;
        h = fiberSpan;
      } else if (edge === 2) {
        x = cursor;
        y = 8;
        w = fiberSpan;
        h = BAR_DEPTH;
      } else {
        x = cursor;
        y = H - BAR_DEPTH - 8;
        w = fiberSpan;
        h = BAR_DEPTH;
      }
      bars.push({ end, x, y, w, h, vertical });
      end.fibers.forEach((fiber, i) => {
        // Anchor on the inward face of the cable bar so splices run into the node.
        const ax = vertical
          ? edge === 1
            ? x + w
            : x
          : x + (i + 0.5) * ROW;
        const ay = vertical
          ? y + (i + 0.5) * ROW
          : edge === 2
            ? y + h
            : y;
        const nx = vertical ? (edge === 1 ? 1 : -1) : 0;
        const key = endKey({ kind: "fiber", ref: fiber.id, side: end.side });
        anchors.set(key, {
          key,
          x: ax,
          y: ay,
          nx,
          fiberId: fiber.id,
          side: end.side,
          title: `ОВ ${fiber.number} · ${fiberColor(fiber.color).name} → ${fiber.leadsTo.title || "…"}`,
        });
      });
      cursor += fiberSpan;
    }
  };
  placeEdge(1, byEdge[1]);
  placeEdge(2, byEdge[2]);
  placeEdge(3, byEdge[3]);
  placeEdge(4, byEdge[4]);

  // Place crosses / splitters / devices / muxes by stored x,y (fallback grid).
  let fallbackX = W / 2 - 40;
  let fallbackY = H / 2 - 40;
  for (const cross of scheme.crosses) {
    const id = String(cross.id);
    const ports = Number(cross.ports || 0);
    const cx = Number(cross.x || fallbackX);
    const cy = Number(cross.y || fallbackY);
    const cableSide = Number(cross.cableSide || 1);
    for (let p = 1; p <= ports; p++) {
      const yy = cy + 28 + (p - 0.5) * 18;
      for (const side of [1, 2] as const) {
        const onCableFace = side === cableSide;
        const xx = onCableFace ? cx : cx + 96;
        const key = endKey({ kind: "cross", ref: id, side, port: p });
        anchors.set(key, {
          key,
          x: xx,
          y: yy,
          nx: onCableFace ? -1 : 1,
          title: `Кросс порт ${p}`,
        });
      }
    }
    fallbackX += 20;
    fallbackY += 20;
  }
  for (const splitter of scheme.splitters) {
    const id = String(splitter.id);
    const sx = Number(splitter.x || fallbackX);
    const sy = Number(splitter.y || fallbackY);
    const inputs = Number(splitter.inputs || 1);
    const outputs = Number(splitter.outputs || 1);
    for (let p = 1; p <= inputs; p++) {
      const key = endKey({ kind: "splitter", ref: id, side: 1, port: p });
      anchors.set(key, {
        key,
        x: sx,
        y: sy + 20 + (p - 0.5) * 16,
        nx: -1,
        title: `Вход ${p}`,
      });
    }
    for (let p = 1; p <= outputs; p++) {
      const key = endKey({ kind: "splitter", ref: id, side: 2, port: p });
      anchors.set(key, {
        key,
        x: sx + 110,
        y: sy + 20 + (p - 0.5) * 16,
        nx: 1,
        title: `Выход ${p}`,
      });
    }
    fallbackX += 20;
    fallbackY += 20;
  }
  for (const device of scheme.devices) {
    const id = String(device.id);
    const ports = Array.isArray(device.ports) ? device.ports : [];
    const dx = Number(device.x || fallbackX);
    const dy = Number(device.y || fallbackY);
    ports.forEach((p, i) => {
      const port = i + 1;
      const key = endKey({ kind: "device", ref: id, side: 1, port });
      const pname =
        p && typeof p === "object" && "name" in p
          ? String((p as { name?: string }).name || `порт ${port}`)
          : `порт ${port}`;
      // Ports on the left face so splices from cable bars meet the jack, not under the chassis.
      anchors.set(key, {
        key,
        x: dx,
        y: dy + 28 + (port - 0.5) * 18,
        nx: -1,
        title: `${String(device.name || device.model || "устройство")} · ${pname}`,
      });
    });
    fallbackX += 20;
    fallbackY += 20;
  }
  for (const mux of scheme.muxes) {
    const id = String(mux.id);
    const waves = Array.isArray(mux.wavelengths) ? mux.wavelengths : [];
    const mx = Number(mux.x || fallbackX);
    const my = Number(mux.y || fallbackY);
    {
      const key = endKey({ kind: "mux", ref: id, side: 1, port: 1 });
      anchors.set(key, {
        key,
        x: mx,
        y: my + 28 + Math.max(1, waves.length) * 9,
        nx: -1,
        title: "CWDM COM",
      });
    }
    waves.forEach((nm, i) => {
      const port = i + 1;
      const key = endKey({ kind: "mux", ref: id, side: 2, port });
      anchors.set(key, {
        key,
        x: mx + 110,
        y: my + 28 + (port - 0.5) * 18,
        nx: 1,
        title: `CWDM ${nm} нм`,
      });
    });
  }
  return { W, H, anchors, bars };
}


/** Escape text for use inside SVG/HTML markup. */
export function escape(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function portMark(
  key: string,
  title: string,
  x: number,
  y: number,
  opts: {
    selected?: boolean;
    linked?: boolean;
    label?: string;
    labelSide?: "left" | "right";
  } = {},
): string {
  const tip = escape(title);
  const selected = !!opts.selected;
  const linked = !!opts.linked;
  // Selected wins; linked ports are green so occupied jacks read at a glance.
  const fill = selected ? "#ff6d00" : linked ? "#43a047" : "#607d8b";
  const labelSide = opts.labelSide ?? "right";
  const labelText = opts.label ? escape(opts.label.slice(0, 28)) : "";
  const lx = labelSide === "right" ? x + 10 : x - 10;
  const anchor = labelSide === "right" ? "start" : "end";
  return `<g data-end="${escape(key)}" data-end-title="${tip}" class="optical-port${selected ? " is-selected" : ""}${linked ? " is-linked" : ""}" role="button" tabindex="0" aria-label="${tip}">
    <title>${tip}</title>
    <circle cx="${x}" cy="${y}" r="${selected ? 7 : 6}" fill="${fill}" stroke="#eceff1" stroke-width="${selected ? 2.5 : 1.5}"/>
    ${labelText ? `<text x="${lx}" y="${y}" font-size="10" fill="#ffe082" text-anchor="${anchor}" dominant-baseline="middle" pointer-events="none">${labelText}</text>` : ""}
  </g>`;
}

/** Cubic splice that leaves each end along its outward normal so the line meets the port face. */
export function splicePath(a: Anchor, b: Anchor): string {
  const stub = 36;
  const aNx = a.nx || (a.x <= b.x ? -1 : 1);
  const bNx = b.nx || (b.x >= a.x ? 1 : -1);
  const c1x = a.x + aNx * stub;
  const c2x = b.x + bNx * stub;
  return `M ${a.x} ${a.y} C ${c1x} ${a.y}, ${c2x} ${b.y}, ${b.x} ${b.y}`;
}

export function linkedEndKeys(scheme: OpticalScheme): Set<string> {
  const keys = new Set<string>();
  for (const link of scheme.links) {
    keys.add(endKey(link.a));
    keys.add(endKey(link.b));
  }
  return keys;
}

export function fiberRowSvg(
  scheme: OpticalScheme,
  end: CableEnd,
  fiber: CableEnd["fibers"][number],
  i: number,
  x: number,
  y: number,
  w: number,
  h: number,
  vertical: boolean,
  selectedFiberId: string | null | undefined,
): string {
  const color = fiberColor(fiber.color);
  const selected = fiber.id === selectedFiberId;
  const stroke = selected ? "#ff6d00" : "#111";
  const strokeW = selected ? 2.5 : 1;
  const arrival = fiberArrivalLabel(scheme, fiber.id, end.side);
  const note = (fiber.label || "").trim() || arrival || "";
  const tip = escape(
    `ОВ ${fiber.number} · ${color.name}${note ? ` → ${note}` : ""}${fiber.leadsTo.title ? ` · ${fiber.leadsTo.title}` : ""}`,
  );
  if (vertical) {
    const ry = y + i * ROW;
    const numX = x + 10;
    const modX = x + 20;
    const modW = Math.max(12, w - 24);
    const noteX = x < 200 ? x + w + 4 : x - 4;
    const noteAnchor = x < 200 ? "start" : "end";
    return `<g data-fiber="${fiber.id}" data-side="${end.side}" class="optical-fiber${selected ? " is-selected" : ""}" role="button" tabindex="0" aria-label="${tip}">
      <title>${tip}</title>
      <rect x="${x}" y="${ry}" width="${w}" height="${ROW}" fill="${selected ? "rgba(255,109,0,0.18)" : "transparent"}"/>
      <text x="${numX}" y="${ry + ROW / 2}" font-size="10" font-weight="600" fill="#eceff1" text-anchor="middle" dominant-baseline="middle" pointer-events="none">${fiber.number}</text>
      <rect x="${modX}" y="${ry + 2}" width="${modW}" height="${ROW - 4}" rx="2" fill="${color.hex}" stroke="${stroke}" stroke-width="${strokeW}" pointer-events="none"/>
      ${note ? `<text x="${noteX}" y="${ry + ROW / 2}" font-size="9" fill="#ffe082" text-anchor="${noteAnchor}" dominant-baseline="middle" pointer-events="none">${escape(note.slice(0, 32))}</text>` : ""}
    </g>`;
  }
  const rx = x + i * ROW;
  const numY = y + 12;
  const modY = y + 20;
  const modH = Math.max(12, h - 24);
  return `<g data-fiber="${fiber.id}" data-side="${end.side}" class="optical-fiber${selected ? " is-selected" : ""}" role="button" tabindex="0" aria-label="${tip}">
    <title>${tip}</title>
    <rect x="${rx}" y="${y}" width="${ROW}" height="${h}" fill="${selected ? "rgba(255,109,0,0.18)" : "transparent"}"/>
    <text x="${rx + ROW / 2}" y="${numY}" font-size="10" font-weight="600" fill="#eceff1" text-anchor="middle" dominant-baseline="middle" pointer-events="none">${fiber.number}</text>
    <rect x="${rx + 2}" y="${modY}" width="${ROW - 4}" height="${modH}" rx="2" fill="${color.hex}" stroke="${stroke}" stroke-width="${strokeW}" pointer-events="none"/>
  </g>`;
}

export function gearBodiesSvg(scheme: OpticalScheme): string {
  const parts: string[] = [];
  for (const c of scheme.crosses) {
    const ports = Number(c.ports || 0);
    const x = Number(c.x || 0);
    const y = Number(c.y || 0);
    const h = 28 + ports * 18;
    parts.push(
      `<rect x="${x}" y="${y}" width="96" height="${h}" rx="3" fill="#37474f" stroke="#90a4ae"/><text x="${x + 6}" y="${y + 16}" font-size="11" fill="#eceff1" pointer-events="none">${escape(String(c.label || "Кросс"))} · ${ports}</text>`,
    );
  }
  for (const s of scheme.splitters) {
    const inputs = Number(s.inputs || 1);
    const outputs = Number(s.outputs || 1);
    const x = Number(s.x || 0);
    const y = Number(s.y || 0);
    const h = 28 + Math.max(inputs, outputs) * 16;
    parts.push(
      `<rect x="${x}" y="${y}" width="110" height="${h}" rx="3" fill="#455a64" stroke="#80cbc4"/><text x="${x + 6}" y="${y + 16}" font-size="11" fill="#e0f2f1" pointer-events="none">${escape(String(s.type || s.label || "делитель"))}</text>`,
    );
  }
  for (const d of scheme.devices) {
    const ports = Array.isArray(d.ports) ? d.ports : [];
    const x = Number(d.x || 0);
    const y = Number(d.y || 0);
    const h = 28 + Math.max(1, ports.length) * 18;
    parts.push(
      `<rect x="${x}" y="${y}" width="168" height="${h}" rx="4" fill="#212121" stroke="#ffcc80"/><text x="${x + 14}" y="${y + 16}" font-size="11" fill="#ffe0b2" pointer-events="none">${escape(String(d.name || d.model || "OLT"))}</text>`,
    );
  }
  for (const m of scheme.muxes) {
    const waves = Array.isArray(m.wavelengths) ? m.wavelengths : [];
    const x = Number(m.x || 0);
    const y = Number(m.y || 0);
    const h = 28 + Math.max(1, waves.length) * 18;
    parts.push(
      `<rect x="${x}" y="${y}" width="110" height="${h}" rx="4" fill="#4a148c" stroke="#ce93d8"/><text x="${x + 6}" y="${y + 16}" font-size="11" fill="#f3e5f5" pointer-events="none">CWDM ${waves.length}${m.label ? ` · ${escape(String(m.label))}` : ""}</text>`,
    );
  }
  return parts.join("");
}

export function gearPortsSvg(
  scheme: OpticalScheme,
  anchors: Map<string, Anchor>,
  selectedEndKey: string | null | undefined,
  linked: Set<string>,
): string {
  const parts: string[] = [];

  for (const c of scheme.crosses) {
    const id = String(c.id);
    const ports = Number(c.ports || 0);
    const labels = (c.portLabels as Record<string, string> | undefined) ?? {};
    for (let p = 1; p <= ports; p++) {
      for (const side of [1, 2] as const) {
        const key = endKey({ kind: "cross", ref: id, side, port: p });
        const a = anchors.get(key);
        if (!a) continue;
        const note = labels[String(p)] || "";
        const title = note ? `Кросс порт ${p} «${note}»` : `Кросс порт ${p}`;
        parts.push(
          portMark(key, title, a.x, a.y, {
            selected: key === selectedEndKey,
            linked: linked.has(key),
            label: side === 2 ? note || String(p) : String(p),
            labelSide: side === 1 ? "left" : "right",
          }),
        );
      }
    }
  }

  for (const s of scheme.splitters) {
    const id = String(s.id);
    const inputs = Number(s.inputs || 1);
    const outputs = Number(s.outputs || 1);
    const labels = (s.portLabels as Record<string, string> | undefined) ?? {};
    for (let p = 1; p <= inputs; p++) {
      const key = endKey({ kind: "splitter", ref: id, side: 1, port: p });
      const a = anchors.get(key);
      if (!a) continue;
      const note = labels[`1:${p}`] || "";
      parts.push(
        portMark(key, `Вход ${p}${note ? ` «${note}»` : ""}`, a.x, a.y, {
          selected: key === selectedEndKey,
          linked: linked.has(key),
          label: note || `вх.${p}`,
          labelSide: "left",
        }),
      );
    }
    for (let p = 1; p <= outputs; p++) {
      const key = endKey({ kind: "splitter", ref: id, side: 2, port: p });
      const a = anchors.get(key);
      if (!a) continue;
      const note = labels[`2:${p}`] || "";
      parts.push(
        portMark(key, `Выход ${p}${note ? ` «${note}»` : ""}`, a.x, a.y, {
          selected: key === selectedEndKey,
          linked: linked.has(key),
          label: note || `вых.${p}`,
          labelSide: "right",
        }),
      );
    }
  }

  for (const d of scheme.devices) {
    const id = String(d.id);
    const ports = Array.isArray(d.ports) ? d.ports : [];
    ports.forEach((raw, i) => {
      const port = i + 1;
      const key = endKey({ kind: "device", ref: id, side: 1, port });
      const a = anchors.get(key);
      if (!a) return;
      const p =
        raw && typeof raw === "object"
          ? (raw as { name?: string; label?: string })
          : {};
      const pname = String(p.name || `порт ${port}`);
      const plabel = String(p.label || "").trim();
      const shown = plabel ? `${pname} · ${plabel}` : pname;
      parts.push(
        portMark(key, `${String(d.name || d.model || "устройство")} · ${shown}`, a.x, a.y, {
          selected: key === selectedEndKey,
          linked: linked.has(key),
          label: shown,
          labelSide: "right",
        }),
      );
    });
  }

  for (const m of scheme.muxes) {
    const id = String(m.id);
    const waves = Array.isArray(m.wavelengths) ? m.wavelengths.map(Number) : [];
    const labels = (m.portLabels as Record<string, string> | undefined) ?? {};
    {
      const key = endKey({ kind: "mux", ref: id, side: 1, port: 1 });
      const a = anchors.get(key);
      if (a) {
        const note = labels["1:1"] || "COM";
        parts.push(
          portMark(key, "CWDM COM", a.x, a.y, {
            selected: key === selectedEndKey,
            linked: linked.has(key),
            label: note,
            labelSide: "left",
          }),
        );
      }
    }
    waves.forEach((nm, i) => {
      const port = i + 1;
      const key = endKey({ kind: "mux", ref: id, side: 2, port });
      const a = anchors.get(key);
      if (!a) return;
      const note = labels[`2:${port}`] || `${nm} нм`;
      parts.push(
        portMark(key, `CWDM ${nm} нм`, a.x, a.y, {
          selected: key === selectedEndKey,
          linked: linked.has(key),
          label: note,
          labelSide: "right",
        }),
      );
    });
  }

  return parts.join("");
}


export type SchemeSvgOptions = {
  selectedFiberId?: string | null;
  selectedEndKey?: string | null;
};

export type SchemeSvgContent = {
  W: number;
  H: number;
  /** Inner markup of the <svg> element (background, gear, cables, links, ports). */
  markup: string;
};

/** Build SVG innards for a scheme. Pure: returns strings only, never touches the DOM. */
export function buildSchemeSvgContent(
  scheme: OpticalScheme,
  options: SchemeSvgOptions = {},
): SchemeSvgContent {
  const { selectedFiberId, selectedEndKey } = options;
  const { W, H, anchors, bars } = layout(scheme);
  const linked = linkedEndKeys(scheme);
  const linkPaths: string[] = [];
  for (const link of scheme.links) {
    const a = anchors.get(endKey(link.a));
    const b = anchors.get(endKey(link.b));
    if (!a || !b) continue;
    const aKey = endKey(link.a);
    const bKey = endKey(link.b);
    const lit = !!(
      selectedEndKey === aKey ||
      selectedEndKey === bKey ||
      (selectedFiberId &&
        (aKey === `fiber:${selectedFiberId}:1` ||
          aKey === `fiber:${selectedFiberId}:2` ||
          bKey === `fiber:${selectedFiberId}:1` ||
          bKey === `fiber:${selectedFiberId}:2`))
    );
    const stroke = lit ? "#ff6d00" : "#90caf9";
    const width = lit ? 3 : 2;
    linkPaths.push(
      `<path data-link-a="${escape(aKey)}" data-link-b="${escape(bKey)}" d="${splicePath(a, b)}" fill="none" stroke="${stroke}" stroke-width="${width}" opacity="0.95" class="optical-link"/>`,
    );
  }

  const barSvg = bars
    .map(({ end, x, y, w, h, vertical }) => {
      const label = escape(end.name || end.other.title || "Кабель");
      const fibers = end.fibers
        .map((fiber, i) =>
          fiberRowSvg(scheme, end, fiber, i, x, y, w, h, vertical, selectedFiberId),
        )
        .join("");
      const labelX = vertical ? (x < W / 2 ? x + w + 6 : x - 6) : x;
      const labelY = vertical ? y + 12 : y < H / 2 ? y - 6 : y + h + 14;
      const anchor = vertical && x > W / 2 ? "end" : "start";
      return `<g>
        <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="4" fill="#263238" stroke="#546e7a"/>
        <text x="${labelX}" y="${labelY}" font-size="11" fill="#cfd8dc" text-anchor="${anchor}">${label} · ${end.fiberCount} ОВ</text>
        ${fibers}
      </g>`;
    })
    .join("");

  const bodies = gearBodiesSvg(scheme);
  const ports = gearPortsSvg(scheme, anchors, selectedEndKey, linked);
  const markup = `
        <rect width="${W}" height="${H}" fill="#102027"/>
        ${bodies}
        ${barSvg}
        ${linkPaths.join("")}
        ${ports}
      `;
  return { W, H, markup };
}
