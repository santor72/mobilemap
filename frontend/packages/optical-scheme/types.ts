/** Pure data contracts for the optical node scheme (no DOM, no API client). */

export type OpticalScheme = {
  node: { id: string; title: string; width: number; height: number; version: number };
  description?: string;
  ends: Array<{
    cableId: string;
    featureId: string | null;
    side: number;
    edge: number;
    order: number | null;
    offset: number | null;
    name: string;
    fiberCount: number;
    other: { id: string; title: string };
    fibers: Array<{
      id: string;
      number: number;
      module: number;
      color: number;
      position: number;
      label: string;
      leadsTo: { id: string; title: string };
      note: { text: string; between: string[] } | null;
    }>;
  }>;
  crosses: Array<Record<string, unknown>>;
  splitters: Array<Record<string, unknown>>;
  devices: Array<Record<string, unknown>>;
  muxes: Array<Record<string, unknown>>;
  links: Array<{
    id: string;
    a: { kind: string; ref: string | null; side: number; port: number };
    b: { kind: string; ref: string | null; side: number; port: number };
  }>;
};

export type FiberTrace = {
  at: string;
  hops: Array<{
    cableId: string;
    featureId: string | null;
    fiberId: string;
    number: number;
    color: number;
    from: string;
    to: string;
  }>;
  shapes: Array<{
    type: "Feature";
    properties?: { id?: string; kind?: string; schematic?: boolean; title?: string };
    geometry: { type: string; coordinates: number[] | number[][] };
  }>;
  nodes: Record<string, { id: string; title: string }>;
};
