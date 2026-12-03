import { useState, type ReactNode } from "react";

export function Section({ title, count, defaultOpen = true, children, tools }: { title: ReactNode; count?: ReactNode; defaultOpen?: boolean; children: ReactNode; tools?: ReactNode }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="section">
      <div className="row" style={{ flexWrap: "nowrap", gap: 0 }}>
        <button className="section-head" aria-expanded={open} onClick={() => setOpen(!open)}>
          <span className="caret">{open ? "▾" : "▸"}</span>{title}{count !== undefined && <span className="count">{count}</span>}
        </button>
        {tools}
      </div>
      {open && <div className="section-body">{children}</div>}
    </div>
  );
}

export function Modal({ title, onClose, children, foot, width }: { title: string; onClose: () => void; children: ReactNode; foot?: ReactNode; width?: number }) {
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={width ? { width } : undefined}>
        <div className="modal-title">{title}<button className="tool x" aria-label="Close" onClick={onClose}>✕</button></div>
        <div className="modal-body">{children}</div>
        {foot && <div className="modal-foot">{foot}</div>}
      </div>
    </div>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange, tools }: { tabs: { id: T; label: string; hidden?: boolean }[]; value: T; onChange: (t: T) => void; tools?: ReactNode }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.filter((t) => !t.hidden).map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} className={`tab${value === t.id ? " active" : ""}`} onClick={() => onChange(t.id)}>{t.label}</button>
      ))}
      {tools && <div className="tab-tools">{tools}</div>}
    </div>
  );
}
