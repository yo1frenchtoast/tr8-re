// Check the web flasher's choice of patches for the ticked mods (pickPatches in site/app.js): the
// entry whose features are the ticked ones, plus the add-on (group "addon") of the ticked add-on
// features, and whether the build has the efx-pick table.
//
//   node tests/site_pick.mjs
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../site/app.js", import.meta.url), "utf8");
const body = src.slice(src.indexOf("function patchesFor("), src.indexOf("// The features that can be built together"));
const manifest = JSON.parse(readFileSync(new URL("../site/patches.json", import.meta.url)));
let sel = [];
const { pickPatches, hasPick } = new Function("manifest", "checked", body + "; return { pickPatches, hasPick };")(
  manifest, () => sel.slice());
let fails = 0;
const cases = [
  [["motion", "poly", "chain", "cond", "kitlink", "kitlock", "efx", "fxcc"],
   ["motion-poly-chain-cond-kitlink-kitlock", "efx-fxcc"], true],
  [["motion", "efx"], ["motion", "efx"], true],
  [["poly", "fxcc"], ["poly", "fxcc"], false],
  [["efx", "fxcc"], ["efx-fxcc"], true],
  [["motion", "poly"], ["motion-poly"], false],
  [[], null, false],
];
for (const [ticked, want, pick] of cases) {
  sel = ticked;
  const got = pickPatches();
  const ok = JSON.stringify(got) === JSON.stringify(want) && hasPick(got) === pick;
  fails += !ok;
  console.log(`${ok ? "PASS" : "FAIL"} ${ticked.join(" + ") || "nothing"} -> ${JSON.stringify(got)}${ok ? "" : `  want ${JSON.stringify(want)}`}`);
}
console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
