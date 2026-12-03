// Editors for one parameter value, chosen from the parameter's JSON schema and widget hint.
import { useEffect, useState } from "react";
import type { FieldInfo } from "../lib/schema";
import { checkNumber } from "../lib/schema";
import type { JsonSchema } from "../engine/types";

interface Props {
  field: FieldInfo;
  value: unknown;
  onChange: (v: unknown) => void;
  params: Record<string, unknown>; // effective parameters (for vector/matrix sizes)
  id?: string;
  invalid?: boolean;
}

export function NumberInput({ schema, value, onChange, id, invalid, width }: { schema: JsonSchema; value: number | null | undefined; onChange: (v: number) => void; id?: string; invalid?: boolean; width?: number }) {
  const [text, setText] = useState(value === null || value === undefined ? "" : String(value));
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setText(value === null || value === undefined ? "" : String(value)); setErr(null); }, [value]);
  const commit = () => {
    if (text.trim() === "" && value !== null && value !== undefined) { setText(String(value)); return; }
    const v = Number(text.replace(",", ".").replace("−", "-"));
    const e = checkNumber(schema, v);
    setErr(e);
    if (!e && v !== value) onChange(v);
  };
  const step = schema.type === "integer" ? 1 : "any";
  return (
    <>
      <input id={id} type="number" step={step} min={schema.minimum} max={schema.maximum} value={text} className={err || invalid ? "invalid" : ""}
        style={width ? { width } : undefined} aria-invalid={!!(err || invalid)} title={err ?? undefined}
        onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => { if (e.key === "Enter") commit(); }} />
      {err && <span className="sr-only" role="alert">{err}</span>}
    </>
  );
}

function size(params: Record<string, unknown>, dim: string): number {
  if (dim === "alleles") return Number(params.alleles ?? (Array.isArray(params.p0) ? params.p0.length : 2));
  if (dim === "demes") return Number(params.demes ?? 1);
  return 1;
}

const alleleName = (i: number) => `A${i + 1}`;
const demeName = (i: number) => `deme ${i + 1}`;
const dimName = (dim: string, i: number) => (dim === "alleles" ? alleleName(i) : demeName(i));

export function ValueInput({ field, value, onChange, params, id, invalid }: Props) {
  const s = field.schema;
  const w = field.widget ?? "";
  if (w.startsWith("vector:")) {
    const n = size(params, w.split(":")[1]);
    const arr = Array.isArray(value) ? (value as number[]) : [];
    const cur = Array.from({ length: n }, (_, i) => arr[i] ?? (i === 0 ? 1 : 0));
    const sum = cur.reduce((a, b) => a + b, 0);
    return (
      <div>
        <div className="vec">
          {cur.map((x, i) => (
            <label key={i}>{dimName(w.split(":")[1], i)}
              <NumberInput schema={{ type: "number", minimum: 0, maximum: 1 }} value={x} invalid={invalid}
                onChange={(v) => onChange(cur.map((y, j) => (j === i ? v : y)))} />
            </label>
          ))}
        </div>
        <div className="row" style={{ marginTop: 3 }}>
          <span className="faint" style={Math.abs(sum - 1) > 1e-9 ? { color: "var(--error)" } : undefined}>Sum = {Number(sum.toPrecision(6))}</span>
          {arr.length !== n || Math.abs(sum - 1) > 1e-9 ? (
            <button className="btn small" type="button" onClick={() => onChange(sum > 0 ? cur.map((x) => x / sum) : cur.map(() => 1 / n))}>Normalise</button>
          ) : null}
        </div>
      </div>
    );
  }
  if (w.startsWith("matrix:")) {
    const [, rd, cd] = w.split(":");
    const R = size(params, rd), C = size(params, cd);
    const enabled = Array.isArray(value);
    const make = (): number[][] => {
      if (w === "matrix:demes:alleles") return Array.from({ length: R }, () => [...((params.p0 as number[]) ?? Array(C).fill(1 / C))].slice(0, C));
      if (w === "matrix:alleles:alleles") return Array.from({ length: R }, () => Array(C).fill(1));
      return Array.from({ length: R }, (_, i) => Array.from({ length: C }, (_, j) => (i === j ? 1 : 0)));
    };
    const m = enabled ? (value as number[][]) : null;
    const shapeOk = !m || (m.length === R && m.every((r) => r.length === C));
    return (
      <div>
        <label><input type="checkbox" checked={enabled} onChange={(e) => onChange(e.target.checked ? make() : null)} />
          {enabled ? "Specified" : field.nullable ? "Not used (default rule applies)" : "Specify"}</label>
        {m && !shapeOk && (
          <div className="notice warn" style={{ marginTop: 4 }}>The matrix is {m.length}×{m[0]?.length ?? 0} but must be {R}×{C}.
            <button className="btn small" style={{ marginLeft: 6 }} type="button" onClick={() => onChange(make())}>Reset to {R}×{C}</button></div>
        )}
        {m && shapeOk && (
          <div style={{ overflowX: "auto", marginTop: 4 }}>
            <table className="matrix">
              <thead><tr><th />{Array.from({ length: C }, (_, j) => <th key={j}>{dimName(cd, j)}</th>)}</tr></thead>
              <tbody>
                {m.map((row, i) => (
                  <tr key={i}><th>{dimName(rd, i)}</th>
                    {row.map((x, j) => (
                      <td key={j}><NumberInput schema={{ type: "number", minimum: w === "matrix:alleles:alleles" ? undefined : 0 }} value={x}
                        onChange={(v) => onChange(m.map((r, a) => r.map((y, b) => {
                          if (a === i && b === j) return v;
                          if (w === "matrix:alleles:alleles" && a === j && b === i) return v; // keep symmetric
                          return y;
                        })))} /></td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {w === "matrix:alleles:alleles" && <div className="faint">Symmetric: editing w_ij also sets w_ji.</div>}
            {w === "matrix:demes:demes" && <div className="faint">Row i = where offspring born in deme i go; each row must sum to 1.</div>}
          </div>
        )}
      </div>
    );
  }
  if (w === "schedule") {
    const list = (Array.isArray(value) ? value : []) as { generation: number; N: number }[];
    const item = s.items?.properties ?? {};
    return (
      <div className="stack" style={{ gap: 3 }}>
        {list.length === 0 && <span className="faint">No size changes.</span>}
        {list.map((c, i) => (
          <div className="row" key={i} style={{ flexWrap: "nowrap" }}>
            <span className="faint">from gen.</span>
            <NumberInput schema={item.generation ?? { type: "integer", minimum: 1 }} value={c.generation} width={72}
              onChange={(v) => onChange(list.map((x, j) => (j === i ? { ...x, generation: v } : x)))} />
            <span className="faint">N =</span>
            <NumberInput schema={item.N ?? { type: "integer", minimum: 1 }} value={c.N} width={80}
              onChange={(v) => onChange(list.map((x, j) => (j === i ? { ...x, N: v } : x)))} />
            <button className="tool" type="button" aria-label="Remove size change" onClick={() => onChange(list.filter((_, j) => j !== i))}>✕</button>
          </div>
        ))}
        <div><button className="btn small" type="button" onClick={() => {
          const last = list[list.length - 1];
          onChange([...list, { generation: (last?.generation ?? 0) + 10, N: Number(params.N ?? 100) }]);
        }}>Add size change</button></div>
      </div>
    );
  }
  if (s.enum) {
    return (
      <select id={id} value={String(value)} className={invalid ? "invalid" : ""}
        onChange={(e) => onChange(s.enum!.find((x) => String(x) === e.target.value))}>
        {s.enum.map((x) => <option key={String(x)} value={String(x)}>{String(x).replaceAll("_", " ")}</option>)}
      </select>
    );
  }
  if (s.type === "boolean") {
    return <label><input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} />{value ? "on" : "off"}</label>;
  }
  if (s.type === "number" || s.type === "integer") {
    if (field.nullable) {
      const on = value !== null && value !== undefined;
      return (
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <input type="checkbox" aria-label={`Use ${field.title}`} checked={on}
            onChange={(e) => onChange(e.target.checked ? (s.minimum ?? s.exclusiveMinimum ?? 0) + (s.type === "integer" ? Math.max(1, Number(params.N ?? 10) >> 3) : 0.1) : null)} />
          {on ? <NumberInput id={id} schema={s} value={value as number} onChange={onChange} invalid={invalid} /> : <span className="faint">not used</span>}
        </div>
      );
    }
    return <NumberInput id={id} schema={s} value={value as number} onChange={onChange} invalid={invalid} />;
  }
  return <input id={id} value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} />;
}
