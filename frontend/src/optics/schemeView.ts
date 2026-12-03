import { buildSchemeSvgContent, escape } from "@optical-scheme";
import type { OpticalScheme } from "@optical-scheme";

export type OpticalSchemeOptions = {
  selectedFiberId?: string | null;
  selectedEndKey?: string | null;
  onFiber: (fiberId: string, side: number) => void;
  onEnd?: (key: string, title: string) => void;
};

export function renderOpticalScheme(
  host: HTMLElement,
  scheme: OpticalScheme,
  options: OpticalSchemeOptions,
): void {
  const { selectedFiberId, selectedEndKey, onFiber, onEnd } = options;
  const { W, H, markup } = buildSchemeSvgContent(scheme, {
    selectedFiberId,
    selectedEndKey,
  });

  const prevViewport = host.dataset.opticalViewport;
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
      <svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" role="img" aria-label="Схема коммутации">${markup}</svg>
    </div>
    <div class="optical-pick hidden" aria-live="polite"></div>
    <p class="optical-hint">Волокно на полосе или порт оборудования → На карте. Зелёный порт — занят. Жест/колесо — масштаб.</p>
  `;

  const svg = host.querySelector<SVGSVGElement>("svg");
  const viewport = { x: 0, y: 0, w: W, h: H };
  if (prevViewport) {
    try {
      const parsed = JSON.parse(prevViewport) as { x: number; y: number; w: number; h: number };
      if (
        Number.isFinite(parsed.x) &&
        Number.isFinite(parsed.y) &&
        Number.isFinite(parsed.w) &&
        Number.isFinite(parsed.h) &&
        parsed.w > 0 &&
        parsed.h > 0
      ) {
        Object.assign(viewport, parsed);
      }
    } catch {
      /* ignore */
    }
  }
  const persistView = () => {
    host.dataset.opticalViewport = JSON.stringify(viewport);
  };
  const applyView = () => {
    if (!svg) return;
    svg.setAttribute("viewBox", `${viewport.x} ${viewport.y} ${viewport.w} ${viewport.h}`);
    persistView();
  };
  applyView();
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
      const t = e.target as Element;
      if (t.closest("[data-fiber], [data-end], .optical-link")) return;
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

    host.querySelectorAll<SVGGElement>("[data-fiber]").forEach((el) => {
      el.style.cursor = "pointer";
      const activate = (e: Event) => {
        if (moved) return;
        e.stopPropagation();
        const fiberId = el.dataset.fiber;
        const side = Number(el.dataset.side);
        if (fiberId && (side === 1 || side === 2)) onFiber(fiberId, side);
      };
      el.addEventListener("click", activate);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate(e);
        }
      });
    });

    host.querySelectorAll<SVGGElement>("g[data-end]").forEach((el) => {
      el.style.cursor = "pointer";
      const activate = (e: Event) => {
        if (moved || !onEnd) return;
        e.stopPropagation();
        const key = el.dataset.end;
        const title = el.dataset.endTitle || key || "";
        if (key) onEnd(key, title);
      };
      el.addEventListener("click", activate);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate(e);
        }
      });
    });

    if (onEnd) {
      host.querySelectorAll<SVGPathElement>("path.optical-link").forEach((el) => {
        el.style.cursor = "pointer";
        el.addEventListener("click", (e) => {
          if (moved) return;
          e.stopPropagation();
          // Prefer non-fiber end (equipment/cross) when tracing from a patch.
          const a = el.dataset.linkA || "";
          const b = el.dataset.linkB || "";
          const key = a.startsWith("fiber:") ? b || a : a || b;
          if (key) onEnd(key, "Патчкорд");
        });
      });
    }
  }
}

export function setOpticalPickPanel(
  host: HTMLElement,
  content: {
    title: string;
    detail: string;
    hops?: number;
    loading?: boolean;
    error?: string;
    onShowMap?: () => void;
    onClear?: () => void;
  } | null,
): void {
  const panel = host.querySelector<HTMLDivElement>(".optical-pick");
  if (!panel) return;
  if (!content) {
    panel.classList.add("hidden");
    panel.innerHTML = "";
    return;
  }
  panel.classList.remove("hidden");
  const hopsText =
    content.loading
      ? "Строим путь…"
      : content.error
        ? escape(content.error)
        : content.hops != null
          ? `${content.hops} участок(ов)`
          : "";
  panel.innerHTML = `
    <div class="optical-pick-text">
      <strong>${escape(content.title)}</strong>
      <span>${escape(content.detail)}${hopsText ? ` · ${hopsText}` : ""}</span>
    </div>
    <div class="optical-pick-actions">
      ${
        content.onShowMap && !content.loading && !content.error
          ? `<button type="button" class="optical-show-map">На карте</button>`
          : ""
      }
      ${content.onClear ? `<button type="button" class="optical-pick-clear">Сбросить</button>` : ""}
    </div>
  `;
  panel.querySelector(".optical-show-map")?.addEventListener("click", () => content.onShowMap?.());
  panel.querySelector(".optical-pick-clear")?.addEventListener("click", () => content.onClear?.());
}
