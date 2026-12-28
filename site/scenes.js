// Animated tutorials: data only. One scene per step of TUTORIALS[mod].steps (tutorials.js), whose
// text is the caption; keep both in step with the "Use" section of the patch document.
// Control ids: panel.js. Pads: 16 characters, "." off, "r" step on, "w" white, and while TAP is held
// "g" step without condition, "R" with one, "B" its condition is the dial's value (blinks).
// Frame fields: lit, held (with a "hold" tag), blink (buttons that blink), tap, sound, dial,
// knobs {id: angle}, fx (the instruments that feed the effect on that step: FX focus; the
// player does not draw it, the badge says it),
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
  let state = { ms: 900, lit: [], held: [], blink: [], dial: 0, knobs: {}, display: TEMPO, pads: OFF, cursor: -1, badge: null };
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

// Motion recording (docs/MOTION.md "Use"): BD on steps 1, 5, 9, 13; the BD TUNE knob is recorded.
const BD = "r...r...r...r...";
const MOVE = [0, 25, 50, 75, 100, 120, 100, 75, 50, 25, 0, -25, -50, -75, -50, -25];
const NEW = [...MOVE.slice(0, 8), -100, -120, -100, -60, -20, 20, 60, 30];   // touched on steps 9..16
const PLAYING = { lit: ["start"], pads: BD };

// One pass of the pattern: per step, the knob angle and whether a hand is on it.
function pass(badge, angle, touched = () => false, extra = {}) {
  return Array.from({ length: 16 }, (_, i) => ({
    cursor: i, sound: i % 4 === 0 ? ["BD"] : [], ms: 190, knobs: { bdtune: angle(i) },
    lit: touched(i) ? ["start", "bdtune"] : ["start"],
    ...(i === 0 ? { badge } : {}), ...extra,
  }));
}
const both = (en, fr) => ({ en, fr });

function startPattern() {
  return step({ pads: BD }, [
    { tap: ["start"], lit: ["start"], ms: 400 },
    ...pass(both("Pass 1", "Passage 1"), () => 0),
  ], 4);
}

function recordMove() {
  return step({ ...PLAYING }, [
    ...pass(both("Hold TR-REC, turn TUNE", "TR-REC maintenu, TUNE tourné"), (i) => MOVE[i], () => true, { held: ["trrec"] }),
    { held: [], cursor: -1, lit: ["start"], badge: null, ms: 900 },
  ], 6);
}

function playMove() {
  return step({ ...PLAYING, knobs: { bdtune: MOVE[15] } }, [
    ...pass(both("Next pass: the knob moves by itself", "Passage suivant : le potentiomètre bouge seul"), (i) => MOVE[i]),
    ...pass(both("And at every pass", "Et à chaque passage"), (i) => MOVE[i]),
  ], 5);
}

function replaceMove() {
  return step({ ...PLAYING, knobs: { bdtune: MOVE[15] } }, [
    ...pass(both("Hold TR-REC, turn TUNE on steps 9 to 16", "TR-REC maintenu, TUNE tourné aux pas 9 à 16"),
            (i) => NEW[i], (i) => i >= 8, { held: ["trrec"] }),
    ...pass(both("Steps 9 to 16 have the new values", "Les pas 9 à 16 ont les nouvelles valeurs"), (i) => NEW[i],
            () => false, { held: [] }),
  ], 26);
}

function eraseMove() {
  const turn = { held: ["clear"], lit: ["start", "bdtune"], cursor: -1, badge: null };
  return step({ ...PLAYING, knobs: { bdtune: NEW[15] } }, [
    { ...turn, ms: 700 },
    { ...turn, knobs: { bdtune: 0 }, ms: 1000 },
    { held: [], lit: ["start"], ms: 400 },
    ...pass(both("Motion erased: the knob stays still", "Mouvement effacé : le potentiomètre ne bouge plus"), () => 0),
  ], 1);
}

// Bar chain (docs/CHAIN.md "Use" and "Behaviour"): BD selected in TR-REC; side A gets 4 bars,
// side B 2. A bar nobody edited plays the pattern's own steps.
const PTN = "r...r...r...r...";
const BARS = { A: ["r...r...r.r.r.r.", "rrrrr...r...r...", PTN, PTN], B: [PTN, "r...r.r.r...r.r."] };
const EDIT = ["trrec", "BD"];
// The pads while A or B is held: the side's bars green, its head yellow; no bars: pad 1 green.
const row = (bars, head) => (bars ? "g".repeat(bars).slice(0, head) + "y" + "g".repeat(bars - head - 1) : "g")
  .padEnd(16, ".");
// Steps added to `pads` one tap at a time
function taps(pads, list) {
  return list.map((n) => ({ tap: [`pad${n}`], pads: pads = set(pads, n - 1, "r"), ms: 450 }));
}
// Hold a side, press bar pads; each press confirms its bar on the display
function selectBars(side, bars, from, list) {
  const id = side.toLowerCase();
  return [{ held: [id], pads: row(from.n, from.head), ms: 1000 },
          ...list.map((n) => ({ tap: [`pad${n}`], display: `  ${side}${n}`,
                                pads: row(Math.max(bars, n), n - 1), ms: 900 }))];
}
// Bars played in order: one frame per step
function playBars(list, extra = () => ({})) {
  return list.flatMap(([side, bar, n]) => Array.from({ length: 16 }, (_, i) => {
    const pads = BARS[side][bar - 1];
    return { cursor: i, pads, display: `${side}${bar}-${n}`, sound: pads[i] === "r" ? ["BD"] : [], ms: 75,
             ...extra(side, bar) };
  }));
}

function makeBars() {
  return step({ lit: [...EDIT, "a"], pads: PTN }, [
    ...selectBars("A", 0, { n: 0, head: 0 }, [1, 2, 3, 4]).map((f, i) => ({ ...f, pads: i ? row(i, i - 1) : f.pads })),
    { held: [], display: TEMPO, pads: PTN, ms: 1500 },
  ], 4);
}

function recordBars() {
  return step({ lit: [...EDIT, "a"], pads: PTN }, [
    ...selectBars("A", 4, { n: 4, head: 3 }, [1]),
    { held: [], display: TEMPO, pads: PTN, badge: both("Bar A1", "Mesure A1"), ms: 900 },
    ...taps(PTN, [11, 15]),
    ...selectBars("A", 4, { n: 4, head: 0 }, [2]).map((f) => ({ ...f, badge: null })),
    { held: [], display: TEMPO, pads: PTN, badge: both("Bar A2", "Mesure A2"), ms: 900 },
    ...taps(PTN, [2, 3, 4]),
    ...selectBars("A", 4, { n: 4, head: 1 }, [1]).map((f) => ({ ...f, badge: null })),
    { held: [], display: TEMPO, pads: BARS.A[0], badge: both("Bar A1 kept its steps", "La mesure A1 a gardé ses pas"), ms: 2000 },
  ], 8);
}

function makeB() {
  return step({ lit: [...EDIT, "a"], pads: BARS.A[0] }, [
    ...selectBars("B", 0, { n: 0, head: 0 }, [1, 2]).map((f, i) => ({ ...f, pads: i ? row(i, i - 1) : f.pads })),
    { held: [], lit: [...EDIT, "b"], display: TEMPO, pads: PTN, badge: both("Bar B2", "Mesure B2"), ms: 900 },
    ...taps(PTN, [7, 15]),
  ], 3);
}

function playSides() {
  const play = ["instplay", "BD", "start"];
  const a = [1, 2, 3, 4].map((b) => ["A", b, 4]), b = [1, 2].map((n) => ["B", n, 2]);
  return step({ lit: [...EDIT, "b"], pads: BARS.B[1] }, [
    { tap: ["instplay"], lit: ["instplay", "BD", "b"], ms: 900 },
    { tap: ["a"], lit: ["instplay", "BD", "a"], pads: BARS.A[0], badge: both("A: the A bars", "A : les mesures A"), ms: 900 },
    { tap: ["start"], lit: [...play, "a"], ms: 300 },
    ...playBars(a, () => ({ lit: [...play, "a"], blink: [] })),
    { tap: ["b"], lit: [...play, "b"], badge: both("B: the B bars", "B : les mesures B"), cursor: -1, ms: 700 },
    ...playBars(b, () => ({ lit: [...play, "b"] })),
    { held: ["a"], cursor: -1, ms: 700, badge: both("A+B: all the A bars, then all the B bars", "A+B : toutes les mesures A, puis toutes les B") },
    { held: ["a"], tap: ["b"], ms: 700 },
    ...playBars([...a, ...b], (side) => ({ held: [], lit: [...play, side.toLowerCase()], blink: [side === "A" ? "b" : "a"] })),
    { tap: ["start"], lit: ["instplay", "BD", "a"], blink: ["b"], cursor: -1, display: TEMPO, badge: null, ms: 1200 },
  ], 12);
}

function watchBars() {
  const play = ["instplay", "BD", "start"];
  // the pads show the bars, not the steps: no step cursor
  const held = (side, bar) => side === "A" ? { held: ["a"], pads: row(4, bar - 1), cursor: -1 } : {};
  return step({ lit: ["instplay", "BD", "a"], blink: ["b"], pads: BARS.A[0] }, [
    { tap: ["start"], lit: [...play, "a"], ms: 300 },
    ...playBars([1, 2, 3, 4].map((n) => ["A", n, 4]), (side, bar) => ({
      lit: [...play, "a"], blink: ["b"], ...(bar >= 3 ? held(side, bar) : {}),
      badge: bar >= 3 ? both("A held: the bar that plays is yellow", "A maintenu : la mesure jouée est jaune")
                      : both("The display: bar and number of bars", "L'afficheur : la mesure et le nombre de mesures") })),
    { tap: ["start"], held: [], lit: ["instplay", "BD", "a"], cursor: -1, display: TEMPO, pads: BARS.A[0], badge: null, ms: 1200 },
  ], 6);
}

function otherPattern() {
  const lit = ["instplay", "BD", "a"];
  return step({ lit, blink: ["b"], pads: BARS.A[0] }, [
    { tap: ["ptn"], lit: [...lit, "ptn"], pads: "r" + ".".repeat(15), ms: 1200 },
    { tap: ["pad2"], pads: ".r" + ".".repeat(14), blink: [], badge: both("Pattern 2", "Pattern 2"), ms: 1200 },
    { held: ["a"], lit, pads: row(0, 0), badge: both("Pattern 2 has no bars yet", "Le pattern 2 n'a pas encore de mesures"), ms: 2200 },
    { held: [], tap: ["ptn"], lit: [...lit, "ptn"], pads: ".r" + ".".repeat(14), badge: null, ms: 1000 },
    { tap: ["pad1"], pads: "r" + ".".repeat(15), blink: ["b"], badge: both("Pattern 1", "Pattern 1"), ms: 1000 },
    { held: ["a"], lit, pads: row(4, 0), badge: both("Pattern 1 keeps its 4 A bars", "Le pattern 1 garde ses 4 mesures A"), ms: 2400 },
    { held: [], pads: BARS.A[0], badge: null, ms: 1000 },
  ], 2);
}

// Pattern memory (docs/KITLINK.md "Use") and lock and recall (docs/KITLOCK.md). The pads show the
// selected pattern (PTN SELECT lit) or kit (KIT lit). The knob's angle is its physical position;
// the badge says what plays.
const PAT = (n) => set(OFF, n - 1, "r");
const KIT = (n) => both(`Kit ${n}`, `Kit ${n}`);
const LEFT = -120, RIGHT = 120;

function chooseKit() {
  return step({ lit: ["ptn"], pads: PAT(1) }, [
    { tap: ["kit"], lit: ["kit"], pads: PAT(1), ms: 1100 },
    { tap: ["pad2"], pads: PAT(2), badge: KIT(2), ms: 1600 },
  ]);
}

// Memory on for pattern p, then the BD TUNE knob turned to `to`.
function memory(p, from, to, first) {
  const turn = (a, ms) => ({ lit: ["ptn", "bdtune"], knobs: { bdtune: a }, ms });
  return step(first, [
    { tap: ["ptn"], lit: ["ptn"], ms: 700 },
    { tap: [`pad${p}`], pads: PAT(p), badge: both(`Pattern ${p}`, `Pattern ${p}`), ms: 900 },
    { held: ["ptn"], ms: 600 },
    { held: ["ptn"], tap: ["kit"], display: "L  2", badge: both(`Pattern ${p}: memory on, kit 2`, `Pattern ${p} : mémoire active, kit 2`), ms: 1900 },
    { held: [], display: TEMPO, ms: 500 },
    turn((from * 2 + to) / 3, 400), turn((from + to * 2) / 3, 400),
    { ...turn(to, 1400), badge: both(`Pattern ${p}: TUNE ${to < 0 ? "left" : "right"}`, `Pattern ${p} : TUNE à ${to < 0 ? "gauche" : "droite"}`) },
    { lit: ["ptn"], knobs: { bdtune: to }, ms: 600 },
  ], 3);
}

function recallOne() {
  const hand = (a, en, fr, ms = 900) => ({ lit: ["ptn", "bdtune"], knobs: { bdtune: a }, badge: both(en, fr), ms });
  return step({ lit: ["ptn"], pads: PAT(2), knobs: { bdtune: RIGHT } }, [
    { tap: ["pad1"], pads: PAT(1), badge: both("Pattern 1: TUNE plays left again", "Pattern 1 : TUNE rejoue à gauche"), ms: 2000 },
    hand(60, "The knob is still right: no change", "Le potard est encore à droite : rien ne change"),
    hand(0, "No change until it reaches the value", "Rien ne change tant qu'il n'atteint pas la valeur"),
    hand(-60, "No change until it reaches the value", "Rien ne change tant qu'il n'atteint pas la valeur"),
    hand(LEFT, "Reached: the knob acts again", "Atteint : le potard agit à nouveau", 1600),
    hand(-60, "It follows the knob", "Il suit le potard", 1200),
    { lit: ["ptn"], knobs: { bdtune: -60 }, badge: null, ms: 600 },
  ], 4);
}

function memoryOff() {
  return step({ lit: ["ptn"], pads: PAT(1), knobs: { bdtune: -60 } }, [
    { tap: ["pad2"], pads: PAT(2), badge: both("Pattern 2: TUNE plays right", "Pattern 2 : TUNE joue à droite"), ms: 1300 },
    { held: ["ptn"], ms: 700 },
    { held: ["ptn"], tap: ["kit"], display: " OFF", badge: both("Pattern 2: memory off", "Pattern 2 : mémoire désactivée"), ms: 2200 },
    { held: [], display: TEMPO, badge: both("The kit and the sound stay", "Le kit et le son restent"), ms: 1400 },
  ], 2);
}

function lockOne() {
  const turn = (a, ms) => ({ lit: ["ptn", "bdtune"], knobs: { bdtune: a }, ms });
  return step({ lit: ["ptn"], pads: PAT(2) }, [
    { tap: ["pad1"], pads: PAT(1), badge: both("Pattern 1", "Pattern 1"), ms: 900 },
    turn(-40, 400), turn(-80, 400), { ...turn(LEFT, 900), badge: both("TUNE left", "TUNE à gauche") },
    { lit: ["ptn"], held: ["clear"], ms: 600 },
    { held: ["clear"], tap: ["kit"], display: "LOCK", badge: both("Pattern 1 locked", "Pattern 1 verrouillé"), ms: 2000 },
    { held: [], display: TEMPO, ms: 600 },
  ], 5);
}

function drop() {
  const turn = (a, ms) => ({ lit: ["ptn", "bdtune"], knobs: { bdtune: a }, ms });
  return step({ lit: ["ptn"], pads: PAT(1), knobs: { bdtune: LEFT } }, [
    turn(-40, 400), turn(40, 400), { ...turn(RIGHT, 1400), badge: both("The drop: TUNE right", "Le drop : TUNE à droite") },
    { lit: ["ptn"], knobs: { bdtune: RIGHT }, ms: 600 },
  ], 2);
}

function recallLock() {
  const hand = (a, en, fr, ms = 900) => ({ lit: ["ptn", "bdtune"], knobs: { bdtune: a }, badge: both(en, fr), ms });
  return step({ lit: ["ptn"], pads: PAT(1), knobs: { bdtune: RIGHT } }, [
    { held: ["tap"], ms: 600 },
    { held: ["tap"], tap: ["kit"], display: " RCL", badge: both("TUNE plays left again", "TUNE rejoue à gauche"), ms: 2000 },
    { held: [], display: TEMPO, ms: 500 },
    hand(40, "The knob is still right: no change", "Le potard est encore à droite : rien ne change"),
    hand(-40, "No change until it reaches the value", "Rien ne change tant qu'il n'atteint pas la valeur"),
    hand(LEFT, "Reached: the knob acts again", "Atteint : le potard agit à nouveau", 1600),
    { lit: ["ptn"], knobs: { bdtune: LEFT }, badge: null, ms: 600 },
  ], 1);
}

function unlock() {
  return step({ lit: ["ptn"], pads: PAT(1), knobs: { bdtune: LEFT } }, [
    { held: ["clear"], ms: 700 },
    { held: ["clear"], tap: ["kit"], display: "UNLK", badge: both("Pattern 1 unlocked", "Pattern 1 déverrouillé"), ms: 2200 },
    { held: [], display: TEMPO, ms: 1000 },
  ], 1);
}

// Solo (docs/SOLO.md "Use"): INST PLAY, a beat of BD, SD, CH. In SOLO mode pads 1-11 are white,
// green when soloed, step 16 is green, and only the soloed instrument buttons are lit.
const BEAT = (i) => [i % 4 === 0 ? "BD" : null, i % 8 === 4 ? "SD" : null, i % 2 === 0 ? "CH" : null].filter(Boolean);
const SOLO_MODE = "w".repeat(11) + "....g";                         // SOLO mode, no solo
const SOLO_PADS = set(set(SOLO_MODE, 0, "g"), 7, "g");               // BD and CH soloed
const OUT_PADS = set(OFF, 15, "g");                                  // out of the mode, a solo on
function soloBars(lit, pads, only, n = 16) {
  return Array.from({ length: n }, (_, i) => ({ lit, pads, cursor: i, ms: 150,
    sound: BEAT(i).filter((x) => !only || only.includes(x)) }));
}
const INST_ON = ["instplay", "start"];
function soloStart() {
  return step({}, [
    { tap: ["instplay"], lit: ["instplay"], ms: 1000 },
    { tap: ["start"], lit: INST_ON, ms: 300 },
    ...soloBars(INST_ON, OFF),
  ], 2);
}
function soloMode() {
  return step({ lit: INST_ON }, [
    { held: ["tap"], ms: 900 },
    { held: ["tap"], tap: ["pad16"], pads: SOLO_MODE, badge: both("SOLO mode", "Mode SOLO"), ms: 1800 },
    { held: [], ms: 900 },
  ], 1);
}
function soloChoose() {
  return step({ lit: INST_ON, pads: SOLO_MODE }, [
    { tap: ["pad1"], lit: [...INST_ON, "BD"], pads: set(SOLO_MODE, 0, "g"), ms: 900 },
    { tap: ["pad8"], lit: [...INST_ON, "BD", "CH"], pads: SOLO_PADS,
      badge: both("Only BD and CH play", "Seuls BD et CH jouent"), ms: 900 },
    ...soloBars([...INST_ON, "BD", "CH"], SOLO_PADS, ["BD", "CH"]),
  ], 1);
}
function soloLeave() {
  return step({ lit: [...INST_ON, "BD", "CH"], pads: SOLO_PADS }, [
    { tap: ["pad16"], lit: INST_ON, pads: OUT_PADS, badge: both("The solos stay", "Les solos restent"), ms: 1400 },
    ...soloBars(INST_ON, OUT_PADS, ["BD", "CH"]),
  ], 0);
}
function soloClear() {
  return step({ lit: INST_ON, pads: OUT_PADS }, [
    { held: ["clear"], ms: 900 },
    { held: ["clear"], tap: ["pad16"], pads: OFF, badge: both("Every instrument plays", "Tous les instruments jouent"), ms: 1600 },
    { held: [], ms: 300 },
    ...soloBars(INST_ON, OFF),
  ], 1);
}

// FX focus (docs/FXFOCUS.md "Use"): a beat of BD, SD, CH; the delay row on steps 5 and 13 only
// (CH gets the delay there). "fx" lists the instruments that feed the delay on that step.
const FX_BEAT = (i) => [i % 4 === 0 ? "BD" : null, i % 8 === 4 ? "SD" : null, i % 2 === 0 ? "CH" : null].filter(Boolean);
const FX_ROW = [4, 12];
function fxBar(badge, focus, extra = {}) {
  return Array.from({ length: 16 }, (_, i) => {
    const sound = FX_BEAT(i);
    const fx = sound.filter((x) => focus.includes(x) || (FX_ROW.includes(i) && x === "CH"));
    return { cursor: i, sound, fx, ms: 150, ...(i === 0 ? { badge } : {}), ...extra };
  });
}
const FX_ON = ["start"];
function fxStart() {
  return step({ fx: [] }, [
    { tap: ["start"], lit: FX_ON, ms: 300 },
    ...fxBar(both("The delay on steps 5 and 13 only", "Le delay sur les pas 5 et 13 seulement"), []),
  ], 6);
}
function fxHold() {
  const hold = { held: ["SD"], lit: [...FX_ON, "delay"] };
  return step({ lit: FX_ON, fx: [] }, [
    { held: ["SD"], ms: 700 },
    { ...hold, knobs: { delay: 60 }, ms: 700 },
    ...fxBar(both("SD held: SD in the delay on every step", "SD maintenu : SD dans le delay à chaque pas"), ["SD"],
             { ...hold, knobs: { delay: 60 } }),
  ], 6);
}
function fxBoth() {
  const hold = { held: ["SD"], lit: [...FX_ON, "reverb"], knobs: { delay: 60, reverb: 60 } };
  return step({ lit: FX_ON, held: ["SD"], knobs: { delay: 60 }, fx: [] }, [
    { ...hold, ms: 900 },
    ...fxBar(both("Then REVERB: SD in both", "Puis REVERB : SD dans les deux"), ["SD"], hold),
  ], 4);
}
function fxRelease() {
  return step({ lit: FX_ON, held: ["SD"], knobs: { delay: 60, reverb: 60 }, fx: [] }, [
    { held: [], ms: 600 },
    ...fxBar(both("Released: back to steps 5 and 13", "Relâché : retour aux pas 5 et 13"), [], { held: [] }),
  ], 6);
}

// FM drums (docs/FMBD.md and docs/FMSD.md, "Use"): DRUM SELECT INST, BD or SD, the pad; the chosen tone's pad blinks. Then a beat.
const TONE = (n) => set(OFF, n - 1, "B");
function fmDrum(inst, tone, en, fr, beat, turns) {
  const chosen = ["inst", inst], play = [...chosen, "start"], pads = TONE(tone);
  const bar = (badge, knobs) => Array.from({ length: 16 }, (_, i) => ({
    lit: play, pads, cursor: i, sound: beat(i) ? [inst] : [], knobs, ms: 150, ...(i === 0 ? { badge } : {}) }));
  return [
    step({}, [
      { tap: ["inst"], lit: ["inst"], ms: 1100 },
      { tap: [inst], lit: chosen, pads: TONE(1), badge: both(`${inst} tone 1`, `Son ${inst} 1`), ms: 1300 },
      { tap: [`pad${tone}`], pads, badge: both(`${inst} tone ${tone}: ${en}`, `Son ${inst} ${tone} : ${fr}`), ms: 2000 },
    ]),
    step({ lit: chosen, pads }, [
      { tap: ["start"], lit: play, ms: 300 }, ...bar(both("The FM drum plays", "La caisse FM joue"), {}),
    ], beat(0) ? 2 : 6),
    ...turns.map(([knob, left, right]) => step({ lit: play, pads, knobs: { [knob]: LEFT } },
      [...bar(left, { [knob]: LEFT }), ...bar(right, { [knob]: RIGHT })], 18)),
    step({ lit: chosen, pads }, [
      { tap: ["pad1"], pads: TONE(1), badge: both(`${inst} tone 1 again`, `De nouveau le son ${inst} 1`), ms: 2000 },
    ]),
  ];
}
const LOW_HIGH = [both("TUNE left: low", "TUNE à gauche : grave"), both("TUNE right: high", "TUNE à droite : aigu")];

export const SCENES = {
  fmbd: fmDrum("BD", 8, "the FM drum", "la caisse FM", (i) => i % 4 === 0, [
    ["bdattack", both("ATTACK left: a pure tone", "ATTACK à gauche : un son pur"), both("ATTACK right: the most FM", "ATTACK à droite : FM au maximum")],
    ["bdtune", ...LOW_HIGH]]),
  fmsd: fmDrum("SD", 8, "the FM snare", "la caisse claire FM", (i) => i % 8 === 4, [
    ["sdsnappy", both("SNAPPY left: the shell alone", "SNAPPY à gauche : le fût seul"), both("SNAPPY right: the most noise", "SNAPPY à droite : le plus de bruit")],
    ["sdtune", ...LOW_HIGH]]),
  fmrs: fmDrum("RS", 6, "the FM clave", "la clave FM", (i) => [0, 3, 6, 10, 12].includes(i), [
    ["rsdecay", both("DECAY left: a dry clave", "DECAY à gauche : une clave sèche"), both("DECAY right: a bell", "DECAY à droite : une cloche")],
    ["rstune", ...LOW_HIGH]]),
  fmhh: fmDrum("OH", 6, "the FM open hi-hat", "le charley ouvert FM", (i) => i % 4 === 2, [
    ["ohdecay", both("DECAY left: short", "DECAY à gauche : court"), both("DECAY right: long", "DECAY à droite : long")],
    ["ohtune", ...LOW_HIGH]]),
  fmcy: fmDrum("CC", 7, "the FM crash", "la crash FM", (i) => i === 0, [
    ["ccdecay", both("DECAY left: short", "DECAY à gauche : court"), both("DECAY right: long", "DECAY à droite : long")],
    ["cctune", ...LOW_HIGH]]),
  fmtom: fmDrum("LT", 10, "the FM low tom", "le tom grave FM", (i) => [0, 6, 12].includes(i), [
    ["ltdecay", both("DECAY left: short", "DECAY à gauche : court"), both("DECAY right: a long sub", "DECAY à droite : un long sub")],
    ["lttune", ...LOW_HIGH]]),
  fxfocus: [fxStart(), fxHold(), fxBoth(), fxRelease()],
  solo: [soloStart(), soloMode(), soloChoose(), soloLeave(), soloClear()],
  chain: [makeBars(), recordBars(), makeB(), playSides(), watchBars(), otherPattern()],
  motion: [startPattern(), recordMove(), playMove(), replaceMove(), eraseMove()],
  poly: [putStepOne(), setLength(), playThree(), showLength(), removeLength()],
  cond: [selectAndFill(), chooseCondition(), giveCondition(), playPasses(), removeCondition()],
  kitlink: [chooseKit(), memory(1, 0, LEFT, { lit: ["kit"], pads: PAT(2), badge: KIT(2) }),
            memory(2, LEFT, RIGHT, { lit: ["ptn"], pads: PAT(1), knobs: { bdtune: LEFT } }), recallOne(), memoryOff()],
  kitlock: [lockOne(), drop(), recallLock(), unlock()],
};
