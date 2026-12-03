import { useRef, useState } from "react";

/** Drag handle that reports the pointer delta; `dir` = v (resizes width) or h (resizes height). */
export function Splitter({ dir, onDrag, onEnd, label }: { dir: "v" | "h"; onDrag: (delta: number) => void; onEnd?: () => void; label: string }) {
  const start = useRef(0);
  const [active, setActive] = useState(false);
  return (
    <div
      className={`splitter-${dir}${active ? " active" : ""}`}
      role="separator"
      aria-orientation={dir === "v" ? "vertical" : "horizontal"}
      aria-label={label}
      tabIndex={0}
      onKeyDown={(e) => {
        const k: Record<string, number> = dir === "v" ? { ArrowLeft: -16, ArrowRight: 16 } : { ArrowUp: -16, ArrowDown: 16 };
        const d = k[e.key];
        if (d) { e.preventDefault(); onDrag(d); onEnd?.(); }
      }}
      onPointerDown={(e) => {
        (e.target as HTMLElement).setPointerCapture(e.pointerId);
        start.current = dir === "v" ? e.clientX : e.clientY;
        setActive(true);
      }}
      onPointerMove={(e) => {
        if (!active) return;
        const p = dir === "v" ? e.clientX : e.clientY;
        onDrag(p - start.current);
        start.current = p;
      }}
      onPointerUp={() => { setActive(false); onEnd?.(); }}
    />
  );
}
