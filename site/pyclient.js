// Main-thread client for pyworker.js. Usage:
//   const py = pyClient({ packages: ["numpy"], wheels: ["/py/x.whl"], glue: "/py/glue.py", onProgress: (t) => ... });
//   await py.ready(); const r = await py.call("fn", { ... });
export function pyClient(opts) {
  const worker = new Worker(`/pyworker.js?v=${encodeURIComponent(opts.version ?? "1")}`, { type: "module" });
  let n = 0;
  const pending = new Map();
  worker.onmessage = ({ data }) => {
    if (data.op === "progress") { opts.onProgress?.(data.text); return; }
    const p = pending.get(data.id);
    if (!p) return;
    pending.delete(data.id);
    data.ok ? p.resolve(data.result) : p.reject(new Error(data.error));
  };
  worker.onerror = (e) => { for (const p of pending.values()) p.reject(new Error(e.message || "worker failed")); pending.clear(); };
  const send = (msg) => new Promise((resolve, reject) => { const id = ++n; pending.set(id, { resolve, reject }); worker.postMessage({ ...msg, id }); });
  let readyP = null;
  return {
    ready() { readyP ??= send({ op: "init", packages: opts.packages ?? [], wheels: opts.wheels ?? [], pypi: opts.pypi ?? [], glue: opts.glue }).catch((e) => { readyP = null; throw e; }); return readyP; },
    async call(fn, args) { await this.ready(); return send({ op: "call", fn, args }); },
  };
}
