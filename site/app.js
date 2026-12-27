import { build, extractUpdate } from "./tr8patch.js";
import { TUTORIALS } from "./tutorials.js";
import { createPlayer } from "./panel.js";
import { SCENES } from "./scenes.js";
import { FR, MSG } from "./i18n.js";

// The documents of a beta are on its own branch, not on main.
const BRANCH = /\/beta\/([a-z0-9-]+)\//.exec(location.pathname);
const REPO = `https://github.com/yo1frenchtoast/tr8-re/blob/${BRANCH ? `beta/${BRANCH[1]}` : "main"}/`;

// The delay types 0-16 for the pad picker of the hidden delay types (table "efx-pick" of the
// efx patch, docs/EFX.md). 0-7: Roland's names; 8-16: heard on a unit, then measured from its
// USB audio with TIME and FEEDBACK swept (docs/EFX.md, "Measured with the knobs").
const DELAY_TYPES = [
  ["One Head Tape", "One Head Tape"], ["Three Head Tape", "Three Head Tape"],
  ["Digital Single Delay", "Digital Single Delay"], ["Digital Pan Delay", "Digital Pan Delay"],
  ["Reverse Single Delay", "Reverse Single Delay"], ["Reverse Pan Delay", "Reverse Pan Delay"],
  ["Stereo Flanger", "Stereo Flanger"], ["Bit Crusher", "Bit Crusher"],
  ["Band-reject filter", "Filtre coupe-bande"], ["Flanger (second variant)", "Flanger (deuxième variante)"],
  ["Short delay: comb to echo", "Delay court : du peigne à l'écho"], ["Phaser, fixed", "Phaser, fixe"],
  ["Unclear: tremolo or low-pass?", "Pas clair : trémolo ou passe-bas ?"], ["Distortion", "Distorsion"],
  ["LFO filter", "Filtre à LFO"], ["Low-pass filter with gain", "Filtre passe-bas avec gain"],
  ["Resonant high-pass on the whole mix", "Passe-haut résonant sur tout le mix"],
];
const KNOBS = {   // what TIME and FEEDBACK do, heard or measured (docs/EFX.md)
  8: ["TIME moves the cut band, LEVEL = dry/wet", "TIME déplace la bande coupée, LEVEL = sec/mouillé"],
  9: ["FEEDBACK = resonance, high TIME = more bass, wider", "FEEDBACK = résonance, TIME haut = plus de graves, plus large"],
  10: ["TIME = delay length, FEEDBACK = repeats", "TIME = longueur du delay, FEEDBACK = répétitions"],
  11: ["TIME and FEEDBACK change little", "TIME et FEEDBACK changent peu"], 13: ["TIME = gain, FEEDBACK = high-pass", "TIME = gain, FEEDBACK = passe-haut"],
  14: ["TIME = LFO rate, FEEDBACK = cutoff", "TIME = vitesse du LFO, FEEDBACK = coupure"],
  15: ["TIME = cutoff, FEEDBACK = gain", "TIME = coupure, FEEDBACK = gain"],
  16: ["TIME = cutoff, FEEDBACK = resonance", "TIME = coupure, FEEDBACK = résonance"],
};
const PICK_DEFAULT = [8, 9, 10, 11, 13, 14, 15, 16];
let pick = PICK_DEFAULT.slice();
try {
  const saved = JSON.parse(localStorage.getItem("efx-pick"));
  if (Array.isArray(saved) && saved.length === 8 && saved.every((v) => Number.isInteger(v) && v >= 0 && v <= 16)) pick = saved;
} catch { /* storage blocked or bad value */ }

// tr8patch.js reports in English (it is shared with tests/site_check.mjs). Its messages are
// translated here; the technical lines (sections, addresses, sites) stay as they are.
const FR_MSG = [
  [/^input: TR-8 v1\.61 TR8_UPD\.BIN, all checks OK$/, "entrée : TR8_UPD.BIN de TR-8 v1.61, toutes les vérifications sont OK"],
  [/^compressing the application\.\.\.$/, "compression de l'application..."],
  [/^output checked: trailer and module sums OK$/, "sortie vérifiée : fin de fichier et sommes des modules OK"],
  [/^file too small: not a TR-8 TR8_UPD\.BIN$/, "fichier trop petit : ce n'est pas un TR8_UPD.BIN de TR-8"],
  [/^unexpected trailer: not a TR-8 v1\.61 TR8_UPD\.BIN$/, "fin de fichier inattendue : ce n'est pas un TR8_UPD.BIN de TR-8 v1.61"],
  [/^module at (0x[0-9a-f]+): byte-sum is wrong \(corrupted file\)$/, "module en $1 : somme de contrôle fausse (fichier corrompu)"],
  [/^unsupported application "(.*)": only system v(.+) is supported$/, "application non prise en charge « $1 » : seul le système v$2 est pris en charge"],
  [/^the application does not match the official v1\.61 \(already patched, or another version\)$/,
   "l'application ne correspond pas à la v1.61 officielle (fichier déjà modifié, ou autre version)"],
  [/^unexpected bytes at (0x[0-9a-f]+) \(patches cannot be combined\?\)$/, "octets inattendus en $1 (patches incompatibles ?)"],
  [/^payload (.+) outside the free regions$/, "payload $1 en dehors des zones libres"],
  [/^payload (.+) overlaps a protected range$/, "payload $1 sur une zone protégée"],
  [/^internal error: compressor round trip failed$/, "erreur interne : la recompression a échoué"],
  [/^patched application too big$/, "application modifiée trop grande"],
  [/^unknown patch (.+)$/, "patch inconnu $1"],
  [/^(.+): give (\d+) values from (\d+) to (\d+)$/, "$1 : il faut $2 valeurs de $3 à $4"],
  [/^(.+): the table is not in the payload$/, "$1 : la table n'est pas dans le payload"],
  [/^these patches use the same free memory and cannot be combined$/, "ces patches utilisent la même mémoire libre et ne peuvent pas être combinés"],
  [/^zip file not readable$/, "fichier zip illisible"],
  [/^zip compression method not supported$/, "méthode de compression du zip non prise en charge"],
  [/^no TR8_UPD\.BIN inside this zip$/, "aucun TR8_UPD.BIN dans ce zip"],
];
function tr(text) {
  if (lang !== "fr") return text;
  for (const [re, fr] of FR_MSG) if (re.test(text)) return text.replace(re, fr);
  return text;
}

const $ = (id) => document.getElementById(id);
// There is one page per language, for search engines and links: index.html (English) and
// fr/index.html, written from it by tools/site_pages.mjs. Both run this file, and a language button
// changes the texts and the address in place, so that the ticked mods and the file stay.
const BASE = new URL("./", import.meta.url);
const PAGE_LANG = document.documentElement.lang;
const EN = {};
const readEnglish = (doc) => doc.querySelectorAll("[data-i18n]").forEach((el) => (EN[el.dataset.i18n] = el.textContent));
if (PAGE_LANG === "en") readEnglish(document);
document.querySelectorAll('a[href^="."]').forEach((a) => { a.href = a.href; });   // absolute: the address changes

// A beta build is the web flasher of a beta/<name> branch, published under beta/<name>/
// (tools/assemble_pages.py). Its beta.json names it; the stable page lists beta/index.json.
const IS_BETA = /\/beta\/[^/]+\/?(fr\/)?(index\.html)?$/.test(location.pathname);
let beta = null, betas = [];
let lang = "en", manifest = null, input = null, fileName = "", output = null, guideTab = null;
let dropError = null;      // last file error, in English (translated when shown)
const logLines = [];       // build log: { text, cls }; text is English or a function of the language
if (PAGE_LANG === "fr") lang = "fr";
else try { lang = localStorage.getItem("lang") || (navigator.language.startsWith("fr") ? "fr" : "en"); } catch { /* storage blocked */ }

function setLang(l) {
  lang = l;
  document.documentElement.lang = l;
  history.replaceState(null, "", new URL(l === "fr" ? "fr/" : "./", BASE).pathname + location.search + location.hash);
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const k = el.dataset.i18n;
    el.textContent = (l === "fr" ? FR[k] : EN[k]) ?? EN[k];
  });
  document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-current", String(b.dataset.lang === l)));
  renderMods();
  renderPick();
  renderBeta();
  renderGuide();
  showDrop();
  renderLog();
  renderWhy();
}

function showDrop() {
  if (input) $("drop-text").textContent = `${fileName} · ${MSG[lang].loaded}`;
  else if (dropError) $("drop-text").textContent = tr(dropError);
}

// One card per feature (patches that give a single feature). The build uses the
// patch whose features are exactly the checked ones (motion + poly -> motion-poly), plus the
// add-ons (group "addon": efx, fxcc, motion2, solo, fxfocus, fmbd) that give the checked add-on features: an add-on has
// its own part of the add-on region (fmbd: the place of a stock sound) and combines with every patch, unless it "excludes" a feature.
function features() {
  return Object.entries(manifest.patches).filter(([, p]) => p.provides.length === 1);
}

// The states of the mods, in the order of their sections in the list ("status" in
// tools/build_site.py). A section without mods is not shown; an unknown state counts as untested.
const STATES = ["tested", "experimental", "untested"];
function stateOf(p) {
  return STATES.includes(p.status) ? p.status : "untested";
}
// The families of mods, in the order of the list ("family", LINES in tools/build_site.py).
const FAMILIES = ["seq", "kit", "fx", "live", "snd"];
function families(list) {
  return FAMILIES.map((f) => [f, list.filter(([, p]) => p.family === f)]).filter(([, l]) => l.length);
}
function sections() {
  return STATES.map((s) => [s, features().filter(([, p]) => stateOf(p) === s)]).filter(([, list]) => list.length);
}

function checked() {
  return [...$("mods").querySelectorAll("input:checked")].map((i) => i.value);
}

// The patches that build these features, as a list: one build for the mods, then the add-ons
// (the fewest that give the add-on features: efx + fxcc -> efx-fxcc, whose code shares one part of
// the region). null = none, or a feature that a chosen patch excludes (motion2 and motion).
function patchesFor(feats) {
  if (!feats.length) return null;
  const all = Object.entries(manifest.patches);
  const addonFeat = new Set(all.filter(([, p]) => p.group === "addon").flatMap(([, p]) => p.provides));
  const key = (fs) => [...fs].sort().join("+");
  const base = feats.filter((f) => !addonFeat.has(f)), extra = feats.filter((f) => addonFeat.has(f));
  const baseName = base.length ? all.find(([, p]) => p.group !== "addon" && key(p.provides) === key(base))?.[0] : null;
  if (base.length && !baseName) return null;
  // Add-ons that cover the remaining features, the ones with the most features first.
  const addons = all.filter(([, p]) => p.group === "addon").sort(([, a], [, b]) => b.provides.length - a.provides.length);
  const cover = (left) => {
    if (!left.length) return [];
    for (const [n, p] of addons) {
      if (!p.provides.every((f) => left.includes(f))) continue;
      const rest = cover(left.filter((f) => !p.provides.includes(f)));
      if (rest) return [n, ...rest];
    }
    return null;
  };
  const extraNames = cover(extra);
  if (!extraNames) return null;
  const names = [baseName, ...extraNames].filter(Boolean);
  const provided = names.flatMap((n) => manifest.patches[n].provides);
  if (names.some((n) => (manifest.patches[n].excludes || []).some((f) => provided.includes(f)))) return null;
  return names;
}

function pickPatches() {
  return patchesFor(checked());
}

// The efx-pick table of the build, if one of its patches has it.
function hasPick(names) {
  return Boolean(names && names.some((n) => manifest.patches[n].tables?.["efx-pick"]));
}

// The features that can be built together, taken in order: each one is kept if a patch exists for
// it with those kept before it.
function buildable(feats) {
  return feats.reduce((kept, f) => (patchesFor([...kept, f]) ? [...kept, f] : kept), []);
}

// The ticked mods that stay when the user keeps the mods "wanted": those, then every other ticked
// mod that can still be built with them. Only the mods in conflict go.
function keeping(wanted, sel) {
  const kept = buildable([...wanted, ...sel.filter((f) => !wanted.includes(f))]);
  return sel.filter((f) => kept.includes(f));
}

// The mods ticked when the page opens: the tested ones, and on a beta page the beta's own first.
// Always a set that can be built (v1.6 ticked mods that do not combine: the build button stayed
// off for every visitor, issue #8).
function defaultMods() {
  const isBeta = (f) => Boolean(beta?.features?.includes(f));
  const feats = features().filter(([, p]) => p.status === "tested" || isBeta(p.provides[0])).map(([, p]) => p.provides[0]);
  return buildable([...feats.filter(isBeta), ...feats.filter((f) => !isBeta(f))]);
}

function titles(feats) {
  return features().filter(([, p]) => feats.includes(p.provides[0])).map(([, p]) => p.title[lang]).join(", ");
}

// The features that a mod can be built with, and whether they are less than half of the others:
// the card of such a mod says so, and a conflict names it as the cause.
function partners(f) {
  return features().map(([, p]) => p.provides[0]).filter((g) => g !== f && patchesFor([f, g]));
}
function isLimited(f) {
  return partners(f).length < (features().length - 1) / 2;
}

// The ticked mods that stop the build, [] when the ticked mods can be built.
function culprits() {
  const sel = checked();
  if (!sel.length || patchesFor(sel)) return [];
  const limited = sel.filter(isLimited);
  if (limited.length && limited.length < sel.length) return limited;
  const kept = buildable(sel);
  return sel.filter((f) => !kept.includes(f));
}

// Why the build button is off, or "" when it is on.
function whyNot() {
  const m = MSG[lang], sel = checked();
  if (!sel.length) return m.needMod;
  const bad = culprits();
  if (bad.length) return m.conflict(titles(bad), bad.length);
  if (!input) return m.needFile;
  return $("accept").checked ? "" : m.needAccept;
}

function renderWhy() {
  if (!manifest) return;
  const why = whyNot();
  $("why").textContent = why;
  $("why").hidden = !why;
  // A conflict: one button per way out.
  const bad = culprits(), m = MSG[lang];
  const way = (text, keep) => {
    const b = el("button", "btn small", text);
    b.type = "button";
    b.addEventListener("click", () => tick(checked().filter(keep)));
    return b;
  };
  const stay = bad.length ? keeping(bad, checked()) : [], gone = checked().filter((f) => !stay.includes(f));
  const ways = () => (bad.length ? [way(m.keep(titles(bad.filter((f) => stay.includes(f))), titles(gone)), (f) => stay.includes(f)),
    way(m.drop(titles(bad)), (f) => !bad.includes(f))] : []);
  $("ways").hidden = !bad.length;
  $("ways").replaceChildren(...ways());
  // The same on the card itself: the user sees the conflict where they tick.
  const sel = checked();
  for (const i of $("mods").querySelectorAll("input")) {
    const card = i.closest(".mod"), box = card.querySelector(".mod-clash"), on = bad.includes(i.value);
    card.classList.toggle("clash", on);
    box.hidden = !on;
    box.replaceChildren(...(on ? [el("span", null, m.clash(titles(sel.filter((f) => f !== i.value && !patchesFor([f, i.value]))))),
      el("span", "ways", ...ways())] : []));
  }
  $("build").disabled = Boolean(why);
  $("mods-count").textContent = m.count(sel.length, features().length);
}

// Tick these mods and no other.
function tick(feats) {
  $("mods").querySelectorAll("input").forEach((i) => { i.checked = feats.includes(i.value); });
  refresh();
}
// "All": what is ticked stays, then every mod that can still be built with it.
$("mods-all").addEventListener("click", () => {
  if (manifest) tick(keeping(checked(), features().map(([, p]) => p.provides[0])));
});
$("mods-none").addEventListener("click", () => { if (manifest) tick([]); });

function renderMods() {
  if (!manifest) return;
  const box = $("mods"), sel = box.children.length ? checked() : defaultMods();
  box.replaceChildren();
  for (const [state, list] of sections()) {
    const head = el("h3", `mods-state ${state}`, MSG[lang][state]);
    head.append(el("small", null, MSG[lang].about[state]));
    box.append(head);
    const groups = families(list);
    for (const [f, mods] of groups) {              // a section with one family needs no subtitle
      if (groups.length > 1) box.append(el("h4", "mods-family", MSG[lang].family[f]));
      box.append(...mods.map(([, p]) => modCard(p, sel)));
    }
  }
}

// The mods whose details are unfolded, kept across redraws (change of language).
const unfolded = new Set();

function modCard(p, sel) {
  const card = $("mod-card").content.firstElementChild.cloneNode(true);
  const cb = card.querySelector("input");
  cb.value = p.provides[0];
  cb.checked = sel.includes(cb.value);
  cb.addEventListener("change", () => {
    if (cb.checked) guideTab = cb.value;          // show the tutorial of the mod just ticked
    refresh();
  });
  card.querySelector(".mod-title").textContent = p.title[lang];
  if (p.news) card.querySelector(".mod-title").append(" ", el("span", "mod-new", MSG[lang].isNew(p.news[lang])));
  card.querySelector(".mod-short").textContent = p.short[lang];
  card.querySelector(".mod-text").textContent = p.text[lang];
  const more = card.querySelector(".mod-more"), toggle = card.querySelector(".mod-toggle");
  more.id = `more-${cb.value}`;
  toggle.setAttribute("aria-controls", more.id);
  const fold = () => {
    const open = unfolded.has(cb.value);
    more.hidden = !open;
    toggle.textContent = MSG[lang][open ? "less" : "more"];
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", `${toggle.textContent}: ${p.title[lang]}`);
  };
  toggle.addEventListener("click", () => {
    if (!unfolded.delete(cb.value)) unfolded.add(cb.value);
    fold();
  });
  fold();
  const limit = card.querySelector(".mod-limit");
  limit.hidden = !isLimited(cb.value);
  limit.textContent = MSG[lang].onlyWith(titles(partners(cb.value)));
  const credit = card.querySelector(".mod-credit");
  for (const c of p.credits ?? []) {
    const who = el("a", null, c.name);
    who.href = `https://github.com/${c.login}`;
    who.target = "_blank";
    who.rel = "noopener";
    credit.append(el("span", null, `${c.role[lang]} `, who));
    credit.hidden = false;
  }
  const doc = card.querySelector(".mod-doc");
  doc.href = REPO + p.doc;
  doc.textContent = `${MSG[lang].doc} →`;
  return card;
}

// The pad picker is shown when the build has the "efx-pick" table (the hidden delay types).
function renderPick() {
  const show = Boolean(manifest && hasPick(pickPatches()));
  $("pick").hidden = !show;
  if (!show) return;
  const i = lang === "fr" ? 1 : 0;
  $("pick-pads").replaceChildren(...pick.map((t, k) => {
    const sel = el("select");
    sel.id = `pick-${k + 9}`;
    DELAY_TYPES.forEach((names, v) => {
      const o = el("option", null, `${v} · ${names[i]}`);
      o.value = String(v);
      o.selected = v === t;
      sel.append(o);
    });
    const note = el("small", null, KNOBS[t]?.[i] ?? "");
    sel.addEventListener("change", () => {
      pick[k] = Number(sel.value);
      note.textContent = KNOBS[pick[k]]?.[i] ?? "";
      savePick();
      refresh();
    });
    const lab = el("label", "pick-pad", el("span", null, `PAD ${k + 9}`), sel, note);
    return lab;
  }));
}

function savePick() {
  try { localStorage.setItem("efx-pick", JSON.stringify(pick)); } catch { /* ignore */ }
}

function issueLink(n) {
  const a = el("a", null, `${MSG[lang].issue} #${n}`);
  a.href = `https://github.com/yo1frenchtoast/tr8-re/issues/${n}`;
  a.target = "_blank";
  a.rel = "noopener";
  return a;
}

function renderBeta() {
  if (IS_BETA) {
    $("beta-banner").hidden = false;
    const what = $("beta-what");
    what.replaceChildren();
    if (beta) {
      const t = beta.title?.[lang] ?? beta.title?.en ?? "";
      what.append(`${MSG[lang].betaOf} ${lang === "fr" ? `« ${t} »` : `"${t}"`}`);
      if (beta.issue) what.append(" (", issueLink(beta.issue), ").");
      else what.append(".");
    }
    return;
  }
  $("betas").hidden = betas.length === 0;
  $("beta-ribbon").hidden = betas.length === 0;
  document.body.classList.toggle("has-ribbon", betas.length > 0);
  // A link to #betas (the ribbon, shared) lands before the list is loaded: scroll once it is shown.
  if (location.hash === "#betas" && betas.length && !renderBeta.scrolled) {
    renderBeta.scrolled = true;
    requestAnimationFrame(() => $("betas").scrollIntoView());
  }
  $("beta-list").replaceChildren(...betas.map((b) => {
    const open = el("a", "beta-open", b.title?.[lang] ?? b.name);
    open.href = new URL(`beta/${encodeURIComponent(b.name)}/`, BASE).href;
    const li = el("li", null, open, el("span", "beta-branch", b.branch));
    if (b.issue) li.append(issueLink(b.issue));
    return li;
  }));
}

// Tutorial text: [[X]] is a TR-8 button or control, {{X}} is display text. Built with DOM nodes
// (no innerHTML), so the strings stay plain text.
function rich(text) {
  const frag = document.createDocumentFragment();
  for (const part of text.split(/(\[\[.+?\]\]|\{\{.+?\}\})/)) {
    if (!part) continue;
    const m = part.match(/^\[\[(.+)\]\]$/) || part.match(/^\{\{(.+)\}\}$/);
    if (!m) { frag.append(part); continue; }
    const el = document.createElement(part[0] === "[" ? "kbd" : "samp");
    el.textContent = m[1];
    frag.append(el);
  }
  return frag;
}

function el(tag, cls, ...kids) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  e.append(...kids);
  return e;
}

// The animated tutorial of a mod (scenes.js), kept across redraws of the page so that it does not
// start again; null for a mod without one.
let player = null, playerMod = null;
function animation(mod, steps, items) {
  if (mod !== playerMod) {
    player?.destroy();
    player = null;
    playerMod = mod;
  }
  if (!SCENES[mod]) return null;
  const l = lang;
  const options = {
    labels: MSG[l].player,
    caption: (i) => rich(`${i + 1}. ${steps[i]}`),
    badge: (b) => b[l],
    onStep: (i) => items().forEach((li, k) => li.classList.toggle("now", k === i)),
  };
  if (!player) player = createPlayer(SCENES[mod], options);
  else player.relabel(options);
  return player;
}

// One tab per ticked mod, in the order of the list, right under them. The mod ticked last is
// open; a tab the user picked stays open. Nothing ticked: no tutorial.
function renderGuide() {
  if (!manifest) return;
  const sel = checked();
  const ids = sections().flatMap(([, l]) => families(l).flatMap(([, mods]) => mods)).map(([, p]) => p.provides[0]).filter((f) => TUTORIALS[f] && sel.includes(f));
  $("guide-wrap").hidden = !ids.length;
  if (!ids.length) { animation(null); return; }
  if (!ids.includes(guideTab)) guideTab = ids[0];
  const tabs = $("guide-tabs");
  tabs.replaceChildren();
  for (const id of ids) {
    const b = el("button", "tab", TUTORIALS[id][lang].tab);
    b.type = "button";
    b.id = `tab-${id}`;
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(id === guideTab));
    b.setAttribute("aria-controls", "guide");
    b.tabIndex = id === guideTab ? 0 : -1;
    b.addEventListener("click", () => { guideTab = id; renderGuide(); });
    b.addEventListener("keydown", (e) => {
      const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!d) return;
      guideTab = ids[(ids.indexOf(id) + d + ids.length) % ids.length];
      renderGuide();
      $(`tab-${guideTab}`).focus();
    });
    tabs.append(b);
  }
  const t = TUTORIALS[guideTab], c = t[lang], m = MSG[lang];
  const body = $("guide");
  body.setAttribute("aria-labelledby", `tab-${guideTab}`);
  body.replaceChildren();
  if (c.warn) body.append(el("p", "warn", rich(c.warn)));
  body.append(el("p", "intro", rich(c.intro)));
  const items = c.steps.map((s) => el("li", null, rich(s)));
  const howto = el("ol", "howto", ...items);
  const anim = animation(guideTab, c.steps, () => items);
  if (anim) {
    howto.classList.add("linked");
    items.forEach((li, i) => {                 // a click on a step shows it in the animation
      li.tabIndex = 0;
      li.addEventListener("click", () => anim.goTo(i));
      li.addEventListener("keydown", (e) => e.key === "Enter" && anim.goTo(i));
    });
    body.append(anim.el);
  }
  body.append(el("h3", null, m.first), howto);
  const table = el("div", "gestures");
  table.setAttribute("role", "table");
  const head = el("div", "g-row g-head", el("span", null, m.gesture), el("span", null, m.result));
  head.setAttribute("role", "row");
  [...head.children].forEach((x) => x.setAttribute("role", "columnheader"));
  table.append(head);
  for (const [g, r] of c.gestures) {
    const row = el("div", "g-row", el("span", "g-do", rich(g)), el("span", "g-res", rich(r)));
    row.setAttribute("role", "row");
    [...row.children].forEach((x) => x.setAttribute("role", "cell"));
    table.append(row);
  }
  body.append(el("h3", null, m.gestures), table);
  body.append(el("h3", null, m.notes), el("ul", "notes", ...c.notes.map((s) => el("li", null, rich(s)))));
  const doc = el("a", "mod-doc", `${m.fulldoc} →`);
  doc.href = REPO + t.doc;
  doc.target = "_blank";
  doc.rel = "noopener";
  body.append(el("p", "more", doc));
}

function log(text, cls) {
  logLines.push({ text, cls });
  renderLog();
}

function renderLog() {
  $("log").replaceChildren(...logLines.map(({ text, cls }) => {
    const line = document.createElement("span");
    line.textContent = (typeof text === "function" ? text() : tr(text)) + "\n";
    if (cls) line.className = cls;
    return line;
  }));
  $("log").scrollTop = $("log").scrollHeight;
}

function refresh() {
  renderGuide();
  if ($("pick").hidden !== !(manifest && hasPick(pickPatches()))) renderPick();
  output = null;
  $("download").hidden = true;
  renderWhy();
}

async function takeFile(file) {
  const drop = $("drop");
  drop.classList.remove("ok", "bad");
  logLines.length = 0;
  renderLog();
  input = null;
  dropError = null;
  try {
    input = await extractUpdate(new Uint8Array(await file.arrayBuffer()));
    fileName = file.name;
    drop.classList.add("ok");
  } catch (e) {
    drop.classList.add("bad");
    dropError = String(e.message || e);
  }
  showDrop();
  refresh();
}

async function run() {
  const names = pickPatches();
  $("build").disabled = true;
  logLines.length = 0;
  $("meter").hidden = false;
  $("meter-bar").style.width = "0";
  const what = names.flatMap((n) => manifest.patches[n].provides).join(" + ");
  log(() => `${MSG[lang].building} ${what}`);
  try {
    await new Promise((r) => setTimeout(r, 30));            // let the page repaint first
    const tables = hasPick(names) ? { "efx-pick": pick.slice() } : {};
    output = await build(input, manifest, names, {
      tables,
      log: (t) => log(t),
      progress: (f) => ($("meter-bar").style.width = `${Math.round(f * 100)}%`),
    });
    $("meter-bar").style.width = "100%";
    log(() => MSG[lang].built, "ok");
    $("download").hidden = false;
  } catch (e) {
    log(String(e.message || e), "err");
  }
  $("build").disabled = false;
}

function download() {
  const url = URL.createObjectURL(new Blob([output], { type: "application/octet-stream" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "TR8_UPD.BIN" });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

$("file").addEventListener("change", (e) => e.target.files[0] && takeFile(e.target.files[0]));
const drop = $("drop");
["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((t) => drop.addEventListener(t, () => drop.classList.remove("over")));
drop.addEventListener("drop", (e) => { e.preventDefault(); e.dataTransfer.files[0] && takeFile(e.dataTransfer.files[0]); });
$("accept").addEventListener("change", refresh);
$("pick-reset").addEventListener("click", () => { pick = PICK_DEFAULT.slice(); savePick(); renderPick(); refresh(); });
$("build").addEventListener("click", run);
$("download").addEventListener("click", download);
document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", (e) => {
  const l = b.dataset.lang;
  try { localStorage.setItem("lang", l); } catch { /* ignore */ }
  if (l === "en" && !("hero.title" in EN)) return;     // the English page did not load: follow the link
  e.preventDefault();
  setLang(l);
}));

// GitHub Pages sends max-age=600: revalidate so a new status or payload shows at once.
manifest = await (await fetch(new URL("patches.json", BASE), { cache: "no-cache" })).json();
// Optional files: a missing one (local run, no beta) only hides the beta parts.
const optional = async (name) => {
  try { const r = await fetch(new URL(name, BASE), { cache: "no-cache" }); return r.ok ? await r.json() : null; }
  catch { return null; }
};
if (IS_BETA) beta = await optional("beta.json");
else betas = (await optional("beta/index.json")) ?? [];
if (!Array.isArray(betas)) betas = [];
$("release").textContent = manifest.release ? `v${manifest.release}` : "";
if (PAGE_LANG === "fr") {
  try {
    const r = await fetch(new URL("index.html", BASE), { cache: "no-cache" });
    if (r.ok) readEnglish(new DOMParser().parseFromString(await r.text(), "text/html"));
  } catch { /* offline: the EN button follows its link */ }
}
$("mods").replaceChildren();     // the static list of tools/site_pages.mjs, for search engines
setLang(lang);
refresh();
