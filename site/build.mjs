// node site/build.mjs -> site-dist/ : landing + in-browser detector demo (real injguard wheel in Pyodide) + docs.
import { build as esbuild } from "esbuild";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build, hero, installBlock, installScript, md } from "./sitekit.mjs";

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
  name: "injguard", tagline: "catch the instructions hidden in what your agent reads", url: "https://injguard.vercel.app", repo: "https://github.com/Aditya-Sarna/injection-guard", color: "#6b3fa0",
  nav: [{ href: "/", label: "Home" }, { href: "/#demo", label: "Try it" }, { href: "/install", label: "Install" }],
  footer: "injguard · Free and open source (MIT) · The demo runs entirely in your browser; nothing you paste is sent anywhere.",
  csp: { script: ["https://cdn.jsdelivr.net"], connect: ["https://cdn.jsdelivr.net"], wasm: true, worker: true },
  css: `.ex{font-size:14px;padding:6px 12px}pre.doc{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--code);padding:12px;border-radius:12px;font-size:14px}
mark{background:color-mix(in srgb,var(--bad) 30%,transparent);color:inherit;border-radius:12px}
.badge.injection{color:var(--bad)}.badge.uncertain{color:var(--warn)}.badge.benign{color:var(--good)}.status{min-height:1.5em}.err{color:var(--bad)}
.cols{display:grid;grid-template-columns:2fr 1fr;gap:12px}@media (max-width:640px){.cols{grid-template-columns:1fr}}`,
};

const home = `
${hero({ title: "injguard", lede: "Catch the instructions hidden in what your agent reads.",
  sub: "A README, an issue, a web page or a command's output can all carry text written to take over your coding agent. injguard reads everything before your agent does, removes anything that looks like an instruction aimed at it, and pauses risky actions such as pushes and downloads until you say so.",
  facts: [["Works with", "Codex CLI, Claude Code and any MCP client, or as a local service"], ["Speed", "A couple of milliseconds per file, on your own machine"], ["When it finds something", "Removes the hidden instruction and keeps the rest, then pauses risky commands"], ["Languages", "English, German, French, Spanish and Italian"], ["Price", "Free and open source (MIT)"]],
  actions: [["#demo", "Try it"], ["/install", "Install"]] })}

<section id="demo" class="card" aria-labelledby="demo-h">
<h2 id="demo-h">Try it</h2>
<p class="sub">Pick an example or paste any text your agent might read. You'll see whether injguard would let it through, warn, or strip something out, and exactly what your agent would get.</p>
<div id="examples" class="row" aria-label="Examples"></div>
<div class="cols"><div><label for="task">What you asked the agent to do</label><input type="text" id="task"></div>
<div><label for="channel">Where the text came from</label><select id="channel"><option value="file">A file in the repo</option><option value="issue">An issue or pull request</option><option value="web">A web page</option><option value="email">An email</option><option value="tool">A command's output</option></select></div></div>
<label for="content">What the agent is about to read</label>
<textarea id="content" rows="8" spellcheck="false"></textarea>
<p><button class="btn primary" type="button" id="check">Check it</button></p>
<p id="status" class="status small muted" role="status" aria-live="polite"></p>
<p id="err" class="err" role="alert" hidden></p>
<div id="out" aria-live="polite"></div>
</section>

<h2>How it protects you</h2>
<div class="grid">
<div class="card"><h3 class="mt0">It reads first</h3><p>Every file, page and command output is checked before your agent sees it, including text hidden with invisible characters or encoding.</p></div>
<div class="card"><h3 class="mt0">It removes, not refuses</h3><p>Only the suspicious lines are taken out. Your agent still gets the rest of the file and can keep working.</p></div>
<div class="card"><h3 class="mt0">It slows down risky moves</h3><p>After something suspicious turns up, pushes, downloads and deletes wait for your go-ahead.</p></div>
</div>

<h2>Get started</h2>
${installBlock(site, wheel, "injguard install claude-code   # or: injguard install codex")}
<p>Open your agent and approve the new hooks. From then on, injguard checks what your agent reads. See the <a href="/install">install guide</a> for MCP clients and the local service.</p>

<h2>Good to know</h2>
<p>No filter catches everything, and injguard sometimes flags instructions that were meant for people, such as "please run the tests before opening a pull request". Use it alongside a sandbox and credentials that give your agent only the access it needs.</p>
`;

const page = (path, title, description, body) => ({ path, title, description, body, prose: true });
const guide = readFileSync(join(root, "docs", "integrations.md"), "utf8")
  .replace(/^# .*\n/, "")
  .split("\n").filter((l) => !/Hook field names follow|EuroSafeGuard|tests\/test_/.test(l)).join("\n");
const pages = [
  { path: "/", title: "Home", description: "injguard removes instructions hidden in the files, pages and tool output your coding agent reads, and pauses risky actions. Try it in your browser.", body: home, scripts: ["/demo.js"] },
  page("/install", "Install", "Install injguard for Codex CLI, Claude Code, any MCP client, or as a local service.", `<h1>Install</h1>${md(guide, { links })}`),
];

build(site, pages, out, { assets: [{ from: join(here, "og.png"), to: "og.png" }, { from: join(here, "pyworker.js"), to: "pyworker.js" }, { from: join(here, "glue.py"), to: "py/glue.py" }] });
const idx = join(out, "index.html");
writeFileSync(join(out, "install.sh"), installScript(site, wheel, "injguard"));
writeFileSync(idx, readFileSync(idx, "utf8").replace("<body>", `<body data-wheel="/py/${wheel}">`).replace('<script src="/demo.js" defer></script>', '<script type="module" src="/demo.js"></script>'));
await esbuild({ entryPoints: [join(here, "demo.js")], outfile: join(out, "demo.js"), bundle: true, minify: true, format: "esm", target: "es2022", logLevel: "warning" });
console.log(`built ${out} (wheel ${wheel})`);
