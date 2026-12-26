// Write the parts of the web flasher that search engines and link previews read, without running
// its JavaScript: the head and the list of mods of site/index.html (between the "start" and "end"
// comments), then the French page site/fr/index.html and site/sitemap.xml.
//
//   node tools/site_pages.mjs           write the files
//   node tools/site_pages.mjs --check   write nothing; exit 1 if a file is out of date
//
// Run it after tools/build_site.py, and after a change to site/index.html or site/i18n.js.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { FR, MSG } from "../site/i18n.js";

const SITE = new URL("../site/", import.meta.url);
const HOME = "https://yo1frenchtoast.github.io/tr8-re/";
const REPO = "https://github.com/yo1frenchtoast/tr8-re";
const ABOUT = {
  en: "Unofficial mods for the Roland TR-8 (not the TR-8S): motion recording, polyrhythm, 8-bar chain, conditional trigs, solo, hidden effects. Free, built in your browser.",
  fr: "Mods non officiels pour la Roland TR-8 (pas la TR-8S) : motion, polyrythmie, chaîne de 8 mesures, trigs conditionnels, solo, effets cachés. Gratuit, dans le navigateur.",
};
const read = (name) => { try { return readFileSync(new URL(name, SITE), "utf8"); } catch { return ""; } };
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const manifest = JSON.parse(read("patches.json"));

function between(html, name, text) {
  const re = new RegExp(`(<!-- ${name}:start[^>]*-->)[\\s\\S]*?(<!-- ${name}:end -->)`);
  if (!re.test(html)) throw new Error(`no ${name} block in index.html`);
  return html.replace(re, (_, a, b) => `${a}${text}${b}`);
}

function meta(lang, title) {
  const url = lang === "fr" ? `${HOME}fr/` : HOME;
  const data = { "@context": "https://schema.org", "@type": "WebApplication", name: "TR-8 Mod Flasher", url,
    description: ABOUT[lang], inLanguage: lang, applicationCategory: "MultimediaApplication", operatingSystem: "Any",
    isAccessibleForFree: true, softwareVersion: manifest.release, license: `${REPO}/blob/main/LICENSE`, sameAs: REPO };
  return `
<meta name="description" content="${esc(ABOUT[lang])}">
<link rel="canonical" href="${url}">
<link rel="alternate" hreflang="en" href="${HOME}">
<link rel="alternate" hreflang="fr" href="${HOME}fr/">
<link rel="alternate" hreflang="x-default" href="${HOME}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="TR-8 Mod Flasher">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(ABOUT[lang])}">
<meta property="og:url" content="${url}">
<meta property="og:locale" content="${lang === "fr" ? "fr_FR" : "en_US"}">
<meta property="og:image" content="${HOME}og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">${JSON.stringify(data).replace(/</g, "\\u003c")}</script>
`;
}

// The same list as renderMods() in site/app.js, which replaces it. The credits are in it.
function mods(lang) {
  const m = MSG[lang], out = [], all = Object.values(manifest.patches).filter((p) => p.provides.length === 1);
  const one = (p) => {
    const credits = (p.credits ?? []).map((c) =>
      `<span>${esc(c.role[lang])} <a href="https://github.com/${esc(c.login)}">${esc(c.name)}</a></span>`).join("");
    return `<div class="mod"><div class="mod-pick"><span class="mod-title">${esc(p.title[lang])}`
      + (p.news ? ` <span class="mod-new">${esc(m.isNew(p.news[lang]))}</span>` : "") + "</span>"
      + `<span class="mod-short">${esc(p.short[lang])}</span></div><div class="mod-extra">`
      + (credits ? `<span class="mod-credit">${credits}</span>` : "")
      + `<details><summary>${esc(m.more)}</summary><p class="mod-text">${esc(p.text[lang])}</p>`
      + `<a class="mod-doc" href="${REPO}/blob/main/${esc(p.doc)}">${esc(m.doc)} →</a></details></div></div>`;
  };
  for (const state of Object.keys(m.about)) {
    const list = all.filter((p) => (p.status in m.about ? p.status : "untested") === state);
    if (!list.length) continue;
    out.push(`<h3 class="mods-state ${state}">${esc(m[state])}<small>${esc(m.about[state])}</small></h3>`);
    const groups = Object.keys(m.family).map((f) => [f, list.filter((p) => p.family === f)]).filter(([, l]) => l.length);
    for (const [f, l] of groups) {
      if (groups.length > 1) out.push(`<h4 class="mods-family">${esc(m.family[f])}</h4>`);
      out.push(...l.map(one));
    }
  }
  return `\n${out.join("\n")}\n`;
}

function french(html) {
  const used = new Set();
  let fr = html.replace(/(<(\w+)[^>]*\sdata-i18n="([^"]+)"[^>]*>)([^<]*)(<\/\2>)/g, (_, open, tag, key, text, close) => {
    if (!(key in FR)) throw new Error(`no French text for ${key}`);
    used.add(key);
    return open + esc(FR[key]).replace(/&quot;/g, '"') + close;
  });
  const keys = [...html.matchAll(/data-i18n="([^"]+)"/g)].map((k) => k[1]);
  const missed = keys.filter((k) => !used.has(k));
  if (missed.length) throw new Error(`not translated in the page: ${missed.join(", ")}`);
  fr = fr.replace('<html lang="en">', '<html lang="fr">')
    .replace('href="style.css"', 'href="../style.css"').replace('src="app.js"', 'src="../app.js"')
    .replace('<a href="./" data-lang="en"', '<a href="../" data-lang="en"').replace('<a href="./fr/" data-lang="fr"', '<a href="./" data-lang="fr"')
    .replace('<a href="../../" data-i18n="beta.back"', '<a href="../../../" data-i18n="beta.back"');
  return between(between(fr, "meta", meta("fr", FR["meta.title"])), "mods", mods("fr"));
}

const source = read("index.html");
const title = source.match(/<title[^>]*>([^<]*)</)[1];
const en = between(between(source, "meta", meta("en", title)), "mods", mods("en"));
const links = `<xhtml:link rel="alternate" hreflang="en" href="${HOME}"/><xhtml:link rel="alternate" hreflang="fr" href="${HOME}fr/"/>`;
const files = {
  "index.html": en,
  "fr/index.html": french(en),
  "sitemap.xml": `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
<url><loc>${HOME}</loc>${links}</url>
<url><loc>${HOME}fr/</loc>${links}</url>
</urlset>
`,
};
const old = Object.entries(files).filter(([name, text]) => read(name) !== text).map(([name]) => name);
if (process.argv.includes("--check")) {
  for (const name of Object.keys(files)) console.log(`${old.includes(name) ? "FAIL" : "PASS"} site/${name} is up to date`);
  console.log(old.length ? "FAILED: run node tools/site_pages.mjs" : "ALL PASS");
  process.exit(old.length ? 1 : 0);
}
mkdirSync(new URL("fr/", SITE), { recursive: true });
for (const name of old) writeFileSync(new URL(name, SITE), files[name]);
console.log(old.length ? `written: ${old.map((n) => `site/${n}`).join(", ")}` : "up to date");
