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
         frames.every((f) => [...Object.keys(f.knobs), ...f.lit, ...f.held, ...f.blink, ...f.tap, ...f.sound].every((id) => CONTROLS.includes(id))));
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

// Per-instrument length (docs/POLY.md "Use")
const poly = SCENES.poly;
const hits = poly[2].frames.filter((f) => f.cursor >= 0).map((f, n) => f.sound.includes("CH") ? n + 1 : 0).filter(Boolean);
expect("poly: CH length 3 plays on pattern steps 1, 4, 7 ... over two bars", hits.join() === "1,4,7,10,13,16,19,22,25,28,31");
expect("poly: in TR-REC the cursor stays on CH's steps 1..3", poly[2].frames.every((f) => f.cursor < 3));
expect("poly: green pads only while LAST STEP and CH are held",
       poly.every((s) => s.frames.every((f) => !f.pads.includes("g") || (f.held.includes("last") && f.held.includes("CH")))));
const released = (f) => !f.held.length;
expect("poly: LAST STEP blinks while CH has a length, released",
       [poly[2], poly[3]].every((s) => s.frames.every((f) => !released(f) || f.blink.includes("last"))));
expect("poly: LAST STEP does not blink before the length or after LOFF",
       [poly[0].frames, poly[1].frames.slice(0, 2), poly[4].frames.slice(1)].every((fs) => fs.every((f) => !f.blink.length)));

// Motion recording (docs/MOTION.md "Use")
const motion = SCENES.motion;
const angles = (s, from = 0) => s.frames.filter((f) => f.cursor >= 0).slice(from, from + 16).map((f) => f.knobs.bdtune);
const recorded = angles(motion[1]);
expect("motion: the next passes play the recorded move", angles(motion[2]).join() === recorded.join()
       && angles(motion[2], 16).join() === recorded.join());
const rerecorded = angles(motion[3]);
expect("motion: a new recording replaces only the touched steps",
       rerecorded.slice(0, 8).join() === recorded.slice(0, 8).join() && angles(motion[3], 16).join() === rerecorded.join());
expect("motion: TUNE is lit only while a hand turns it, with TR-REC or CLEAR held",
       motion.every((s) => s.frames.every((f) => !f.lit.includes("bdtune") || f.held.length)));
expect("motion: after CLEAR the knob does not move", new Set(angles(motion[4])).size === 1);

console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
