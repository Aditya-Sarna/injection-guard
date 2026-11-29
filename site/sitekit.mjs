// sitekit: tiny static-site generator shared by the product sites. No runtime JS of its own.
// build(site, pages, outDir) writes HTML pages, style.css, favicon, robots, sitemap, 404 and vercel.json (CSP + headers).
import { cpSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { Marked } from "marked";

export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const slug = (s) => s.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-");

/** Markdown -> HTML. `links` maps repo-relative .md paths to site paths. Raw HTML in markdown is escaped. */
export function md(text, { links = {}, repoUrl = null } = {}) {
  const m = new Marked({ gfm: true });
  m.use({
    renderer: {
      html: ({ text }) => esc(text),
      heading({ tokens, depth }) { const inner = this.parser.parseInline(tokens); return `<h${depth} id="${slug(inner)}">${inner}</h${depth}>\n`; },
      link({ href, title, tokens }) {
        const text = this.parser.parseInline(tokens);
        let h = href;
        const bare = href.replace(/^\.\//, "").replace(/#.*$/, "");
        const hash = href.includes("#") ? href.slice(href.indexOf("#")) : "";
        if (links[bare]) h = links[bare] + hash;
        else if (!/^(https?:|mailto:|#|\/)/.test(href)) return text; // repo file not published on the site: keep the text only
        const ext = /^https?:/.test(h) ? ' rel="noopener"' : "";
        return `<a href="${esc(h)}"${title ? ` title="${esc(title)}"` : ""}${ext}>${text}</a>`;
      },
    },
  });
  return m.parse(text).replace(/<table>/g, '<div class="table"><table>').replace(/<\/table>/g, "</table></div>");
}

const CSS = (c) => `:root{color-scheme:light;--bg:#fff;--fg:#0a0a0a;--muted:#5d5d5d;--line:#d0d0d0;--card:#f6f6f6;--accent:#0a0a0a;--accent-fg:#fff;--code:#f1f1f1;--good:#1b7443;--bad:#b8232b;--warn:#7d5200;--hue:${c}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 "Inter","Helvetica Neue",Helvetica,Arial,system-ui,sans-serif;font-feature-settings:"tnum" 1;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration-thickness:1px;text-underline-offset:3px}a:hover{text-decoration-thickness:2px}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--fg);outline-offset:3px;border-radius:999px}
.skip{position:absolute;left:-9999px}.skip:focus{left:16px;top:12px;background:var(--bg);padding:8px 12px;z-index:9}
.top,main,footer.site .in{max-width:1240px;margin:0 auto;padding-left:24px;padding-right:24px}
.top{display:flex;justify-content:space-between;align-items:baseline;gap:8px 24px;flex-wrap:wrap;padding-top:22px;font-size:15px}
.top nav{display:flex;gap:4px 22px;flex-wrap:wrap}.top a{color:var(--muted);text-decoration:none}.top a:hover,.top a[aria-current]{color:var(--fg)}
.top .back{white-space:nowrap}.top .links{display:flex;gap:4px 22px;flex-wrap:wrap}
.ghlink{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}.ghlink .gh{flex:none;position:relative;top:-1px}
main{padding-bottom:96px}
.display{font-size:clamp(60px,12.5vw,176px);font-weight:700;letter-spacing:-.05em;line-height:.88;margin:28px 0 30px;padding-bottom:.1em;overflow-wrap:anywhere}
.lede{font-size:clamp(21px,2.5vw,32px);line-height:1.22;letter-spacing:-.015em;max-width:30ch;margin:0 0 28px}
.sub{font-size:18px;max-width:58ch;margin:0 0 28px;color:var(--fg)}
h1{font-size:clamp(44px,8vw,104px);font-weight:700;letter-spacing:-.045em;line-height:.92;margin:28px 0 28px}
h2{font-size:clamp(28px,3.4vw,42px);font-weight:650;letter-spacing:-.025em;line-height:1.05;border-top:1px solid var(--fg);padding-top:14px;margin:72px 0 20px}
h3{font-size:19px;font-weight:650;letter-spacing:-.01em;margin:28px 0 8px}
p,li{max-width:68ch}.lead{font-size:20px;max-width:56ch}
code{background:var(--code);padding:2px 6px;border-radius:6px;font-size:.88em;overflow-wrap:anywhere;font-family:ui-monospace,Menlo,monospace}
pre{background:var(--code);padding:16px 18px;border-radius:14px;overflow-x:auto;font-size:14px;line-height:1.5}pre code{background:none;padding:0;overflow-wrap:normal}
.table{overflow-x:auto;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:16px}
th{font-weight:400;color:var(--muted);text-align:left;padding:8px 16px 8px 0;border-bottom:1px solid var(--fg);vertical-align:bottom}
td{padding:9px 16px 9px 0;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th:last-child,td:last-child{padding-right:0}table.index td:last-child,table.index th:last-child{text-align:right}
table.index tr.link{cursor:pointer}table.index tr.link:hover td{background:color-mix(in srgb,var(--fg) 5%,transparent)}table.index a{text-decoration:none}table.index a:hover{text-decoration:underline}
table.facts{max-width:820px;margin:8px 0 36px}table.facts td:first-child{color:var(--muted);width:30%;min-width:120px}
blockquote{margin:16px 0;padding:2px 16px;border-left:2px solid var(--fg)}
.btn{display:inline-flex;align-items:center;gap:6px;font:inherit;font-size:15px;font-weight:500;border-radius:999px;padding:11px 22px;border:1px solid transparent;background:#f1f1f1;color:var(--fg);text-decoration:none;cursor:pointer;margin:4px 8px 4px 0;line-height:1.2;transition:background .15s,color .15s,border-color .15s}
.btn:hover{background:#e4e4e4}.btn.primary{background:var(--fg);color:#fff}.btn.primary:hover{background:#333}.btn:disabled{opacity:.5;cursor:wait}
.btn.small{font-size:13px;padding:6px 14px}
.card{background:none;border:0;border-top:1px solid var(--fg);border-radius:0;padding:14px 0 0;margin:80px 0 0}
section.card>h2:first-child,.card>h2.mt0,.card>h3.mt0{border-top:0;padding-top:0;margin-top:0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));gap:0 28px}
.grid .card{background:none;border:0;border-top:1px solid var(--fg);border-radius:0;padding:12px 0 0;margin:0 0 12px}.grid .card h3{margin-top:0}
.muted{color:var(--muted)}.small{font-size:14px}.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}
.note{border-left:2px solid var(--fg);padding:2px 0 2px 16px;margin:20px 0;max-width:68ch}
textarea,input[type=text],input[type=password],select{width:100%;font:inherit;font-size:16px;padding:12px 14px;border-radius:14px;border:1px solid var(--line);background:#fff;color:var(--fg);transition:border-color .15s,box-shadow .15s}
textarea:focus,input:focus,select:focus{outline:none;border-color:var(--fg);box-shadow:0 0 0 3px rgba(10,10,10,.08)}
label{display:block;font-weight:500;margin:14px 0 6px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.bar{height:10px;border-radius:999px;background:var(--fg);min-width:2px}
.badge{display:inline-block;font-size:12px;font-weight:600;letter-spacing:.02em;padding:4px 12px;border-radius:999px;background:#f1f1f1;border:0}
.out{min-height:3em}.mt0{margin-top:0}
.actions{margin:0 0 8px}
footer.site{border-top:1px solid var(--fg);color:var(--muted);font-size:14px}footer.site .links{display:flex;gap:4px 22px;flex-wrap:wrap}footer.site .in{padding-top:18px;padding-bottom:28px;display:flex;justify-content:space-between;gap:8px 24px;flex-wrap:wrap}
main.prose>*:not(h1):not(.table){max-width:760px}
@media (max-width:640px){.top,main,footer.site .in{padding-left:16px;padding-right:16px}h2{margin-top:56px}td,th{padding-right:10px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
`;

const FAVICON = (letter) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="6" fill="#0a0a0a"/><text x="32" y="44" font-family="Helvetica,Arial,sans-serif" font-size="36" font-weight="700" fill="#fff" text-anchor="middle">${letter}</text></svg>`;

function csp(site) {
  const s = site.csp ?? {};
  return [
    "default-src 'none'",
    `script-src 'self'${s.wasm ? " 'wasm-unsafe-eval'" : ""}${(s.script ?? []).map((x) => " " + x).join("")}`,
    "style-src 'self'",
    `img-src 'self' data:${(s.img ?? []).map((x) => " " + x).join("")}`,
    `connect-src 'self'${(s.connect ?? []).map((x) => " " + x).join("")}`,
    ...(s.worker ? [`worker-src 'self' blob:`] : []),
    "font-src 'self'", "manifest-src 'self'", "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'", "object-src 'none'",
  ].join("; ");
}

export const HUB = "https://ai-safety-work.vercel.app";

/** GitHub's mark, drawn in the current text colour. */
export const GITHUB_ICON = `<svg class="gh" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false"><path fill="currentColor" d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/></svg>`;
export const githubLink = (repo, label = "GitHub") => `<a class="ghlink" href="${repo}" rel="noopener">${GITHUB_ICON}<span>${esc(label)}</span></a>`;

/** Swiss-style hero: huge name, one-sentence promise, optional paragraph, facts table and actions. */
export function hero({ title, lede, sub = "", facts = [], actions = [] }) {
  return `<section class="hero"><h1 class="display">${esc(title)}</h1><p class="lede">${lede}</p>${sub ? `<p class="sub">${sub}</p>` : ""}${facts.length ? `<table class="facts"><tbody>${facts.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</tbody></table>` : ""}${actions.length ? `<p class="actions">${actions.map(([href, label], i) => `<a class="btn${i === 0 ? " primary" : ""}" href="${href}">${esc(label)}</a>`).join("")}</p>` : ""}</section>`;
}

export function page(site, { path, title, description, body, scripts = [], prose = false, noindex = false }) {
  const full = path === "/" ? `${site.name}: ${site.tagline}` : `${title} · ${site.name}`;
  const url = site.url + (path === "/" ? "/" : path);
  const nav = site.nav.map((n) => `<a href="${n.href}"${n.href === path ? ' aria-current="page"' : ""}>${esc(n.label)}</a>`).join("");
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(full)}</title>
<meta name="description" content="${esc(description)}">
<meta name="theme-color" content="#ffffff">
${noindex ? '<meta name="robots" content="noindex">' : `<link rel="canonical" href="${url}">`}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="${esc(site.name)}">
<meta property="og:title" content="${esc(full)}">
<meta property="og:description" content="${esc(description)}">
<meta property="og:url" content="${url}">
<meta property="og:image" content="${site.url}/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><nav aria-label="${esc(site.name)}">${nav}</nav><span class="links">${site.repo ? githubLink(site.repo) : ""}${site.hub === false ? "" : `<a class="back" href="${HUB}">← All work</a>`}</span></header>
<main id="main"${prose ? ' class="prose"' : ""}>
${body}
</main>
<footer class="site"><div class="in"><span>${site.footer}</span><span class="links">${site.repo ? githubLink(site.repo, "Source code") : ""}${site.hub === false ? "" : `<a href="${HUB}">All work</a>`}</span></div></footer>
${scripts.map((s) => `<script src="${s}" defer></script>`).join("\n")}
</body>
</html>
`;
}

export function build(site, pages, outDir, { assets = [] } = {}) {
  mkdirSync(outDir, { recursive: true });
  for (const p of pages) {
    const file = p.path === "/" ? "index.html" : `${p.path.replace(/^\//, "")}.html`;
    mkdirSync(dirname(join(outDir, file)), { recursive: true });
    writeFileSync(join(outDir, file), page(site, p));
  }
  writeFileSync(join(outDir, "404.html"), page(site, { path: "/404", title: "Page not found", description: `This page does not exist on the ${site.name} site.`, noindex: true,
    body: `<h1>Page not found</h1><p>That page does not exist.</p><p><a class="btn primary" href="/">Go to the ${esc(site.name)} home page</a></p>` }));
  writeFileSync(join(outDir, "style.css"), CSS(site.color) + (site.css ?? ""));
  writeFileSync(join(outDir, "favicon.svg"), FAVICON(site.name[0]));
  writeFileSync(join(outDir, "robots.txt"), `User-agent: *\nAllow: /\nSitemap: ${site.url}/sitemap.xml\n`);
  writeFileSync(join(outDir, "sitemap.xml"), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.filter((p) => !p.noindex).map((p) => `  <url><loc>${site.url}${p.path === "/" ? "/" : p.path}</loc></url>`).join("\n")}\n</urlset>\n`);
  const headers = [
    { key: "Content-Security-Policy", value: csp(site) },
    { key: "X-Content-Type-Options", value: "nosniff" },
    { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
    { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), interest-cohort=()" },
    { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
    { key: "X-Frame-Options", value: "DENY" },
  ];
  writeFileSync(join(outDir, "vercel.json"), JSON.stringify({ cleanUrls: true, trailingSlash: false, headers: [{ source: "/(.*)", headers }, ...(site.extraHeaders ?? [])] }, null, 2));
  for (const a of assets) if (existsSync(a.from)) cpSync(a.from, join(outDir, a.to), { recursive: true });
}

// One-line installer for a Python tool served from this site. uv brings its own Python, so nothing else is needed.
export function installScript(site, wheel, command) {
  const url = `${site.url}/py/${wheel}`;
  return `#!/bin/sh
# Installs ${site.name} (${command}) from ${site.url}
set -eu
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv, the Python package manager (https://docs.astral.sh/uv/)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  PATH="$HOME/.local/bin:$PATH"
fi
uv tool install --force --quiet "${url}"
uv tool update-shell >/dev/null 2>&1 || true
echo "${site.name} is installed. Run: ${command} --help"
echo "(Open a new terminal first if the command is not found.)"
`;
}

export function installBlock(site, wheel, next) {
  return `<pre><code>curl -LsSf ${site.url}/install.sh | sh
${next}</code></pre>
<p class="small muted">Works on macOS and Linux, with no Python setup needed. On Windows, or to install by hand: <code>uv tool install ${site.url}/py/${wheel}</code></p>`;
}
