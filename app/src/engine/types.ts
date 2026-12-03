// Types mirroring the Python engine's JSON (evolab.api).

export interface JsonSchema {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  exclusiveMaximum?: number;
  enum?: unknown[];
  anyOf?: JsonSchema[];
  items?: JsonSchema;
  $ref?: string;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  $defs?: Record<string, JsonSchema>;
  group?: string;
  live?: boolean;
  symbol?: string;
  unit?: string;
  widget?: string;
  advanced?: boolean;
}

export interface ObservableMeta {
  id: string;
  label: string;
  unit: string;
  dims: string[];
  kind: "series" | "snapshot";
  category: string;
  description: string;
  symbol: string;
}

export interface ModelInfo {
  id: string;
  version: string;
  name: string;
  summary: string;
  category: string;
  individual_based: boolean;
  parameters: JsonSchema;
  observables: ObservableMeta[];
  assumptions: string[];
  equations: { label: string; text: string }[];
  references: string[];
  default_plots: string[];
  live_parameters: string[];
}

export interface Group {
  id: string;
  label: string;
  role: "control" | "experimental";
  overrides: Record<string, unknown>;
}

export interface Intervention {
  generation: number;
  parameter: string;
  value: unknown;
  group: string | null;
  note: string;
}

export interface Guide {
  objective: string;
  question: string;
  initial_conditions: string;
  independent_variables: string[];
  dependent_variables: string[];
  assumptions: string[];
  expected: string;
  observations: string[];
  level: "secondary" | "undergraduate" | "advanced";
  suggested_plots: string[];
}

export interface Protocol {
  format: "evolab-protocol";
  format_version: 1;
  title: string;
  description: string;
  library_id?: string | null;
  model: { id: string; version: string };
  parameters: Record<string, unknown>;
  groups: Group[];
  replicates: number;
  generations: number;
  seed: number;
  interventions: Intervention[];
  snapshot_interval?: number | null;
  guide?: Guide | null;
}

export interface Provenance {
  software: string;
  engine_version: string;
  python: string;
  numpy: string;
  scipy: string;
  pydantic: string;
  platform: string;
  rng: string;
  created_utc: string;
}

export interface InitInfo {
  engine_version: string;
  provenance: Provenance;
  models: ModelInfo[];
  library: Protocol[];
}

export interface ArrayRef {
  shape: number[];
  offset: number;
  size: number;
}

export interface EventRec {
  group: string;
  generation: number;
  type: string;
  replicate?: number;
  text?: string;
  [k: string]: unknown;
}

export interface FrameHeader {
  generation: number;
  from: number;
  groups: {
    id: string;
    series: (ArrayRef & { obs: string })[];
    snapshots: (ArrayRef & { obs: string; replicate: number; generation: number })[];
  }[];
  events: EventRec[];
  done: boolean;
  engine_ms?: number; // time spent in the engine for this request
}

export interface RunMeta {
  protocol: Protocol;
  generations: number;
  groups: { id: string; label: string; role: string; dim_labels: Record<string, string[]> }[];
  snapshot_interval: number | null;
  live_interventions?: Intervention[];
  provenance?: Provenance;
}

export interface TheoryValue {
  id: string;
  label: string;
  value: number | string | null;
  formula: string;
  assumptions: string;
  reference: string;
  approximate: boolean;
  unit: string;
}

export interface TheorySeries extends ArrayRef {
  observable: string;
  label: string;
  kind: "deterministic" | "expectation" | "variance";
  exact: boolean;
  note: string;
  data: Float64Array;
}

export interface TheoryGroup {
  series: TheorySeries[];
  values: TheoryValue[];
  unavailable: string[];
}
