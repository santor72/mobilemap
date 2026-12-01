import type { OpticalScheme } from "../api/client";
import { fiberColor } from "./palette";

type Anchor = { key: string; x: number; y: number; fiberId?: string; side?: number; title: string };
type CableEnd = OpticalScheme["ends"][number];

function endKey(kind: string, ref: string | null, side: number, port = 0): string {
  return `${kind}:${ref}:${side}:${port}`;
}

function layout(scheme: OpticalScheme): {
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
      const fiberSpan = Math.max(18, end.fibers.length * 14 + 24);
      const gap = end.offset ?? 12;
      cursor += gap;
      const vertical = edge === 1 || edge === 3;
      let x = 0;
      let y = 0;
      let w = 28;
      let h = fiberSpan;
      if (edge === 1) {
        x = 8;
        y = cursor;
        w = 28;
        h = fiberSpan;
      } else if (edge === 3) {
        x = W - 36;
        y = cursor;
        w = 28;
        h = fiberSpan;
      } else if (edge === 2) {
        x = cursor;
        y = 8;
        w = fiberSpan;
        h = 28;
      } else {
        x = cursor;
        y = H - 36;
        w = fiberSpan;
        h = 28;
      }
      bars.push({ end, x, y, w, h, vertical });
      end.fibers.forEach((fiber, i) => {
        const t = (i + 0.5) / Math.max(end.fibers.length, 1);
        const ax = vertical ? x + w / 2 : x + t * w;
        const ay = vertical ? y + t * h : y + h / 2;
        const key = endKey("fiber", fiber.id, end.side);
        anchors.set(key, {
          key,
          x: ax,
          y: ay,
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
      const yy = cy + 20 + (p - 0.5) * 16;
      for (const side of [1, 2] as const) {
        const xx = side === cableSide ? cx : cx + 80;
        anchors.set(endKey("cross", id, side, p), {
          key: endKey("cross", id, side, p),
          x: xx,
          y: yy,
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
      anchors.set(endKey("splitter", id, 1, p), {
        key: endKey("splitter", id, 1, p),
        x: sx,
        y: sy + p * 14,
        title: `Вход ${p}`,
      });
    }
    for (let p = 1; p <= outputs; p++) {
      anchors.set(endKey("splitter", id, 2, p), {
        key: endKey("splitter", id, 2, p),
        x: sx + 70,
        y: sy + p * 14,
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
    ports.forEach((_p, i) => {
      const port = i + 1;
      anchors.set(endKey("device", id, 1, port), {
        key: endKey("device", id, 1, port),
        x: dx + 40,
        y: dy + port * 14,
        title: `${String(device.name || device.model || "устройство")} · порт ${port}`,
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
    anchors.set(endKey("mux", id, 1, 1), {
      key: endKey("mux", id, 1, 1),
      x: mx,
      y: my + 20,
      title: "CWDM COM",
    });
    waves.forEach((nm, i) => {
      const port = i + 1;
      anchors.set(endKey("mux", id, 2, port), {
        key: endKey("mux", id, 2, port),
        x: mx + 70,
        y: my + port * 14,
        title: `CWDM ${nm} нм`,
      });
    });
  }
  return { W, H, anchors, bars };
}

function escape(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function renderOpticalScheme(
  host: HTMLElement,
  scheme: OpticalScheme,
  onFiber: (fiberId: string, side: number) => void,
): void {
  const { W, H, anchors, bars } = layout(scheme);
  const linkPaths: string[] = [];
  for (const link of scheme.links) {
    const a = anchors.get(endKey(link.a.kind, link.a.ref, link.a.side, link.a.port));
    const b = anchors.get(endKey(link.b.kind, link.b.ref, link.b.side, link.b.port));
    if (!a || !b) continue;
    const mx = (a.x + b.x) / 2;
    linkPaths.push(
      `<path d="M ${a.x} ${a.y} C ${mx} ${a.y}, ${mx} ${b.y}, ${b.x} ${b.y}" fill="none" stroke="#90caf9" stroke-width="2" opacity="0.85"/>`,
    );
  }

  const barSvg = bars
    .map(({ end, x, y, w, h, vertical }) => {
      const label = escape(end.name || end.other.title || "Кабель");
      const fibers = end.fibers
        .map((fiber, i) => {
          const t = (i + 0.5) / Math.max(end.fibers.length, 1);
          const fx = vertical ? x + w / 2 : x + t * w;
          const fy = vertical ? y + t * h : y + h / 2;
          const color = fiberColor(fiber.color);
          return `<circle data-fiber="${fiber.id}" data-side="${end.side}" cx="${fx}" cy="${fy}" r="5" fill="${color.hex}" stroke="#111" stroke-width="1"><title>${escape(`ОВ ${fiber.number} · ${color.name}`)}</title></circle>`;
        })
        .join("");
      return `<g>
        <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="4" fill="#263238" stroke="#546e7a"/>
        <text x="${vertical ? x + w + 6 : x}" y="${vertical ? y + 12 : y - 6}" font-size="11" fill="#cfd8dc">${label} · ${end.fiberCount} ОВ</text>
        ${fibers}
      </g>`;
    })
    .join("");

  const gear = [
    ...scheme.crosses.map((c) => {
      const x = Number(c.x || 0);
      const y = Number(c.y || 0);
      return `<rect x="${x}" y="${y}" width="80" height="${20 + Number(c.ports || 0) * 16}" rx="3" fill="#37474f" stroke="#90a4ae"/><text x="${x + 4}" y="${y + 14}" font-size="11" fill="#eceff1">Кросс · ${Number(c.ports || 0)}</text>`;
    }),
    ...scheme.splitters.map((s) => {
      const x = Number(s.x || 0);
      const y = Number(s.y || 0);
      return `<rect x="${x}" y="${y}" width="70" height="${20 + Number(s.outputs || 1) * 14}" rx="3" fill="#455a64" stroke="#80cbc4"/><text x="${x + 4}" y="${y + 14}" font-size="11" fill="#e0f2f1">${escape(String(s.type || "делитель"))}</text>`;
    }),
    ...scheme.devices.map((d) => {
      const x = Number(d.x || 0);
      const y = Number(d.y || 0);
      const ports = Array.isArray(d.ports) ? d.ports.length : 0;
      return `<rect x="${x}" y="${y}" width="90" height="${24 + ports * 14}" rx="4" fill="#212121" stroke="#ffcc80"/><text x="${x + 4}" y="${y + 14}" font-size="11" fill="#ffe0b2">${escape(String(d.name || d.model || "OLT"))}</text>`;
    }),
    ...scheme.muxes.map((m) => {
      const x = Number(m.x || 0);
      const y = Number(m.y || 0);
      const n = Array.isArray(m.wavelengths) ? m.wavelengths.length : 0;
      return `<rect x="${x}" y="${y}" width="80" height="${24 + n * 14}" rx="4" fill="#4a148c" stroke="#ce93d8"/><text x="${x + 4}" y="${y + 14}" font-size="11" fill="#f3e5f5">CWDM ${n}</text>`;
    }),
  ].join("");

  host.innerHTML = `
    <div class="optical-scheme-toolbar">
      <strong>${escape(scheme.node.title || "Схема коммутации")}</strong>
      <span class="optical-zoom-controls">
        <button type="button" class="optical-zoom-out" aria-label="Отдалить">−</button>
        <button type="button" class="optical-zoom-in" aria-label="Приблизить">+</button>
        <button type="button" class="optical-zoom-reset" aria-label="Сбросить масштаб">1:1</button>
        <button type="button" class="optical-close">Закрыть</button>
      </span>
    </div>
    <div class="optical-scheme-scroll">
      <svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" role="img" aria-label="Схема коммутации">
        <rect width="${W}" height="${H}" fill="#102027"/>
        ${linkPaths.join("")}
        ${gear}
        ${barSvg}
      </svg>
    </div>
    <p class="optical-hint">Нажмите волокно — путь на карте. Жест/колесо — масштаб, перетаскивание — сдвиг.</p>
  `;

  const svg = host.querySelector<SVGSVGElement>("svg");
  const viewport = { x: 0, y: 0, w: W, h: H };
  const applyView = () => {
    if (!svg) return;
    svg.setAttribute("viewBox", `${viewport.x} ${viewport.y} ${viewport.w} ${viewport.h}`);
  };
  const zoomAt = (factor: number, cx: number, cy: number) => {
    const nextW = Math.min(W * 4, Math.max(W / 8, viewport.w * factor));
    const nextH = (nextW / viewport.w) * viewport.h;
    const kx = nextW / viewport.w;
    const ky = nextH / viewport.h;
    viewport.x = cx - (cx - viewport.x) * kx;
    viewport.y = cy - (cy - viewport.y) * ky;
    viewport.w = nextW;
    viewport.h = nextH;
    applyView();
  };
  const clientToScheme = (clientX: number, clientY: number) => {
    if (!svg) return { x: viewport.x + viewport.w / 2, y: viewport.y + viewport.h / 2 };
    const rect = svg.getBoundingClientRect();
    const sx = viewport.w / Math.max(rect.width, 1);
    const sy = viewport.h / Math.max(rect.height, 1);
    return {
      x: viewport.x + (clientX - rect.left) * sx,
      y: viewport.y + (clientY - rect.top) * sy,
    };
  };

  host.querySelector(".optical-zoom-in")?.addEventListener("click", () => {
    zoomAt(1 / 1.25, viewport.x + viewport.w / 2, viewport.y + viewport.h / 2);
  });
  host.querySelector(".optical-zoom-out")?.addEventListener("click", () => {
    zoomAt(1.25, viewport.x + viewport.w / 2, viewport.y + viewport.h / 2);
  });
  host.querySelector(".optical-zoom-reset")?.addEventListener("click", () => {
    viewport.x = 0;
    viewport.y = 0;
    viewport.w = W;
    viewport.h = H;
    applyView();
  });

  if (svg) {
    let pan: { sx: number; sy: number; vx: number; vy: number } | null = null;
    let moved = false;

    svg.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const p = clientToScheme(e.clientX, e.clientY);
        zoomAt(e.deltaY > 0 ? 1.15 : 1 / 1.15, p.x, p.y);
      },
      { passive: false },
    );

    svg.addEventListener("pointerdown", (e) => {
      if ((e.target as Element).closest("circle[data-fiber]")) return;
      svg.setPointerCapture(e.pointerId);
      pan = { sx: e.clientX, sy: e.clientY, vx: viewport.x, vy: viewport.y };
      moved = false;
    });
    svg.addEventListener("pointermove", (e) => {
      if (!pan) return;
      const rect = svg.getBoundingClientRect();
      const scaleX = viewport.w / Math.max(rect.width, 1);
      const scaleY = viewport.h / Math.max(rect.height, 1);
      const dx = (e.clientX - pan.sx) * scaleX;
      const dy = (e.clientY - pan.sy) * scaleY;
      if (Math.hypot(dx, dy) > 2) moved = true;
      viewport.x = pan.vx - dx;
      viewport.y = pan.vy - dy;
      applyView();
    });
    const endPan = () => {
      pan = null;
    };
    svg.addEventListener("pointerup", endPan);
    svg.addEventListener("pointercancel", endPan);

    host.querySelectorAll<SVGCircleElement>("circle[data-fiber]").forEach((el) => {
      el.style.cursor = "pointer";
      el.addEventListener("click", (e) => {
        if (moved) return;
        e.stopPropagation();
        const fiberId = el.dataset.fiber;
        const side = Number(el.dataset.side);
        if (fiberId && (side === 1 || side === 2)) onFiber(fiberId, side);
      });
    });
  }
}
