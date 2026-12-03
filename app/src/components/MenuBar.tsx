import { useEffect, useRef, useState } from "react";

export type MenuEntry =
  | { sep: true }
  | { head: string }
  | { label: string; action: () => void; key?: string; disabled?: boolean; checked?: boolean };
export interface Menu { title: string; items: MenuEntry[] }

/** Classic desktop menu bar: click to open, hover to switch while open, Esc / outside click to close. */
export function MenuBar({ menus }: { menus: Menu[] }) {
  const [open, setOpen] = useState<number | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (open === null) return;
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(null); };
    window.addEventListener("mousedown", close);
    window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", close); window.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div className="menubar" ref={ref} role="menubar">
      <span className="brand">EvoLab</span>
      {menus.map((m, i) => (
        <div className="menu-root" key={m.title}>
          <button className={`menu-title${open === i ? " open" : ""}`} role="menuitem" aria-haspopup="true" aria-expanded={open === i}
            onMouseDown={(e) => { e.preventDefault(); setOpen(open === i ? null : i); }}
            onMouseEnter={() => open !== null && setOpen(i)}
            onKeyDown={(e) => { if (e.key === "Enter" || e.key === " " || e.key === "ArrowDown") { e.preventDefault(); setOpen(i); } }}>
            {m.title}
          </button>
          {open === i && (
            <div className="menu-pop" role="menu" onKeyDown={(e) => {
              const items = [...(e.currentTarget.querySelectorAll("button:not(:disabled)") as NodeListOf<HTMLButtonElement>)];
              const k = items.indexOf(document.activeElement as HTMLButtonElement);
              if (e.key === "ArrowDown") { e.preventDefault(); items[(k + 1) % items.length]?.focus(); }
              if (e.key === "ArrowUp") { e.preventDefault(); items[(k - 1 + items.length) % items.length]?.focus(); }
              if (e.key === "ArrowRight") { e.preventDefault(); setOpen((i + 1) % menus.length); }
              if (e.key === "ArrowLeft") { e.preventDefault(); setOpen((i - 1 + menus.length) % menus.length); }
            }}>
              {m.items.map((it, j) =>
                "sep" in it ? <div className="menu-sep" key={j} /> :
                "head" in it ? <div className="menu-head" key={j}>{it.head}</div> : (
                  <button key={j} className="menu-item" role={it.checked === undefined ? "menuitem" : "menuitemcheckbox"}
                    aria-checked={it.checked} disabled={it.disabled} autoFocus={j === m.items.findIndex((x) => "label" in x && !x.disabled)}
                    onClick={() => { setOpen(null); it.action(); }}>
                    <span className="check">{it.checked ? "✓" : ""}</span>
                    <span className="label">{it.label}</span>
                    {it.key && <span className="key">{it.key}</span>}
                  </button>
                ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
