// Check the web flasher's mod selection (site/app.js): the mods ticked when the page opens can be
// built together (v1.6 ticked all the tested ones, which do not all combine: the build button
// stayed off, issue #8), and a choice that cannot be built says why.
//
//   node tests/site_default.mjs
import { readFileSync } from "node:fs";
import { MSG } from "../site/i18n.js";

const src = readFileSync(new URL("../site/app.js", import.meta.url), "utf8");
const part = (a, b) => src.slice(src.indexOf(a), src.indexOf(b));
const manifest = JSON.parse(readFileSync(new URL("../site/patches.json", import.meta.url)));
const makeWith = new Function("MSG", "manifest", "beta", "ticked", "page", `
  let lang = page.lang; const input = page.input;
  const $ = () => ({ checked: page.accept });
  ${part("function features()", "function checked()")}
  const titlesOf = (s) => MSG[lang][s] && MSG[lang].about[s];
  const checked = () => ticked.slice();
  ${part("function patchesFor(", "function renderWhy()")}
  return { defaultMods, patchesFor, whyNot, culprits, sections, families, keeping, titlesOf, STATES, MSG };`);
const make = (...a) => makeWith(MSG, ...a);
const ready = { lang: "en", input: true, accept: true };
let fails = 0;
const check = (what, ok, got) => { fails += !ok; console.log(`${ok ? "PASS" : "FAIL"} ${what}: ${JSON.stringify(got)}`); };

const def = make(manifest, null, [], ready).defaultMods();
check("the mods ticked at first can be built", Boolean(make(manifest, null, def, ready).patchesFor(def)), def);
check("then the build button is on", make(manifest, null, def, ready).whyNot() === "", make(manifest, null, def, ready).whyNot());
for (const f of Object.values(manifest.patches).filter((p) => p.provides.length === 1).map((p) => p.provides[0])) {
  const d = make(manifest, { features: [f] }, [], ready).defaultMods();
  check(`beta page of ${f}: ticked and can be built`, d.includes(f) && Boolean(make(manifest, null, d, ready).patchesFor(d)), d);
}
for (const lang of ["en", "fr"]) {
  const all = Object.values(manifest.patches).filter((p) => p.provides.length === 1).map((p) => p.provides[0]);
  const m = make(manifest, null, all, { ...ready, lang });
  check(`${lang}: all the mods ticked: built, or a reason is shown`, Boolean(m.patchesFor(all)) === (m.whyNot() === ""), m.whyNot());
  for (const [what, sel, page] of [["no mod", [], {}], ["no file", def, { input: null }], ["box not ticked", def, { accept: false }]]) {
    const w = make(manifest, null, sel, { ...ready, lang, ...page }).whyNot();
    check(`${lang}: ${what}: a reason is shown`, w !== "", w);
  }
}
// Several add-ons build together (the fewest patches: efx + fxcc is efx-fxcc), and an add-on that
// excludes a feature (motion2 and motion v1, same hook sites) is refused, and named as the cause.
const full = ["poly", "chain", "cond", "kitlink", "kitlock"];
for (const [sel, want] of [
  [[...full, "efx", "fxcc", "motion2"], ["poly-chain-cond-kitlink-kitlock", "efx-fxcc", "motion2"]],
  [["efx", "motion2"], ["efx", "motion2"]],
  [["motion2"], ["motion2"]],
  [["motion", "motion2"], null],
  [["motion", "poly", "efx", "fxcc", "motion2"], null],
]) {
  const got = make(manifest, null, sel, ready).patchesFor(sel);
  check(`${sel.join(" + ")}: patches`, JSON.stringify(got) === JSON.stringify(want), got);
}
for (const lang of ["en", "fr"]) {
  const sel = ["motion", "poly", "motion2"], m = make(manifest, null, sel, { ...ready, lang });
  check(`${lang}: motion + poly + motion2: motion2 is the cause, and a reason is shown`,
    m.culprits().join() === "motion2" && m.whyNot() !== "", [m.culprits(), m.whyNot()]);
}
// The list is split by state: every mod once, tested first, no empty section, an unknown state last.
for (const lang of ["en", "fr"]) {
  const m = make(manifest, null, [], { ...ready, lang }), sec = m.sections();
  const n = Object.values(manifest.patches).filter((p) => p.provides.length === 1).length;
  check(`${lang}: sections by state`, sec[0][0] === "tested" && sec.every(([, l]) => l.length)
    && new Set(sec.flatMap(([, l]) => l.map(([k]) => k))).size === n && sec.flatMap(([, l]) => l).length === n
    && m.STATES.every((s) => m.titlesOf(s)), sec.map(([s, l]) => [s, l.length]));
}
{
  const odd = { ...manifest, patches: { ...manifest.patches, solo: { ...manifest.patches.solo, status: "new" } } };
  const last = make(odd, null, [], ready).sections().at(-1);
  check("a mod with an unknown state is shown as not tested", last[0] === "untested" && last[1][0][0] === "solo", last[0]);
}
// The compact list: every mod has a family that is shown and one short sentence in each language.
{
  const m = make(manifest, null, [], ready);
  for (const [n, p] of m.sections().flatMap(([, l]) => l)) {
    const ok = ["en", "fr"].every((l) => p.short?.[l]?.length > 0 && p.short[l].length <= 90 && m.MSG[l].family[p.family])
      && m.families([[n, p]]).length === 1;
    check(`${n}: a family and a short sentence, EN and FR`, ok, [p.family, p.short?.en]);
  }
  // "Tick all compatible mods": what is ticked stays, and the result can be built.
  const all = Object.values(manifest.patches).filter((p) => p.provides.length === 1).map((p) => p.provides[0]);
  for (const [sel, out] of [[[], "motion2"], [["motion2"], "motion"], [["poly", "motion"], "motion2"]]) {
    const got = m.keeping(sel, all);
    check(`tick all from "${sel.join(" + ")}": all but ${out}`, got.length === new Set(got).size && got.length === all.length - 1
      && !got.includes(out) && Boolean(m.patchesFor(got)), got.length);
  }
}
// The conflict logic, also on a v1.6-like list, where the hidden types and the effects by CC combine with nothing else.
// The message names the mod that does not combine, not the others (owner's report, 2026-12-12).
// Only the mods of v1.6: a later one would change which mods combine with less than half of the others.
const LATER = ["motion2", "solo", "fxfocus", "usbmidi", "fmbd", "fmsd", "fmrs", "fmhh", "fmcy", "fmtom"];
const v16 = { ...manifest, patches: Object.fromEntries(Object.entries(manifest.patches)
  .filter(([, p]) => !p.provides.some((f) => LATER.includes(f)))
  .map(([n, p]) => [n, p.group === "addon" ? { ...p, group: "cave" } : p])) };
const old = make(v16, null, [], ready).defaultMods();
check("v1.6-like list: the mods ticked at first can be built", Boolean(make(v16, null, old, ready).patchesFor(old)), old);
for (const [sel, want] of [[[...old, "efx"], ["efx"]], [["efx", "motion"], ["efx"]], [[...old, "efx", "fxcc"], ["efx", "fxcc"]], [old, []]]) {
  const c = make(v16, null, sel, ready).culprits(), ok = c.join() === want.join();
  check(`${sel.join(" + ")}: the cause`, ok, c);
}
console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
