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
  expect(`${mod}: 16 pads of known colours`, frames.every((f) => /^[.rgywRB]{16}$/.test(f.pads)));
  expect(`${mod}: texts fit the display`, frames.every((f) => f.display.length <= 5));
  expect(`${mod}: badges in both languages`, frames.every((f) => !f.badge || (f.badge.en && f.badge.fr)));
  expect(`${mod}: every step has its still frame`, scene.every((s) => s.frames[s.still] && s.frames.every((f) => f.ms > 0)));
}

// FM bass drum (docs/FMBD.md): the tone is chosen with INST, BD, pad 8, and only BD plays
const fm = SCENES.fmbd;
expect("fmbd: INST, BD, pad 8 in this order", fm[0].frames.flatMap((f) => f.tap).join() === "inst,BD,pad8");
expect("fmbd: only BD plays, with tone 8 selected",
       fm.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "BD" && f.pads[7] === "B"))));

// FM snare drum (docs/FMSD.md): the tone is chosen with INST, SD, pad 8, and only SD plays
const fs = SCENES.fmsd;
expect("fmsd: INST, SD, pad 8 in this order", fs[0].frames.flatMap((f) => f.tap).join() === "inst,SD,pad8");
expect("fmsd: only SD plays, with tone 8 selected",
       fs.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "SD" && f.pads[7] === "B"))));

// FM clave and bell (docs/FMRS.md): the tone is chosen with INST, RS, pad 6, and only RS plays
const fr = SCENES.fmrs;
expect("fmrs: INST, RS, pad 6 in this order", fr[0].frames.flatMap((f) => f.tap).join() === "inst,RS,pad6");
expect("fmrs: only RS plays, with tone 6 selected",
       fr.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "RS" && f.pads[5] === "B"))));

// FM hi-hats (docs/FMHH.md): the scene shows OH, chosen with INST, OH, pad 6
const fh = SCENES.fmhh;
expect("fmhh: INST, OH, pad 6 in this order", fh[0].frames.flatMap((f) => f.tap).join() === "inst,OH,pad6");
expect("fmhh: only OH plays, with tone 6 selected",
       fh.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "OH" && f.pads[5] === "B"))));

// FM cymbals (docs/FMCY.md): the scene shows CC, chosen with INST, CC, pad 7
const fc = SCENES.fmcy;
expect("fmcy: INST, CC, pad 7 in this order", fc[0].frames.flatMap((f) => f.tap).join() === "inst,CC,pad7");
expect("fmcy: only CC plays, with tone 7 selected",
       fc.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "CC" && f.pads[6] === "B"))));

// FM toms (docs/FMTOM.md): the scene shows LT, chosen with INST, LT, pad 10
const ft = SCENES.fmtom;
expect("fmtom: INST, LT, pad 10 in this order", ft[0].frames.flatMap((f) => f.tap).join() === "inst,LT,pad10");
expect("fmtom: only LT plays, with tone 10 selected",
       ft.every((s) => s.frames.every((f) => !f.sound.length || (f.sound.join() === "LT" && f.pads[9] === "B"))));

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

// Solo (docs/SOLO.md "Use")
const solo = SCENES.solo;
const sounds = (s) => new Set(s.frames.flatMap((f) => f.sound));
expect("solo: before and after the solos, BD, SD and CH play",
       [solo[0], solo[4]].every((s) => ["BD", "SD", "CH"].every((x) => sounds(s).has(x))));
expect("solo: with BD and CH soloed, only BD and CH play",
       [solo[2], solo[3]].every((s) => [...sounds(s)].sort().join() === "BD,CH"));
expect("solo: the SOLO mode opens with TAP held and step 16",
       solo[1].frames.some((f) => f.held.includes("tap") && f.tap.includes("pad16")));
expect("solo: the solos are cleared with CLEAR held and step 16",
       solo[4].frames.some((f) => f.held.includes("clear") && f.tap.includes("pad16")));
expect("solo: only white and green pads", solo.every((s) => s.frames.every((f) => /^[.gw]{16}$/.test(f.pads))));
expect("solo: in SOLO mode, the lit instrument buttons are the green pads",
       solo.every((s) => s.frames.every((f) => !f.pads.includes("w") ||
         ["BD", "SD", "LT", "MT", "HT", "RS", "HC", "CH", "OH", "CC", "RC"]
           .every((n, i) => f.lit.includes(n) === (f.pads[i] === "g")))));

// FX focus (docs/FXFOCUS.md "Use")
const fxf = SCENES.fxfocus;
const fxFrames = (s) => s.frames.filter((f) => f.cursor >= 0);
expect("fxfocus: without a focus, only CH on steps 5 and 13 feeds the effect",
       [fxf[0], fxf[3]].every((s) => fxFrames(s).every((f) => f.fx.join() === ([4, 12].includes(f.cursor) ? "CH" : ""))));
expect("fxfocus: SD held, SD feeds the effect on every step it plays, CH still on its steps",
       [fxf[1], fxf[2]].every((s) => fxFrames(s).every((f) => f.sound.includes("SD") === f.fx.includes("SD") &&
                                                            f.fx.includes("CH") === [4, 12].includes(f.cursor))));
expect("fxfocus: the focus starts with SD held and DELAY turned, then REVERB",
       fxf[1].frames.some((f) => f.held.includes("SD") && f.lit.includes("delay") && f.knobs.delay) &&
       fxf[2].frames.some((f) => f.held.includes("SD") && f.lit.includes("reverb") && f.knobs.reverb));
expect("fxfocus: released, nothing is held", fxFrames(fxf[3]).every((f) => !f.held.length));

// Bar chain (docs/CHAIN.md "Use" and "Behaviour")
const chain = SCENES.chain;
const cf = chain.flatMap((s) => s.frames);
expect("chain: bar numbers on the display are the stock forms",
       cf.every((f) => !/[AB]/.test(f.display) || /^(  [AB][1-8]|[AB][1-8]-[1-8])$/.test(f.display)));
expect("chain: green and yellow pads only while A or B is held",
       cf.every((f) => !/[gy]/.test(f.pads) || f.held.includes("a") || f.held.includes("b")));
expect("chain: a bar row has one yellow head, or only pad 1 green",
       cf.every((f) => !/[gy]/.test(f.pads) || /^[gy]{1,8}\.*$/.test(f.pads) && (f.pads.split("y").length === 2 || f.pads === "g" + ".".repeat(15))));
expect("chain: no step cursor on a bar row", cf.every((f) => !/[gy]/.test(f.pads) || f.cursor < 0));
const order = chain[3].frames.filter((f) => f.cursor === 0).map((f) => f.display).join(" ");
expect("chain: A, then B, then A+B plays the A bars and then the B bars",
       order === "A1-4 A2-4 A3-4 A4-4 B1-2 B2-2 A1-4 A2-4 A3-4 A4-4 B1-2 B2-2");
expect("chain: in A+B the side that plays is lit and the other blinks",
       chain[3].frames.filter((f) => f.cursor >= 0 && f.blink.length).every((f) =>
         f.lit.includes(f.display[0].toLowerCase()) && f.blink.includes(f.display[0] === "A" ? "b" : "a")));

console.log(fails ? "FAILED" : "ALL PASS");
process.exit(fails ? 1 : 0);
