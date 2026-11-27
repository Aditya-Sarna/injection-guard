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

const CSS = (c) => `:root{--bg:#fbfaf8;--fg:#1c1b19;--muted:#5c5850;--line:#e4e0d8;--card:#fff;--accent:${c};--accent-fg:#fff;--code:#f3f0ea;--good:#1f7a4d;--bad:#b3243b;--warn:#8a5a00}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#eceae5;--muted:#a8a399;--line:#34322e;--card:#1f1e1b;--code:#26241f;--accent:color-mix(in srgb,${c} 55%,#fff);--accent-fg:#111;--good:#5fd39a;--bad:#ff8094;--warn:#f0b54a}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent)}a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:12px;background:var(--card);padding:8px 12px;z-index:9}
header.site{border-bottom:1px solid var(--line);background:var(--card)}
header.site .in{max-width:960px;margin:0 auto;padding:12px 16px;display:flex;align-items:center;gap:8px 18px;flex-wrap:wrap}
header.site .name{font-weight:750;font-size:19px;color:var(--fg);text-decoration:none;display:flex;align-items:center;gap:8px}
header.site .name img{width:24px;height:24px}
header.site nav{display:flex;gap:4px 16px;flex-wrap:wrap;font-size:15px}
header.site nav a{color:var(--muted);text-decoration:none;padding:4px 0}header.site nav a[aria-current]{color:var(--fg);font-weight:600;border-bottom:2px solid var(--accent)}
main{max-width:960px;margin:0 auto;padding:28px 16px 64px}
main.prose{max-width:820px}
h1{font-size:clamp(28px,5vw,40px);line-height:1.15;margin:0 0 12px;letter-spacing:-.01em}h2{font-size:24px;margin:36px 0 10px;line-height:1.25}h3{font-size:19px;margin:26px 0 8px}
p,li{max-width:72ch}.lead{font-size:20px;color:var(--muted);max-width:60ch}
code{background:var(--code);padding:1px 5px;border-radius:5px;font-size:.9em;overflow-wrap:anywhere}
pre{background:var(--code);padding:14px 16px;border-radius:10px;overflow-x:auto;font-size:14px;line-height:1.5}pre code{background:none;padding:0;overflow-wrap:normal}
.table{overflow-x:auto;margin:16px 0}table{border-collapse:collapse;font-size:15px;min-width:50%}th,td{border-bottom:1px solid var(--line);padding:7px 10px;text-align:left;vertical-align:top}th{font-weight:650}
blockquote{margin:16px 0;padding:4px 16px;border-left:4px solid var(--line);color:var(--muted)}
.btn{display:inline-block;font:inherit;font-size:16px;font-weight:600;border-radius:10px;padding:10px 18px;border:1px solid var(--line);background:var(--card);color:var(--fg);text-decoration:none;cursor:pointer;margin:4px 8px 4px 0}
.btn.primary{background:var(--accent);border-color:var(--accent);color:var(--accent-fg)}.btn:disabled{opacity:.55;cursor:wait}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:16px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:14px}.grid .card{margin:0}
.muted{color:var(--muted)}.small{font-size:14px}.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}
.note{border-left:4px solid var(--warn);background:var(--card);padding:10px 14px;border-radius:0 10px 10px 0;margin:16px 0}
textarea,input[type=text],input[type=password],select{width:100%;font:inherit;font-size:16px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--fg)}
label{display:block;font-weight:600;margin:12px 0 6px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.bar{height:10px;border-radius:4px;background:var(--accent);min-width:2px}
.badge{display:inline-block;font-size:13px;font-weight:700;padding:2px 10px;border-radius:99px;border:1px solid currentColor}
.out{min-height:3em}.mt0{margin-top:0}
footer.site{border-top:1px solid var(--line);color:var(--muted);font-size:14px}footer.site .in{max-width:960px;margin:0 auto;padding:18px 16px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
`;

const FAVICON = (letter, c) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="${c}"/><text x="32" y="44" font-family="Helvetica,Arial,sans-serif" font-size="36" font-weight="700" fill="#fff" text-anchor="middle">${letter}</text></svg>`;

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
<meta name="theme-color" content="${site.color}">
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
<header class="site"><div class="in"><a class="name" href="/"><img src="/favicon.svg" alt="" width="24" height="24">${esc(site.name)}</a><nav aria-label="Main">${nav}</nav></div></header>
<main id="main"${prose ? ' class="prose"' : ""}>
${body}
</main>
<footer class="site"><div class="in">${site.footer}</div></footer>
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
  writeFileSync(join(outDir, "favicon.svg"), FAVICON(site.name[0], site.color));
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
