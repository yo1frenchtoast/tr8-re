// Check that the web flasher (site/tr8patch.js) builds the same file as tools/tr8patch.py.
//
//   node tests/site_check.mjs TR8_UPD.BIN-or-tr8_sys_v161.zip work/TR8_UPD_<name>.BIN...
//
// Each reference file name gives the patch: work/TR8_UPD_poly.BIN -> poly. Two underscores
// separate a build and its add-on: work/TR8_UPD_motion__efx_fxcc.BIN -> motion, then efx-fxcc.
// A reference may name a table after a colon, as tr8patch.py --efx-pick built it:
// work/TR8_UPD_efx_pick.BIN:efx=efx-pick=16,13,14,8,9,10,11,12 (patch efx, table efx-pick).
import { readFileSync } from "node:fs";
import { build, extractUpdate, PatchError } from "../site/tr8patch.js";

const [input, ...refs] = process.argv.slice(2);
const manifest = JSON.parse(readFileSync(new URL("../site/patches.json", import.meta.url)));
const img = await extractUpdate(new Uint8Array(readFileSync(input)));
let fails = 0;
const expect = (name, ok, detail = "") => {
  fails += !ok;
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${ok ? "" : "  " + detail}`);
};
for (const arg of refs) {
  const [ref, opt] = arg.split(":");
  let names = ref.match(/TR8_UPD_(.+)\.BIN$/)[1].split("__").map((n) => n.replace(/_/g, "-")), tables = {};
  if (opt) {
    const [patch, table, values] = opt.split("=");
    names = [patch];
    tables = { [table]: values.split(",").map(Number) };
  }
  const name = names.join(" + ");
  const want = new Uint8Array(readFileSync(ref));
  const got = await build(img, manifest, names, { tables });
  const diff = got.findIndex((v, k) => v !== want[k]);
  expect(`${name}${opt ? ` (${opt.split("=").slice(1).join(" ")})` : ""}: same file as tr8patch.py`, got.length === want.length && diff < 0, `first difference at 0x${diff.toString(16)}`);
}
const rejects = async (label, fn) => {
  try { await fn(); expect(label, false, "no error"); }
  catch (e) { expect(label, e instanceof PatchError, String(e)); }
};
await rejects("patched file is refused as input", async () => {
  const patched = await build(img, manifest, [Object.keys(manifest.patches)[0]]);
  await build(patched, manifest, ["poly"]);
});
await rejects("a pad table out of range is refused",
  () => build(img, manifest, ["efx"], { tables: { "efx-pick": [8, 9, 10, 11, 13, 14, 15, 17] } }));
await rejects("a pad table of the wrong size is refused",
  () => build(img, manifest, ["efx"], { tables: { "efx-pick": [8, 9] } }));
await rejects("motion + poly cannot be combined", () => build(img, manifest, ["motion", "poly"]));
await rejects("efx + fxcc as two patches (same free memory) cannot be combined", () => build(img, manifest, ["efx", "fxcc"]));
await rejects("motion + motion2 (same hook sites) cannot be combined", () => build(img, manifest, ["motion", "motion2"]));
await rejects("truncated file is refused", () => build(img.subarray(0, 0x200000), manifest, ["poly"]));
const bad = Uint8Array.from(img); bad[0x30100] ^= 1;
await rejects("corrupted file is refused", () => build(bad, manifest, ["poly"]));
console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
