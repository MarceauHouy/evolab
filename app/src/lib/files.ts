// File input/output that works both in the Tauri desktop shell and in a plain browser.
const isTauri = () => typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

export async function saveFile(name: string, data: string | Uint8Array, filters?: { name: string; extensions: string[] }[]): Promise<string | null> {
  if (isTauri()) {
    const { save } = await import("@tauri-apps/plugin-dialog");
    const { writeFile, writeTextFile } = await import("@tauri-apps/plugin-fs");
    const path = await save({ defaultPath: name, filters });
    if (!path) return null;
    if (typeof data === "string") await writeTextFile(path, data);
    else await writeFile(path, data);
    return path;
  }
  const mime = name.endsWith(".svg") ? "image/svg+xml" : name.endsWith(".png") ? "image/png"
    : name.endsWith(".csv") ? "text/csv" : "application/json";
  const blob = new Blob([data as BlobPart], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return name;
}

export function openTextFile(accept: string): Promise<{ name: string; text: string } | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.onchange = async () => {
      const f = input.files?.[0];
      resolve(f ? { name: f.name, text: await f.text() } : null);
    };
    input.oncancel = () => resolve(null);
    input.click();
  });
}

export function dataUrlToBytes(url: string): Uint8Array {
  const b64 = url.split(",")[1];
  if (url.startsWith("data:image/svg+xml") && !url.includes(";base64")) return new TextEncoder().encode(decodeURIComponent(b64));
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
