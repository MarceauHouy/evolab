// Small line icons drawn for EvoLab (16×16 grid, stroke = currentColor).
import type { ReactNode } from "react";

const S = (children: ReactNode) => (
  <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

export const Icon = {
  New: () => S(<><path d="M4 1.5h5.5L12.5 4.5v10h-8.5z" /><path d="M9.5 1.5v3h3" /><path d="M8.5 7.5v5M6 10h5" /></>),
  Open: () => S(<><path d="M1.5 3.5h4l1.5 1.5h7v8.5h-12.5z" /><path d="M1.5 6.5h12.5" /></>),
  Save: () => S(<><path d="M2 2h9.5L14 4.5V14H2z" /><path d="M5 2v4h6V2M4.5 14V9.5h7V14" /></>),
  Run: () => S(<path d="M4.5 2.5v11l9-5.5z" fill="currentColor" />),
  Pause: () => S(<><rect x="3.5" y="2.5" width="3" height="11" fill="currentColor" /><rect x="9.5" y="2.5" width="3" height="11" fill="currentColor" /></>),
  Step: () => S(<><path d="M3 2.5v11l7-5.5z" fill="currentColor" /><path d="M12.5 2.5v11" strokeWidth="2" /></>),
  Restart: () => S(<><path d="M2.8 8a5.2 5.2 0 1 0 1.6-3.8" /><path d="M2.5 1.8v3h3" /></>),
  Csv: () => S(<><path d="M2 2.5h12v11H2z" /><path d="M2 6h12M2 9.5h12M6 2.5v11M10 2.5v11" /></>),
  Image: () => S(<><path d="M1.5 2.5h13v11h-13z" /><path d="M1.5 11l4-4 3 3 2-2 4 4" /><circle cx="11" cy="5.5" r="1.2" /></>),
  Table: () => S(<><path d="M2 2.5h12v11H2zM2 6h12M6.5 6v7.5" /></>),
  Undo: () => S(<><path d="M5 2.5L2 5.5l3 3" /><path d="M2.5 5.5h7a4 4 0 0 1 0 8H6" /></>),
  Redo: () => S(<><path d="M11 2.5l3 3-3 3" /><path d="M13.5 5.5h-7a4 4 0 0 0 0 8H10" /></>),
  Plus: () => S(<path d="M8 3v10M3 8h10" />),
  Minus: () => S(<path d="M3 8h10" />),
  Copy: () => S(<><rect x="5" y="5" width="8.5" height="8.5" /><path d="M3 10.5h-.5V2.5h8V3" /></>),
  Close: () => S(<path d="M4 4l8 8M12 4l-8 8" />),
  Check: () => S(<path d="M2.5 8.5l3.5 3.5 7.5-8" />),
  Layout1: () => S(<rect x="2" y="2.5" width="12" height="11" />),
  Layout2: () => S(<><rect x="2" y="2.5" width="12" height="11" /><path d="M8 2.5v11" /></>),
  Layout4: () => S(<><rect x="2" y="2.5" width="12" height="11" /><path d="M8 2.5v11M2 8h12" /></>),
  Dice: () => S(<><rect x="2.5" y="2.5" width="11" height="11" rx="1" /><circle cx="5.5" cy="5.5" r=".6" fill="currentColor" /><circle cx="10.5" cy="10.5" r=".6" fill="currentColor" /><circle cx="8" cy="8" r=".6" fill="currentColor" /></>),
  Verify: () => S(<><path d="M8 1.5l5.5 2v4c0 3.5-2.5 5.8-5.5 7-3-1.2-5.5-3.5-5.5-7v-4z" /><path d="M5.5 8l2 2 3-3.5" /></>),
  Sweep: () => S(<><path d="M2 13.5h12" /><path d="M3.5 13.5V10M6.5 13.5V7.5M9.5 13.5V5M12.5 13.5V2.5" /></>),
  Analysis: () => S(<><path d="M2 2v12h12" /><path d="M4 11l3-4 2.5 2L13 4" /><circle cx="4" cy="11" r=".8" fill="currentColor" /><circle cx="13" cy="4" r=".8" fill="currentColor" /></>),
  Book: () => S(<><path d="M2 3c2-1 4-1 6 .5 2-1.5 4-1.5 6-.5v10c-2-1-4-1-6 .5-2-1.5-4-1.5-6-.5z" /><path d="M8 3.5v10" /></>),
  Info: () => S(<><circle cx="8" cy="8" r="6.2" /><path d="M8 7.2v4M8 4.8v.2" /></>),
  Down: () => S(<path d="M4 6l4 4 4-4" />),
  Right: () => S(<path d="M6 4l4 4-4 4" />),
  Gear: () => S(<><circle cx="8" cy="8" r="2.2" /><path d="M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4" /></>),
};
