// Check the web flasher's choice of patches for the ticked mods (pickPatches in site/app.js): the
// entry whose features are the ticked ones, plus the add-on (group "addon") of the ticked add-on
// features, and whether the build has the efx-pick table. Then the "Keep" button of a conflict: it
// removes only the mods in conflict (before 2026-12-21 it removed every other ticked mod).
//
//   node tests/site_pick.mjs
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../site/app.js", import.meta.url), "utf8");
const body = src.slice(src.indexOf("function patchesFor("), src.indexOf("// The mods ticked when the page opens"));
const manifest = JSON.parse(readFileSync(new URL("../site/patches.json", import.meta.url)));
let sel = [];
const { pickPatches, hasPick, patchesFor, keeping } = new Function("manifest", "checked", body + "; return { pickPatches, hasPick, patchesFor, keeping };")(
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
const all = [...new Set(Object.values(manifest.patches).flatMap((p) => p.provides))];
const without = (f) => all.filter((g) => g !== f);
for (const [name, wanted, ticked, want] of [
  ["keep motion2, every mod ticked: only motion goes", ["motion2"], all, without("motion")],
  ["keep motion, every mod ticked: only motion2 goes", ["motion"], all, without("motion2")],
  ["keep motion2 with motion alone", ["motion2"], ["motion", "motion2"], ["motion2"]],
]) {
  const got = keeping(wanted, ticked);
  const ok = JSON.stringify(got) === JSON.stringify(want) && patchesFor(got) !== null;
  fails += !ok;
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${ok ? "" : `: ${JSON.stringify(got)}  want ${JSON.stringify(want)}`}`);
}
console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
