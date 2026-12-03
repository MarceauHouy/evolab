// Promise-based access to the engine worker.
type Pending = { resolve: (v: any) => void; reject: (e: Error) => void };

class EngineClient {
  private worker: Worker;
  private next = 1;
  private pending = new Map<number, Pending>();
  onProgress: (text: string) => void = () => {};

  constructor() {
    this.worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    this.worker.onmessage = (e) => {
      const m = e.data;
      if (m.type === "progress") return this.onProgress(m.text);
      const p = this.pending.get(m.id);
      if (!p) return;
      this.pending.delete(m.id);
      m.ok ? p.resolve(m.result) : p.reject(new Error(m.error));
    };
    this.worker.onerror = (e) => {
      for (const p of this.pending.values()) p.reject(new Error(e.message || "Engine worker failed"));
      this.pending.clear();
    };
  }

  call<T = any>(type: string, args: Record<string, unknown> = {}): Promise<T> {
    const id = this.next++;
    return new Promise<T>((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.worker.postMessage({ id, type, args });
    });
  }
}

export const engine = new EngineClient();
