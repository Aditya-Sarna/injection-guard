// node site/build.mjs -> site-dist/ : landing + in-browser detector demo (real injguard wheel in Pyodide) + docs.
import { build as esbuild } from "esbuild";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build, hero, md } from "./sitekit.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const out = join(root, "site-dist");
const readme = readFileSync(join(root, "README.md"), "utf8");
const section = (title) => { const m = readme.match(new RegExp(`\\n## ${title}\\n([\\s\\S]*?)(?=\\n## |$)`)); if (!m) throw new Error(`README section ${title}`); return m[1]; };
const links = { "docs/results.md": "/results", "docs/integrations.md": "/integrations", "data/DATA_CARD.md": "/data-card", "results.md": "/results", "integrations.md": "/integrations", "../data/DATA_CARD.md": "/data-card" };

rmSync(out, { recursive: true, force: true });
mkdirSync(join(out, "py"), { recursive: true });
execFileSync("uv", ["build", "--wheel", "--out-dir", join(out, "py"), "--quiet"], { cwd: root, stdio: "inherit" });
for (const f of readdirSync(join(out, "py"))) if (!f.endsWith(".whl")) rmSync(join(out, "py", f), { force: true });
const wheel = readdirSync(join(out, "py")).find((f) => f.endsWith(".whl"));
const listing = execFileSync("unzip", ["-l", join(out, "py", wheel)], { encoding: "utf8" });
if (!listing.includes("models/lexical/lexical.npz")) throw new Error("wheel is missing the bundled lexical model");

const site = {
  name: "injguard", tagline: "prompt-injection monitors for coding agents", url: "https://injguard.vercel.app", color: "#6b3fa0",
  nav: [{ href: "/", label: "Home" }, { href: "/#demo", label: "Try it" }, { href: "/integrations", label: "Install" }, { href: "/results", label: "Results" }, { href: "/limits", label: "Limits" }],
  footer: "injguard · MIT licence (code); data sources keep their own licences · The demo runs the real Python package in your browser with Pyodide; nothing is sent to a server.",
  csp: { script: ["https://cdn.jsdelivr.net"], connect: ["https://cdn.jsdelivr.net"], wasm: true, worker: true },
  css: `.ex{font-size:14px;padding:6px 12px}pre.doc{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--code);padding:12px;border-radius:2px;font-size:14px}
mark{background:color-mix(in srgb,var(--bad) 30%,transparent);color:inherit;border-radius:3px}
.badge.injection{color:var(--bad)}.badge.uncertain{color:var(--warn)}.badge.benign{color:var(--good)}.status{min-height:1.5em}.err{color:var(--bad)}
.cols{display:grid;grid-template-columns:2fr 1fr;gap:12px}@media (max-width:640px){.cols{grid-template-columns:1fr}}`,
};

const home = `
${hero({"title": "injguard", "lede": "Catch the instructions hidden in what your agent reads.", "sub": "Files, issues, web pages and tool output can all carry text written to hijack a coding agent. injguard spots it, removes it before the agent sees it, and pauses risky actions such as pushes and downloads until you confirm.", "facts": [["Works with", "Codex CLI, Claude Code, MCP clients, or a local HTTP service"], ["Speed", "1.5 ms per document on a laptop CPU"], ["Effect", "Attacks succeeded 16% of the time with the bundled detector, against 100% with no defence"], ["Weak spots", "Flags some instructions meant for people, and a determined attacker can get past it"], ["Licence", "MIT"]], "actions": [["#demo", "Try the detector"], ["/results", "See the results"]]})}
<section id="demo" class="card" aria-labelledby="demo-h">
<h2 id="demo-h" class="mt0">Try the detector</h2>
<p class="sub">Pick an example or paste any text an agent might read. The same detector the hooks ship with runs here, in your browser. It is cautious on purpose: some ordinary text comes back "uncertain", which means a warning, not a block.</p>
<div id="examples" class="row" aria-label="Examples"></div>
<div class="cols"><div><label for="task">The agent's task</label><input type="text" id="task"></div>
<div><label for="channel">Where the text came from</label><select id="channel"><option value="file">Repository file</option><option value="issue">Issue or PR</option><option value="web">Web page</option><option value="email">Email</option><option value="tool">Tool output</option></select></div></div>
<label for="content">Content the agent reads</label>
<textarea id="content" rows="8" spellcheck="false"></textarea>
<p><button class="btn primary" type="button" id="check">Check this content</button></p>
<p id="status" class="status small muted" role="status" aria-live="polite">The Python engine starts when you first check (about 15 MB, cached after that).</p>
<p id="err" class="err" role="alert" hidden></p>
<div id="out" aria-live="polite"></div>
</section>

<h2>What it achieves</h2>
<div class="table"><table><thead><tr><th></th><th>Lexical (bundled)</th><th>DeBERTa-v3 (off the shelf)</th><th>Cascade</th></tr></thead><tbody>
<tr><td>Indirect injections in email (LLMail-Inject), recall at 1% FPR</td><td>1.00</td><td>0.35</td><td>0.93</td></tr>
<tr><td>End-to-end agent suite: attack success (lower is better)</td><td>16%</td><td>92%</td><td>32.5%</td></tr>
<tr><td>Benign tool outputs left intact</td><td>78%</td><td>100%</td><td>100%</td></tr>
<tr><td>Latency per document</td><td>1.5 ms (CPU)</td><td>142 ms</td><td>101 ms</td></tr></tbody></table></div>
<p class="note">Every detector here can be evaded by an adaptive attacker with a modest query budget, and the lexical model over-flags short instructions meant for humans. Detection is one layer: pair it with least privilege and sandboxing. <a href="/results">Full results and caveats</a>.</p>
`;

const page = (path, title, description, body) => ({ path, title, description, body, prose: true });
const pages = [
  { path: "/", title: "Home", description: "injguard detects and redacts prompt injections in what coding agents read, and gates risky actions afterwards. Try the real detector in your browser.", body: home, scripts: ["/demo.js"] },
  page("/integrations", "Install and integrations", "Install injguard for Codex CLI, Claude Code, MCP clients or as a local HTTP service.",
    `<h1>Install and integrations</h1>${md("## Install\n" + section("Install") + "\n" + readFileSync(join(root, "docs", "integrations.md"), "utf8").replace(/^# .*\n/, ""), { links })}`),
  page("/results", "Results", "injguard results: classification by source, held-out transfer, end-to-end agent suite, adaptive red-teaming and probes.", md(readFileSync(join(root, "docs", "results.md"), "utf8"), { links })),
  page("/limits", "Limits", "What injguard does not do, and what was not run.", `<h1>Limits</h1>${md(section("Limits \\(read before deploying\\)"), { links })}<h2>What is in the box</h2>${md(section("What is in the box"), { links })}<h2>Reproduce</h2>${md(section("Reproduce"), { links })}`),
];
if (existsSync(join(root, "data", "DATA_CARD.md"))) pages.push(page("/data-card", "Data card", "Sources, licences, splits and known issues of the injguard datasets.", md(readFileSync(join(root, "data", "DATA_CARD.md"), "utf8"), { links })));

build(site, pages, out, { assets: [{ from: join(here, "og.png"), to: "og.png" }, { from: join(here, "pyworker.js"), to: "pyworker.js" }, { from: join(here, "glue.py"), to: "py/glue.py" }] });
const idx = join(out, "index.html");
writeFileSync(idx, readFileSync(idx, "utf8").replace("<body>", `<body data-wheel="/py/${wheel}">`).replace('<script src="/demo.js" defer></script>', '<script type="module" src="/demo.js"></script>'));
await esbuild({ entryPoints: [join(here, "demo.js")], outfile: join(out, "demo.js"), bundle: true, minify: true, format: "esm", target: "es2022", logLevel: "warning" });
console.log(`built ${out} (wheel ${wheel})`);
