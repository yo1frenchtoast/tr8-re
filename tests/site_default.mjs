// Check the web flasher's mod selection (site/app.js): the mods ticked when the page opens can be
// built together (v1.6 ticked all the tested ones, which do not all combine: the build button
// stayed off, issue #8), and a choice that cannot be built says why.
//
//   node tests/site_default.mjs
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../site/app.js", import.meta.url), "utf8");
const part = (a, b) => src.slice(src.indexOf(a), src.indexOf(b));
const manifest = JSON.parse(readFileSync(new URL("../site/patches.json", import.meta.url)));
const make = new Function("manifest", "beta", "ticked", "page", `
  let lang = page.lang; const input = page.input;
  const $ = () => ({ checked: page.accept });
  ${part("const MSG =", "const REPO =")}
  ${part("function features()", "function checked()")}
  const checked = () => ticked.slice();
  ${part("function patchFor(", "function renderWhy()")}
  return { defaultMods, patchFor, whyNot, culprits };`);
const ready = { lang: "en", input: true, accept: true };
let fails = 0;
const check = (what, ok, got) => { fails += !ok; console.log(`${ok ? "PASS" : "FAIL"} ${what}: ${JSON.stringify(got)}`); };

const def = make(manifest, null, [], ready).defaultMods();
check("the mods ticked at first can be built", Boolean(make(manifest, null, def, ready).patchFor(def)), def);
check("then the build button is on", make(manifest, null, def, ready).whyNot() === "", make(manifest, null, def, ready).whyNot());
for (const f of Object.values(manifest.patches).filter((p) => p.provides.length === 1).map((p) => p.provides[0])) {
  const d = make(manifest, { features: [f] }, [], ready).defaultMods();
  check(`beta page of ${f}: ticked and can be built`, d.includes(f) && Boolean(make(manifest, null, d, ready).patchFor(d)), d);
}
for (const lang of ["en", "fr"]) {
  const all = Object.values(manifest.patches).filter((p) => p.provides.length === 1).map((p) => p.provides[0]);
  const m = make(manifest, null, all, { ...ready, lang });
  check(`${lang}: all the mods ticked: built, or a reason is shown`, Boolean(m.patchFor(all)) === (m.whyNot() === ""), m.whyNot());
  for (const [what, sel, page] of [["no mod", [], {}], ["no file", def, { input: null }], ["box not ticked", def, { accept: false }]]) {
    const w = make(manifest, null, sel, { ...ready, lang, ...page }).whyNot();
    check(`${lang}: ${what}: a reason is shown`, w !== "", w);
  }
}
// The message names the mod that does not combine, not the others (owner's report, 2026-12-12).
for (const [sel, want] of [[[...def, "efx"], ["efx"]], [["efx", "motion"], ["efx"]], [[...def, "efx", "fxcc"], ["efx", "fxcc"]], [def, []]]) {
  const m = make(manifest, null, sel, ready);
  const c = m.culprits(), ok = m.patchFor(sel) ? c.length === 0 : c.join() === want.join();
  check(`${sel.join(" + ")}: the cause`, ok, c);
}
console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
