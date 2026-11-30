// Animated tutorials: data only. One scene per step of TUTORIALS[mod].steps (tutorials.js), whose
// text is the caption; keep both in step with the "Use" section of the patch document.
// Control ids: panel.js. Pads: 16 characters, "." off, "r" step on, and while TAP is held
// "g" step without condition, "R" with one, "B" its condition is the dial's value (blinks).
// Frame fields: lit, held (with a "hold" tag), blink (buttons that blink), tap, sound, dial,
// display, pads, cursor (the step that plays, -1 none), badge {en, fr}, ms.

const TEMPO = "128.0";
const OFF = "................";
const ON = "r".repeat(16);                       // every step on
const GREEN = "g".repeat(16);
const set = (pads, i, c) => pads.slice(0, i) + c + pads.slice(i + 1);

// A step: frames built from a first state and changes. "tap" (a short press) and "sound" last one
// frame; everything else stays until changed. `still` is the frame shown when paused.
function step(first, changes, still) {
  const frames = [];
  let state = { ms: 900, lit: [], held: [], blink: [], dial: 0, display: TEMPO, pads: OFF, cursor: -1, badge: null };
  for (const change of [first, ...changes]) {
    state = { ...state, tap: [], sound: [], ms: 900, ...change };
    frames.push(state);
  }
  return { frames, still: still ?? frames.length - 1 };
}

const REC = ["trrec", "CH"];                     // TR-REC mode, closed hi-hat selected

function selectAndFill() {
  const changes = [
    { tap: ["trrec"], lit: ["trrec"], ms: 1100 },
    { tap: ["CH"], lit: REC, ms: 1100 },
  ];
  let pads = OFF;
  for (let i = 0; i < 16; i++) {
    pads = set(pads, i, "r");
    changes.push({ tap: [`pad${i + 1}`], pads, ms: i === 15 ? 1800 : 130 });
  }
  return step({}, changes);
}

function chooseCondition() {
  return step({ lit: REC, pads: ON }, [
    { held: ["tap"], display: "OFF", pads: GREEN, ms: 1600 },
    { tap: ["dial"], dial: 40, display: "1-2", ms: 2200 },
  ]);
}

function giveCondition() {
  return step({ lit: REC, held: ["tap"], dial: 40, display: "1-2", pads: GREEN }, [
    { tap: ["pad5"], pads: set(GREEN, 4, "B"), ms: 2200 },
    { held: [], display: TEMPO, pads: ON, ms: 1500 },
  ], 1);
}

function playPasses() {
  const lit = [...REC, "start"];
  const changes = [{ tap: ["start"], lit, ms: 300 }];
  let still = 0;
  for (let pass = 1; pass <= 4; pass++) {
    const plays = pass % 2 === 1;                  // 1-2: pass 1 of every 2
    for (let i = 0; i < 16; i++) {
      const frame = { cursor: i, sound: ["CH"], ms: 120 };
      if (i === 0) frame.badge = { en: `Pass ${pass}`, fr: `Passage ${pass}` };
      if (i === 4) {
        frame.ms = 700;
        frame.sound = plays ? ["CH"] : [];
        frame.badge = plays ? { en: `Pass ${pass}: step 5 plays`, fr: `Passage ${pass} : le pas 5 joue` }
                            : { en: `Pass ${pass}: step 5 is silent`, fr: `Passage ${pass} : le pas 5 se tait` };
        if (pass === 2) still = changes.length + 1;
      }
      changes.push(frame);
    }
  }
  changes.push({ tap: ["start"], lit: REC, cursor: -1, badge: null, ms: 1200 });
  return step({ lit: REC, dial: 40, pads: ON }, changes, still);
}

function removeCondition() {
  return step({ lit: REC, dial: 40, pads: ON }, [
    { held: ["tap"], display: "1-2", pads: set(GREEN, 4, "B"), ms: 1800 },
    { tap: ["pad5"], display: "OFF", pads: GREEN, ms: 2000 },
    { held: [], display: TEMPO, pads: ON, ms: 1500 },
  ], 2);
}

// Per-instrument length (docs/POLY.md "Use"): CH on step 1, length 3 in a 16-step pattern.
const CH1 = set(OFF, 0, "r");
const LEN3 = "ggg" + OFF.slice(3);

function putStepOne() {
  return step({}, [
    { tap: ["trrec"], lit: ["trrec"], ms: 1100 },
    { tap: ["CH"], lit: REC, ms: 1100 },
    { tap: ["pad1"], pads: CH1, ms: 1800 },
  ]);
}

function setLength() {
  return step({ lit: REC, pads: CH1 }, [
    { held: ["last", "CH"], ms: 1500 },
    { tap: ["pad3"], display: "L  3", pads: LEN3, ms: 2200 },
    { held: [], blink: ["last"], display: TEMPO, pads: CH1, ms: 1600 },
  ], 1);
}

// Two bars: CH comes back every 3 steps, so it falls on other pattern steps in bar 2. In TR-REC
// the cursor follows CH's own steps 1..3.
function playThree() {
  const lit = [...REC, "start"];
  const changes = [{ tap: ["start"], lit, ms: 300 }];
  for (let n = 0; n < 32; n++) {
    const head = n % 3;
    changes.push({ cursor: head, sound: head === 0 ? ["CH"] : [], ms: 260,
                   badge: { en: `Pattern step ${n % 16 + 1} · CH step ${head + 1}`,
                            fr: `Pas ${n % 16 + 1} du pattern · pas ${head + 1} du CH` } });
  }
  changes.push({ tap: ["start"], lit: REC, cursor: -1, badge: null, ms: 1200 });
  return step({ lit: REC, blink: ["last"], pads: CH1 }, changes, 5);
}

function showLength() {
  return step({ lit: REC, blink: ["last"], pads: CH1 }, [
    { held: ["last", "CH"], blink: [], pads: LEN3, ms: 2400 },
    { held: [], blink: ["last"], pads: CH1, ms: 1200 },
  ], 1);
}

function removeLength() {
  return step({ lit: REC, blink: ["last"], pads: CH1 }, [
    { held: ["last", "CH"], blink: [], pads: LEN3, ms: 1500 },
    { tap: ["pad3"], display: "LOFF", ms: 2200 },
    { held: [], display: TEMPO, pads: CH1, ms: 1600 },
  ], 2);
}

export const SCENES = {
  poly: [putStepOne(), setLength(), playThree(), showLength(), removeLength()],
  cond: [selectAndFill(), chooseCondition(), giveCondition(), playPasses(), removeCondition()],
};
