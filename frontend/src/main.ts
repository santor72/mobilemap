import "./style.css";
import { clearAuth, loadAuth, saveAuth, authHeader, type BasicAuth } from "./auth";
import {
  createApi,
  ApiError,
  pointsInteractiveAtZoom,
  type Api,
  type AppConfig,
  type FeaturesResponse,
  type FiberTrace,
  type LayerRow,
  type MapFeature,
  type OpticalScheme,
} from "./api/client";
import { createMapProvider, type MapProvider, type Viewport } from "./map";
import { fiberArrivalLabel, fiberColor, fiberFromReach } from "@optical-scheme";
import { renderOpticalScheme, setOpticalPickPanel } from "./optics/schemeView";
import {
  loadLayerIds,
  loadLineTiles,
  loadMapId,
  loadViewport,
  saveLayerIds,
  saveLineTiles,
  saveMapId,
  saveViewport,
  type StoredLineTiles,
} from "./storage";

const loginEl = document.querySelector<HTMLDivElement>("#login")!;
const shellEl = document.querySelector<HTMLDivElement>("#shell")!;
const loginForm = document.querySelector<HTMLFormElement>("#login-form")!;
const loginError = document.querySelector<HTMLParagraphElement>("#login-error")!;
const mapSelectWrap = document.querySelector<HTMLDivElement>("#map-select-wrap")!;
const mapSelect = document.querySelector<HTMLSelectElement>("#map-select")!;
const layersList = document.querySelector<HTMLDivElement>("#layers-list")!;
const equipmentLayerEl = document.querySelector<HTMLDivElement>("#equipment-layer")!;
const lineTilesList = document.querySelector<HTMLDivElement>("#line-tiles-list")!;
const statusEl = document.querySelector<HTMLDivElement>("#status")!;
const cardEl = document.querySelector<HTMLElement>("#card")!;
const opticalEl = document.querySelector<HTMLDivElement>("#optical-scheme")!;
const fiberBannerEl = document.querySelector<HTMLDivElement>("#fiber-path-banner")!;
const mapContainer = document.querySelector<HTMLDivElement>("#map")!;

let api: Api;
let config: AppConfig;
let mapProvider: MapProvider;
let currentMapId: string | null = null;
let layers: LayerRow[] = [];
let selectedLayerIds: Set<string> = new Set();
let lineTilePrefs: StoredLineTiles = { network: true, poles: false };
let lineTileVersion: string | null = null;
let equipmentLayer = false;
let networkLayer = false;
let suspendedFiber: { trace: FiberTrace; featureId: string } | null = null;
let equipmentCache: { mapId: string; data: FeaturesResponse } | null = null;
let networkCache: { mapId: string; data: FeaturesResponse } | null = null;
let renderedFeatures: MapFeature[] = [];
let fetchAbort: AbortController | null = null;
let renderGeneration = 0;
let auth: BasicAuth;
/** Skip saving viewport while we programmatically position the map. */
let suppressViewportPersist = false;
/** Feature id of the open optical scheme (for reopen from fiber banner). */
let opticalFeatureId: string | null = null;
let opticalScheme: OpticalScheme | null = null;
let opticalPick:
  | {
      fiberId: string;
      side: number;
      number: number;
      colorName: string;
      cableTitle: string;
      arrival: string | null;
      fromEndKey: string | null;
      fromEndTitle: string | null;
      trace: FiberTrace | null;
      loading: boolean;
      error: string | null;
    }
  | null = null;
let fiberBannerFeatureId: string | null = null;
let fiberTraceRequest = 0;

function setStatus(text: string, warn = false): void {
  statusEl.textContent = text;
  statusEl.classList.toggle("warn", warn);
}

function showLogin(message?: string): void {
  shellEl.classList.add("hidden");
  loginEl.classList.remove("hidden");
  loginError.hidden = !message;
  loginError.textContent = message ?? "";
}

function showShell(): void {
  loginEl.classList.add("hidden");
  shellEl.classList.remove("hidden");
}

function closeCard(): void {
  cardEl.classList.add("hidden");
  cardEl.innerHTML = "";
}

function showLinkCard(text: string): void {
  cardEl.innerHTML = `
    <button type="button" class="close" aria-label="Закрыть">×</button>
    <h2>Связь</h2>
    <p>${escapeHtml(text)}</p>
  `;
  cardEl.querySelector(".close")?.addEventListener("click", closeCard);
  cardEl.classList.remove("hidden");
}

function overlayActive(): boolean {
  return equipmentLayer || networkLayer;
}

function closeOpticalScheme(): void {
  opticalEl.classList.add("hidden");
  opticalEl.innerHTML = "";
  opticalFeatureId = null;
  opticalScheme = null;
  opticalPick = null;
  delete opticalEl.dataset.opticalViewport;
}

function suspendFiberOverlay(): void {
  if (
    fiberBannerFeatureId &&
    opticalPick?.trace &&
    !fiberBannerEl.classList.contains("hidden")
  ) {
    suspendedFiber = { trace: opticalPick.trace, featureId: fiberBannerFeatureId };
  } else {
    suspendedFiber = null;
  }
  mapProvider.setFiberPath(null);
  fiberBannerEl.classList.add("hidden");
}

function resumeFiberOverlay(): void {
  const saved = suspendedFiber;
  suspendedFiber = null;
  if (!saved) return;
  showFiberBanner(saved.trace, saved.featureId, false);
}

function clearFiberPath(): void {
  fiberBannerEl.classList.add("hidden");
  fiberBannerEl.innerHTML = "";
  fiberBannerFeatureId = null;
  mapProvider?.setFiberPath(null);
}

function showFiberBanner(trace: FiberTrace, featureId: string, fit = true): void {
  fiberBannerFeatureId = featureId;
  mapProvider.setFiberPath(trace.shapes, fit);
  const hops = trace.hops.length;
  fiberBannerEl.innerHTML = `
    <span><b>Путь волокна</b> · ${hops} участок(ов)</span>
    <span class="fiber-path-actions">
      <button type="button" class="fiber-reopen-scheme">Схема</button>
      <button type="button" class="fiber-hide">Скрыть</button>
    </span>
  `;
  fiberBannerEl.classList.remove("hidden");
  fiberBannerEl.querySelector(".fiber-hide")?.addEventListener("click", () => {
    clearFiberPath();
  });
  fiberBannerEl.querySelector(".fiber-reopen-scheme")?.addEventListener("click", () => {
    const id = fiberBannerFeatureId;
    if (id) void openOpticalScheme(id);
  });
}

function findFiberMeta(
  scheme: OpticalScheme,
  fiberId: string,
  side: number,
): { number: number; colorName: string; cableTitle: string } | null {
  for (const end of scheme.ends) {
    if (end.side !== side) continue;
    const fiber = end.fibers.find((f) => f.id === fiberId);
    if (!fiber) continue;
    return {
      number: fiber.number,
      colorName: fiberColor(fiber.color).name,
      cableTitle: end.name || end.other.title || "Кабель",
    };
  }
  return null;
}

function mountOpticalScheme(): void {
  if (!opticalScheme || !opticalFeatureId) return;
  renderOpticalScheme(opticalEl, opticalScheme, {
    selectedFiberId: opticalPick?.fiberId ?? null,
    selectedEndKey: opticalPick?.fromEndKey ?? null,
    onFiber: (fiberId, side) => {
      void pickFiber(fiberId, side);
    },
    onEnd: (key, title) => {
      pickFromEnd(key, title);
    },
  });
  opticalEl.querySelector(".optical-close")?.addEventListener("click", () => {
    closeOpticalScheme();
  });
  refreshOpticalPickPanel();
  opticalEl.classList.remove("hidden");
}

function refreshOpticalPickPanel(): void {
  if (!opticalPick) {
    setOpticalPickPanel(opticalEl, null);
    return;
  }
  const bits = [opticalPick.cableTitle];
  if (opticalPick.arrival) bits.push(`→ ${opticalPick.arrival}`);
  if (opticalPick.fromEndTitle) bits.push(`от: ${opticalPick.fromEndTitle}`);
  setOpticalPickPanel(opticalEl, {
    title: `Волокно ${opticalPick.number} · ${opticalPick.colorName}`,
    detail: bits.join(" · "),
    hops: opticalPick.trace?.hops.length,
    loading: opticalPick.loading,
    error: opticalPick.error ?? undefined,
    onShowMap: opticalPick.trace
      ? () => {
          const featureId = opticalFeatureId;
          const trace = opticalPick?.trace;
          if (!featureId || !trace) return;
          closeOpticalScheme();
          closeCard();
          showFiberBanner(trace, featureId);
        }
      : undefined,
    onClear: () => {
      opticalPick = null;
      mountOpticalScheme();
    },
  });
}

function pickFromEnd(key: string, title: string): void {
  if (!opticalScheme) return;
  if (key.startsWith("fiber:")) {
    const parts = key.split(":");
    const fiberId = parts[1];
    const side = Number(parts[2]);
    if (fiberId && (side === 1 || side === 2)) void pickFiber(fiberId, side, key, title);
    return;
  }
  const hit = fiberFromReach(opticalScheme, [key]);
  if (!hit) {
    fiberTraceRequest += 1;
    opticalPick = null;
    mountOpticalScheme();
    setOpticalPickPanel(opticalEl, {
      title: title || "Порт",
      detail: "Нет волокна за этим портом (или LC–LC: выберите одно ОВ)",
      error: "Нет волокна",
      onClear: () => {
        opticalPick = null;
        setOpticalPickPanel(opticalEl, null);
        mountOpticalScheme();
      },
    });
    return;
  }
  void pickFiber(hit.fiberId, hit.side, key, title);
}

async function pickFiber(
  fiberId: string,
  side: number,
  fromEndKey: string | null = null,
  fromEndTitle: string | null = null,
): Promise<void> {
  if (!opticalScheme || !opticalFeatureId) return;
  const meta = findFiberMeta(opticalScheme, fiberId, side);
  if (!meta) return;
  const request = ++fiberTraceRequest;
  opticalPick = {
    fiberId,
    side,
    number: meta.number,
    colorName: meta.colorName,
    cableTitle: meta.cableTitle,
    arrival: fiberArrivalLabel(opticalScheme, fiberId, side),
    fromEndKey,
    fromEndTitle,
    trace: null,
    loading: true,
    error: null,
  };
  mountOpticalScheme();
  try {
    const trace = await api.traceFiber(fiberId, side);
    if (request !== fiberTraceRequest) return;
    opticalPick = { ...opticalPick, trace, loading: false, error: null };
    refreshOpticalPickPanel();
  } catch (err) {
    if (request !== fiberTraceRequest) return;
    opticalPick = {
      ...opticalPick,
      trace: null,
      loading: false,
      error: err instanceof Error ? err.message : "Ошибка трассировки",
    };
    refreshOpticalPickPanel();
    setStatus(opticalPick.error ?? "Ошибка трассировки", true);
  }
}

async function openOpticalScheme(featureId: string): Promise<void> {
  try {
    const scheme = await api.getOpticalScheme(featureId);
    closeCard();
    opticalFeatureId = featureId;
    opticalScheme = scheme;
    opticalPick = null;
    delete opticalEl.dataset.opticalViewport;
    mountOpticalScheme();
  } catch (err) {
    setStatus(err instanceof Error ? err.message : "Ошибка схемы", true);
  }
}

function networkLinksFor(nodeId: string): string[] {
  const out: string[] = [];
  for (const feature of renderedFeatures) {
    if (feature.properties.overlay !== "network" || feature.geometry.type !== "LineString") {
      continue;
    }
    const parts = String(feature.id).split(":");
    if (parts[0] !== "link" || parts.length !== 3) continue;
    if (parts[1] !== nodeId && parts[2] !== nodeId) continue;
    const hint = feature.properties.hint?.trim();
    if (hint) out.push(hint);
  }
  return out;
}

async function openCard(featureId: string): Promise<void> {
  try {
    const detail = await api.getFeature(featureId);
    const devices = (detail.devices ?? []).filter((name) => name.trim());
    const deviceList = devices.length
      ? `<ul class="card-devices">${devices.map((name) => `<li>${escapeHtml(name)}</li>`).join("")}</ul>`
      : "";
    const links = networkLinksFor(featureId);
    const linkBlock = links.length
      ? `<h3>Связи</h3><p>${escapeHtml(links.join("\n\n"))}</p>`
      : "";
    cardEl.innerHTML = `
      <button type="button" class="close" aria-label="Закрыть">×</button>
      <h2>${escapeHtml(detail.title || detail.id)}</h2>
      ${deviceList}
      ${linkBlock}
      <p>${escapeHtml(detail.layer_name || "")}${detail.number != null ? ` · №${detail.number}` : ""}</p>
      <p>${escapeHtml(detail.description || "Нет описания")}</p>
      ${detail.optical ? `<button type="button" class="optical-open">Схема коммутации</button>` : ""}
    `;
    cardEl.querySelector(".close")?.addEventListener("click", closeCard);
    cardEl.querySelector(".optical-open")?.addEventListener("click", () => {
      void openOpticalScheme(featureId);
    });
    cardEl.classList.remove("hidden");
  } catch (err) {
    setStatus(err instanceof Error ? err.message : "Ошибка карточки", true);
  }
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function boundsAround(
  lon: number,
  lat: number,
  radiusKm: number,
): { xmin: number; ymin: number; xmax: number; ymax: number } {
  const latDelta = radiusKm / 111.32;
  const lonDelta = radiusKm / (111.32 * Math.max(0.01, Math.cos((lat * Math.PI) / 180)));
  return {
    xmin: lon - lonDelta,
    ymin: lat - latDelta,
    xmax: lon + lonDelta,
    ymax: lat + latDelta,
  };
}

function getCurrentPosition(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Geolocation is not available"));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: false,
      timeout: 2000,
      maximumAge: 300_000,
    });
  });
}

async function applyInitialView(mapId: string): Promise<void> {
  const saved = loadViewport(mapId);
  suppressViewportPersist = true;
  try {
    if (saved) {
      mapProvider.setViewport(saved);
      return;
    }

    try {
      const pos = await getCurrentPosition();
      const radiusKm = config.initial_radius_km || 20;
      mapProvider.setBounds(
        boundsAround(pos.coords.longitude, pos.coords.latitude, radiusKm),
      );
      const viewport = mapProvider.getViewport();
      saveViewport(mapId, viewport);
      return;
    } catch {
      setStatus("Геолокация недоступна, показываем границы карты", true);
    }

    try {
      const bounds = await api.getBounds(mapId);
      mapProvider.setBounds(bounds);
      saveViewport(mapId, mapProvider.getViewport());
    } catch (err) {
      if (err instanceof ApiError && err.code === "MAP_EMPTY") {
        setStatus("Карта пуста", true);
      } else {
        throw err;
      }
    }
  } finally {
    // Allow map actionend from setBounds/setViewport to settle first.
    window.setTimeout(() => {
      suppressViewportPersist = false;
    }, 400);
  }
}

function renderLayers(): void {
  layersList.innerHTML = "";
  for (const layer of layers) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = layer.id;
    input.checked = selectedLayerIds.has(layer.id);
    input.addEventListener("change", () => {
      if (input.checked) selectedLayerIds.add(layer.id);
      else selectedLayerIds.delete(layer.id);
      if (currentMapId) saveLayerIds(currentMapId, [...selectedLayerIds]);
      void refreshFeatures();
    });
    label.append(input, document.createTextNode(` ${layer.name}`));
    layersList.append(label);
  }
  lockGisLayers(overlayActive());
}

function renderOverlayToggles(): void {
  equipmentLayerEl.innerHTML = "";
  const items: { label: string; get: () => boolean; set: (on: boolean) => void }[] = [
    {
      label: "Оборудование",
      get: () => equipmentLayer,
      set: (on) => {
        equipmentLayer = on;
        if (!on) equipmentCache = null;
      },
    },
    {
      label: "Сеть",
      get: () => networkLayer,
      set: (on) => {
        networkLayer = on;
        if (!on) networkCache = null;
      },
    },
  ];
  for (const item of items) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = item.get();
    input.addEventListener("change", () => {
      const turnedOn = input.checked;
      item.set(turnedOn);
      lockGisLayers(overlayActive());
      if (turnedOn) {
        closeCard();
        suspendFiberOverlay();
      }
      applyLineTilesToMap();
      void refreshFeatures().then(() => {
        if (!overlayActive()) resumeFiberOverlay();
      });
    });
    label.append(input, document.createTextNode(` ${item.label}`));
    equipmentLayerEl.append(label);
  }
}

function lockGisLayers(locked: boolean): void {
  for (const input of layersList.querySelectorAll<HTMLInputElement>("input")) {
    input.disabled = locked;
  }
  for (const input of lineTilesList.querySelectorAll<HTMLInputElement>("input")) {
    input.disabled = locked;
  }
}

function isRasterLines(): boolean {
  return config.line_render === "raster";
}

function applyLineTilesToMap(): void {
  if (overlayActive()) {
    mapProvider.setLineTiles(null);
    return;
  }
  if (!isRasterLines() || !currentMapId || !lineTileVersion) {
    mapProvider.setLineTiles(null);
    return;
  }
  mapProvider.setLineTiles({
    mapId: currentMapId,
    version: lineTileVersion,
    networkVisible: lineTilePrefs.network,
    polesVisible: lineTilePrefs.poles,
  });
}

function renderLineTileControls(): void {
  lineTilesList.innerHTML = "";
  if (!isRasterLines()) {
    lineTilesList.classList.add("hidden");
    return;
  }
  lineTilesList.classList.remove("hidden");
  const items: { key: keyof StoredLineTiles; label: string }[] = [
    { key: "network", label: "Сеть (линии)" },
    { key: "poles", label: "Линии столбов" },
  ];
  for (const item of items) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = lineTilePrefs[item.key];
    input.addEventListener("change", () => {
      lineTilePrefs = { ...lineTilePrefs, [item.key]: input.checked };
      if (currentMapId) saveLineTiles(currentMapId, lineTilePrefs);
      applyLineTilesToMap();
    });
    label.append(input, document.createTextNode(` ${item.label}`));
    lineTilesList.append(label);
  }
  lockGisLayers(overlayActive());
  if (!lineTileVersion) {
    const hint = document.createElement("p");
    hint.className = "line-tiles-hint";
    hint.textContent = "Тайлы ещё не сгенерированы (--tiles-only)";
    lineTilesList.append(hint);
  }
}

function polesLayerNames(): Set<string> {
  const names = config.line_tile_poles_layer_names ?? [];
  return new Set(names.map((name) => name.trim()).filter(Boolean));
}

function defaultSelectedLayerIds(rows: LayerRow[]): Set<string> {
  const off = polesLayerNames();
  return new Set(rows.filter((row) => !off.has(row.name)).map((row) => row.id));
}

async function loadLayersForMap(mapId: string): Promise<void> {
  const { rows } = await api.listLayers(mapId);
  layers = rows;
  const saved = loadLayerIds(mapId);
  if (saved && saved.length) {
    const known = new Set(rows.map((r) => r.id));
    selectedLayerIds = new Set(saved.filter((id) => known.has(id)));
    if (selectedLayerIds.size === 0) {
      selectedLayerIds = defaultSelectedLayerIds(rows);
    }
  } else {
    selectedLayerIds = defaultSelectedLayerIds(rows);
  }
  lineTilePrefs = loadLineTiles(mapId);
  renderLayers();
  renderLineTileControls();
}

async function selectMap(mapId: string): Promise<void> {
  currentMapId = mapId;
  saveMapId(mapId);
  closeCard();
  await loadLayersForMap(mapId);
  if (isRasterLines()) {
    try {
      const meta = await api.getTilesMeta(mapId);
      lineTileVersion = meta.lines_tile_version;
    } catch {
      lineTileVersion = null;
    }
  } else {
    lineTileVersion = null;
  }
  renderLineTileControls();
  applyLineTilesToMap();
  await applyInitialView(mapId);
  await refreshFeatures();
}

async function loadEquipment(mapId: string, signal: AbortSignal): Promise<FeaturesResponse> {
  const cached = equipmentCache?.mapId === mapId ? equipmentCache.data : null;
  if (cached) return cached;
  const data = await api.getActiveEquipment(mapId, signal);
  if (data.meta?.ready !== false) equipmentCache = { mapId, data };
  return data;
}

async function loadNetwork(mapId: string, signal: AbortSignal): Promise<FeaturesResponse> {
  const cached = networkCache?.mapId === mapId ? networkCache.data : null;
  if (cached) return cached;
  const data = await api.getNetworkTopology(mapId, signal);
  if (data.meta?.ready !== false) networkCache = { mapId, data };
  return data;
}

function mergeOverlayFeatures(
  equipment: FeaturesResponse | null,
  network: FeaturesResponse | null,
): FeaturesResponse {
  const features: MapFeature[] = [];
  // Both on → network owns icons; equipment contributes cables only.
  const hideEquipmentPoints = Boolean(equipment && network);
  if (equipment) {
    for (const feature of equipment.features) {
      if (hideEquipmentPoints && feature.geometry.type === "Point") continue;
      features.push(feature);
    }
  }
  if (network) {
    features.push(...network.features);
  }
  return { type: "FeatureCollection", features, truncated: false, thinned: false };
}

function overlayStatus(
  equipment: FeaturesResponse | null,
  network: FeaturesResponse | null,
): { text: string; warn: boolean } {
  const parts: string[] = [];
  let warn = false;
  if (equipment) {
    if (equipment.meta?.ready === false) {
      parts.push("оборудование ещё не посчитано");
      warn = true;
    } else {
      const v1 = Number(equipment.meta?.v1_lines ?? 0);
      const v2 = Number(equipment.meta?.v2_lines ?? 0);
      parts.push(v1 || v2 ? `V1 ${v1} · V2 ${v2}` : "нет кабелей");
    }
  }
  if (network) {
    if (network.meta?.ready === false) {
      parts.push("сеть ещё не посчитана");
      warn = true;
    } else {
      const links = Number(network.meta?.link_count ?? 0);
      parts.push(links ? `связи ${links}` : "нет связей");
    }
  }
  return { text: parts.join(" · "), warn };
}

function renderOptions(generation: number, interactive: boolean) {
  return {
    interactivePoints: interactive,
    onPointClick: (id: string) => void openCard(id),
    onLineClick: (id: string) => {
      const feature = renderedFeatures.find((item) => String(item.id) === id);
      const hint = feature?.properties.hint?.trim();
      if (hint) showLinkCard(hint);
    },
    generation,
    authHeader: authHeader(auth),
  };
}

async function refreshFeatures(): Promise<void> {
  if (!currentMapId) return;
  fetchAbort?.abort();
  const controller = new AbortController();
  fetchAbort = controller;
  mapProvider.cancelRender();
  const generation = ++renderGeneration;

  const viewport: Viewport = mapProvider.getViewport();
  if (!suppressViewportPersist) {
    saveViewport(currentMapId, viewport);
  }
  const bbox = viewport.bbox.join(",");
  const layerParam =
    selectedLayerIds.size === layers.length ? null : [...selectedLayerIds];

  setStatus("Загрузка…");
  if (overlayActive()) {
    try {
      const mapId = currentMapId;
      const [equipmentData, networkData] = await Promise.all([
        equipmentLayer ? loadEquipment(mapId, controller.signal) : Promise.resolve(null),
        networkLayer ? loadNetwork(mapId, controller.signal) : Promise.resolve(null),
      ]);
      if (controller.signal.aborted || generation !== renderGeneration) return;
      const data = mergeOverlayFeatures(equipmentData, networkData);
      renderedFeatures = data.features;
      await mapProvider.renderFeatures(data, renderOptions(generation, true));
      if (generation !== renderGeneration) return;
      const status = overlayStatus(equipmentData, networkData);
      setStatus(status.text, status.warn);
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      if (err instanceof ApiError && err.status === 401) {
        clearAuth();
        showLogin("Сессия истекла");
        return;
      }
      setStatus(err instanceof Error ? err.message : "Ошибка загрузки", true);
    }
    return;
  }
  try {
    const data = await api.getFeatures(
      currentMapId,
      bbox,
      viewport.zoom,
      layerParam,
      controller.signal,
    );
    if (controller.signal.aborted || generation !== renderGeneration) return;

    // Allowlisted overview points are clickable; full set after detail / second threshold.
    const interactive = pointsInteractiveAtZoom(config, viewport.zoom);
    renderedFeatures = data.features;
    await mapProvider.renderFeatures(data, renderOptions(generation, interactive));

    if (generation !== renderGeneration) return;
    const incomplete = data.truncated || data.thinned;
    const linePart = isRasterLines()
      ? lineTileVersion
        ? `тайлы ${lineTilePrefs.network || lineTilePrefs.poles ? "вкл" : "выкл"}`
        : "тайлы нет"
      : `${data.meta?.line_count ?? "?"} линий`;
    if (incomplete) {
      setStatus("Данные неполные (обрезка/прореживание)", true);
    } else {
      setStatus(`${data.meta?.point_count ?? "?"} точек · ${linePart}`);
    }
  } catch (err) {
    if ((err as Error).name === "AbortError") return;
    if (err instanceof ApiError && err.status === 401) {
      clearAuth();
      showLogin("Сессия истекла");
      return;
    }
    setStatus(err instanceof Error ? err.message : "Ошибка загрузки", true);
  }
}

async function bootstrap(session: BasicAuth): Promise<void> {
  auth = session;
  api = createApi(auth);
  config = await api.getConfig();
  if (!config.yandex_maps_api_key) {
    throw new Error("YANDEX_MAPS_API_KEY не задан");
  }

  mapProvider = createMapProvider(config.map_provider || "yandex21");
  await mapProvider.init(mapContainer, config);
  mapProvider.onViewportSettled(() => {
    void refreshFeatures();
  });

  const { rows: maps } = await api.listMaps();
  if (!maps.length) throw new Error("Нет доступных карт");

  const saved = loadMapId();
  const initial = maps.find((m) => m.id === saved)?.id ?? maps[0].id;

  if (maps.length > 1) {
    mapSelectWrap.classList.remove("hidden");
    mapSelect.innerHTML = "";
    for (const m of maps) {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.name;
      if (m.id === initial) opt.selected = true;
      mapSelect.append(opt);
    }
    mapSelect.onchange = () => {
      void selectMap(mapSelect.value);
    };
  } else {
    mapSelectWrap.classList.add("hidden");
  }

  showShell();
  renderOverlayToggles();
  await selectMap(initial);
}

loginForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const username = (
    document.querySelector<HTMLInputElement>("#login-user")?.value ?? ""
  ).trim();
  const password = document.querySelector<HTMLInputElement>("#login-pass")?.value ?? "";
  const next = { username, password };
  saveAuth(next);
  loginError.hidden = true;
  void bootstrap(next).catch((err) => {
    clearAuth();
    showLogin(err instanceof Error ? err.message : "Ошибка входа");
  });
});

const existing = loadAuth();
if (existing) {
  void bootstrap(existing).catch((err) => {
    clearAuth();
    showLogin(err instanceof Error ? err.message : "Ошибка входа");
  });
} else {
  showLogin();
}
