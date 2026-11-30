// Check the animated tutorials (site/scenes.js) against the text tutorials and the panel.
//
//   node tests/scene_check.mjs
import { CONTROLS } from "../site/panel.js";
import { SCENES } from "../site/scenes.js";
import { TUTORIALS } from "../site/tutorials.js";

let fails = 0;
const expect = (name, ok) => {
  fails += !ok;
  console.log(`${ok ? "PASS" : "FAIL"} ${name}`);
};
for (const [mod, scene] of Object.entries(SCENES)) {
  for (const lang of ["en", "fr"])
    expect(`${mod}: one scene per step of the ${lang} tutorial`, TUTORIALS[mod]?.[lang].steps.length === scene.length);
  const frames = scene.flatMap((s) => s.frames);
  expect(`${mod}: only controls of the panel`,
         frames.every((f) => [...f.lit, ...f.held, ...f.tap, ...f.sound].every((id) => CONTROLS.includes(id))));
  expect(`${mod}: 16 pads of known colours`, frames.every((f) => /^[.rgRB]{16}$/.test(f.pads)));
  expect(`${mod}: texts fit the display`, frames.every((f) => f.display.length <= 5));
  expect(`${mod}: badges in both languages`, frames.every((f) => !f.badge || (f.badge.en && f.badge.fr)));
  expect(`${mod}: every step has its still frame`, scene.every((s) => s.frames[s.still] && s.frames.every((f) => f.ms > 0)));
}

// The gestures of the conditional trigs (docs/COND.md "Use")
const cond = SCENES.cond;
expect("cond: only TAP is ever held", cond.every((s) => s.frames.every((f) => f.held.every((id) => id === "tap"))));
expect("cond: green and blinking pads only while TAP is held",
       cond.every((s) => s.frames.every((f) => f.held.includes("tap") || /^[.r]{16}$/.test(f.pads))));
const fifth = cond[3].frames.filter((f) => f.cursor === 4).map((f) => f.sound.includes("CH"));
expect("cond: with 1-2, step 5 plays on passes 1 and 3", fifth.join() === "true,false,true,false");

console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
