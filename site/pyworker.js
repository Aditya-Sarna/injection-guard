// Pyodide module worker shared by the product sites. Loads Pyodide from the CDN, installs the product's own wheel(s),
// runs a small glue module, then answers {op:"call", fn, args} with JSON. Runs off the main thread.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/";
let py = null;
let ready = null;

function post(msg) { self.postMessage(msg); }

async function init({ packages = [], wheels = [], pypi = [], glue }) {
  post({ op: "progress", text: "Loading. This takes a few seconds the first time…" });
  const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
  py = await loadPyodide({ indexURL: PYODIDE });
  if (packages.length || pypi.length) {
    post({ op: "progress", text: "Loading. This takes a few seconds the first time…" });
    await py.loadPackage([...packages, ...(pypi.length ? ["micropip"] : [])]);
  }
  if (pypi.length) {
    const micropip = py.pyimport("micropip");
    await micropip.install(pypi);
  }
  for (const w of wheels) {
    post({ op: "progress", text: "Loading. This takes a few seconds the first time…" });
    const r = await fetch(w);
    if (!r.ok) throw new Error(`could not download ${w} (${r.status})`);
    py.unpackArchive(await r.arrayBuffer(), "wheel");
  }
  const g = await fetch(glue);
  if (!g.ok) throw new Error(`could not download ${glue} (${g.status})`);
  py.runPython(await g.text());
  post({ op: "progress", text: "" });
}

self.onmessage = async ({ data }) => {
  const { id, op } = data;
  try {
    if (op === "init") {
      ready ??= init(data);
      await ready;
      post({ id, ok: true });
    } else if (op === "call") {
      await ready;
      const fn = py.globals.get(data.fn);
      if (!fn) throw new Error(`no such function: ${data.fn}`);
      const out = fn(JSON.stringify(data.args ?? {}));
      fn.destroy?.();
      post({ id, ok: true, result: JSON.parse(out) });
    }
  } catch (e) {
    ready = op === "init" ? null : ready;
    post({ id, ok: false, error: String(e && e.message ? e.message : e).split("\n").slice(-3).join(" ") });
  }
};
