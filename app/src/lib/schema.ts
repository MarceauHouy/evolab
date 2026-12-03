import type { JsonSchema, ModelInfo } from "../engine/types";

export interface FieldInfo {
  name: string;
  schema: JsonSchema; // resolved (nullable unwrapped)
  nullable: boolean;
  title: string;
  help: string;
  group: string;
  live: boolean;
  symbol?: string;
  unit?: string;
  widget?: string;
  advanced: boolean;
  default: unknown;
}

export function resolveRef(root: JsonSchema, s: JsonSchema): JsonSchema {
  if (s.$ref) {
    const name = s.$ref.split("/").pop()!;
    return root.$defs?.[name] ?? s;
  }
  return s;
}

/** Flatten the model's Pydantic JSON schema into form fields. */
export function fields(model: ModelInfo): FieldInfo[] {
  const root = model.parameters;
  return Object.entries(root.properties ?? {}).map(([name, raw]) => {
    let s = raw;
    let nullable = false;
    if (raw.anyOf) {
      const nonNull = raw.anyOf.filter((x) => x.type !== "null");
      nullable = nonNull.length < raw.anyOf.length;
      s = { ...raw, ...nonNull[0], anyOf: undefined };
    }
    if (s.items) s = { ...s, items: resolveRef(root, s.items) };
    return {
      name, schema: s, nullable, title: raw.title ?? name, help: raw.description ?? "",
      group: raw.group ?? "General", live: !!raw.live, symbol: raw.symbol, unit: raw.unit,
      widget: raw.widget, advanced: !!raw.advanced, default: raw.default,
    };
  });
}

export function defaults(model: ModelInfo): Record<string, unknown> {
  return Object.fromEntries(fields(model).map((f) => [f.name, structuredClone(f.default)]));
}

/** Bounds description for a numeric field, e.g. "0 ≤ x ≤ 1". */
export function bounds(s: JsonSchema): string {
  const lo = s.minimum ?? s.exclusiveMinimum;
  const hi = s.maximum ?? s.exclusiveMaximum;
  const l = lo === undefined ? "" : `${lo} ${s.exclusiveMinimum !== undefined ? "<" : "≤"} `;
  const h = hi === undefined ? "" : ` ${s.exclusiveMaximum !== undefined ? "<" : "≤"} ${hi}`;
  return lo === undefined && hi === undefined ? "" : `${l}value${h}`;
}

export function checkNumber(s: JsonSchema, v: number): string | null {
  if (!Number.isFinite(v)) return "not a number";
  if (s.type === "integer" && !Number.isInteger(v)) return "must be a whole number";
  if (s.minimum !== undefined && v < s.minimum) return `must be ≥ ${s.minimum}`;
  if (s.maximum !== undefined && v > s.maximum) return `must be ≤ ${s.maximum}`;
  if (s.exclusiveMinimum !== undefined && v <= s.exclusiveMinimum) return `must be > ${s.exclusiveMinimum}`;
  if (s.exclusiveMaximum !== undefined && v >= s.exclusiveMaximum) return `must be < ${s.exclusiveMaximum}`;
  return null;
}
