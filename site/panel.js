// Schematic of the TR-8 panel and the player of the animated tutorials (scenes.js).
// Our own drawing: only the controls a gesture uses are named, the rest is decoration.
// Nothing here touches the document until createPlayer() is called (tests import CONTROLS).

// Positions follow the layout of the real panel; the drawing is 470 x 300 units.
const INSTRUMENTS = ["BD", "SD", "LT", "MT", "HT", "RS", "HC", "CH", "OH", "CC", "RC"];
const INST_X = [93, 144.5, 183, 208.5, 234.5, 260, 285.5, 311.5, 337, 362.5, 388.5];
const PAD_X = (i) => 81 + i * 23.93;

// id: [x, y, width, height, label, label place] (centre and size). The label is below the button
// unless said otherwise; "|" splits it in two lines.
const BUTTONS = {
  trrec: [32, 98, 21, 11, "TR-REC"],
  clear: [53, 110, 15, 15, "CLEAR"],
  ptn: [32, 122, 21, 11, "PTN SEL"],
  instplay: [32, 157, 16, 10, "INST PLAY"],
  kit: [32, 178, 16, 10, "KIT"],
  inst: [53, 178, 16, 10, "INST"],
  last: [32, 213, 16, 10, "LAST|STEP", "above"],
  scale: [53, 213, 16, 10, "SCALE", "above"],
  a: [32, 234, 16, 10, "A"],
  b: [53, 234, 16, 10, "B"],
  start: [43, 263, 30, 20, "START"],
  tap: [431, 203.5, 22, 11, "TAP", "in"],
  ...Object.fromEntries(INSTRUMENTS.map((n, i) => [n, [INST_X[i], 203.5, 15, 10, n, "above"]])),
  ...Object.fromEntries(Array.from({ length: 16 }, (_, i) => [`pad${i + 1}`, [PAD_X(i), 258, 19, 30, String(i + 1), "above"]])),
};
const DIAL = [431, 55, 18];
// Knobs a tutorial turns: id: [x, y, radius, label]. Their angle is frame.knobs[id] (degrees).
const KNOBS = { bdtune: [80, 85, 7.5, "TUNE"], bdattack: [105.75, 85, 7.5, "ATTACK"], sdtune: [131.25, 85, 7.5, "TUNE"], sdsnappy: [157, 85, 7.5, "SNAPPY"], lttune: [INST_X[2], 85, 7.5, "TUNE"], ltdecay: [INST_X[2], 110, 7.5, "DECAY"], rstune: [INST_X[5], 85, 7.5, "TUNE"], rsdecay: [INST_X[5], 110, 7.5, "DECAY"], ohtune: [INST_X[8], 85, 7.5, "TUNE"], ohdecay: [INST_X[8], 110, 7.5, "DECAY"], cctune: [INST_X[9], 85, 7.5, "TUNE"], ccdecay: [INST_X[9], 110, 7.5, "DECAY"], reverb: [80, 52, 7.5, "REVERB"], delay: [183, 52, 7.5, "DELAY"] };

export const CONTROLS = [...Object.keys(BUTTONS), "dial", ...Object.keys(KNOBS)];

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs, ...kids) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids);
  return e;
}
const text = (x, y, s, cls) => svg("text", { x, y, class: cls }, s);

function drawPanel() {
  const root = svg("svg", { viewBox: "4 5 470 300", class: "tr", "aria-hidden": "true" });
  root.append(svg("rect", { x: 5, y: 6, width: 466, height: 297, rx: 6, class: "tr-body" }));

  // Decoration, unnamed: knobs, faders, buttons that no tutorial uses
  const line = (x1, y1, x2, y2, cls) => root.append(svg("line", { x1, y1, x2, y2, class: cls }));
  const box = (x, y, w, h, cls = "tr-deco") =>
    root.append(svg("rect", { x: x - w / 2, y: y - h / 2, width: w, height: h, rx: 2, class: cls }));
  const knob = (x, y, r) => {
    root.append(svg("circle", { cx: x, cy: y, r, class: "tr-deco" }));
    line(x, y, x, y - r, "tr-mark");
  };

  knob(43, 52, 8);                                                       // volume
  root.append(text(43, 39, "VOLUME", "tr-small"));
  box(53, 157, 16, 10);                                                  // INST REC
  // effects row: reverb, delay, external input
  for (const x of [80, 131, 157, 183, 234, 260, 286, 337, 363]) {
    if (!Object.values(KNOBS).some(([kx, ky]) => kx === x && ky === 52)) knob(x, 52, 7.5);
  }
  for (const x of [105.75, 208.5, 311.5, 388.5]) box(x, 52, 16, 10);
  for (const x of [67, 118.75, 221.5, 324.5]) line(x, 36, x, 66, "tr-sep");
  // instrument columns
  for (const [x, w] of [[92.75, 46.5], [144.5, 47], [183.25, 21.5], [208.5, 21], [234.5, 21], [260, 21],
                        [285.5, 21], [323, 45], [364, 18], [387.5, 20]]) box(x, 72, w, 4);
  for (const x of [80, 105.75, 131.25, 157, ...INST_X.slice(2)]) {
    if (!Object.values(KNOBS).some(([kx, ky]) => kx === x && ky === 85)) knob(x, 85, 7.5);
    if (!Object.values(KNOBS).some(([kx, ky]) => kx === x && ky === 110)) knob(x, 110, 7.5);
  }
  INST_X.forEach((x) => {
    line(x, 131, x, 179, "tr-slot");
    box(x, 155, 15, 11);
  });
  for (const x of [67, 118.75, 170, 247, 298.5, 350, 401.5]) line(x, x === 401.5 ? 108 : 77, x, 209, "tr-sep");
  // tempo column
  knob(431, 149, 15);
  knob(418, 182, 8);
  knob(444, 182, 8);
  root.append(text(431, 132, "TEMPO", "tr-small"), text(416, 171, "SHUFFLE", "tr-small"),
              text(449, 171, "FINE", "tr-small"));
  // the four indicator lines above the pads, cut every 3, 6, 4 and 8 steps
  [3, 6, 4, 8].forEach((n, row) => {
    const y = 220 - 7 + row * 7;
    root.append(svg("circle", { cx: 67, cy: y, r: 2, class: "tr-deco" }));
    for (let i = 0; i < 16; i += n)
      line(PAD_X(i) - 9.5, y, PAD_X(Math.min(i + n, 16) - 1) + 9.5, y, "tr-sep");
  });

  // SCATTER dial, in its frame with its ten lights
  const [dx, dy, dr] = DIAL;
  root.append(svg("rect", { x: 401.5, y: 19, width: 59, height: 84, rx: 3, class: "tr-frame" }));
  for (let i = 0; i < 10; i++) {
    const angle = (108 + i * 36) * Math.PI / 180;           // 0 degrees: right; clockwise
    root.append(svg("circle", { cx: dx + 24.5 * Math.cos(angle), cy: dy + 24.5 * Math.sin(angle),
                                r: 2, class: "tr-deco" }));
  }
  box(417, 94, 17, 10);
  box(442, 94, 21, 10);
  const pointer = svg("line", { x1: dx, y1: dy - 6, x2: dx, y2: dy - dr + 2, class: "tr-pointer" });
  pointer.style.transformOrigin = `${dx}px ${dy}px`;
  const dial = svg("g", { class: "tr-ctl", "data-id": "dial" },
                   svg("circle", { cx: dx, cy: dy, r: dr, class: "tr-face" }),
                   svg("circle", { cx: dx, cy: dy, r: dr - 6, class: "tr-deco" }), pointer);
  root.append(dial, text(dx, 27, "SCATTER", "tr-small"),
              svg("path", { d: `M ${dx - 13} 82 q 13 9 26 0 m -6 -1 l 6 1 l -2 6`, class: "tr-turn" }));

  // display
  const display = text(431, 122.5, "", "tr-digits");
  box(431, 118, 44, 16, "tr-display");

  const parts = { dial, pointer, display, pointers: {} };
  for (const [id, [x, y, r, label]] of Object.entries(KNOBS)) {
    const needle = svg("line", { x1: x, y1: y, x2: x, y2: y - r + 1, class: "tr-pointer" });
    needle.style.transformOrigin = `${x}px ${y}px`;
    parts[id] = svg("g", { class: "tr-ctl", "data-id": id },
                    svg("circle", { cx: x, cy: y, r, class: "tr-face" }), needle);
    parts.pointers[id] = needle;
    root.append(parts[id], text(x, y + r + 7, label, "tr-small"));
  }
  root.append(display);
  for (const [id, [x, y, w, h, label, place]] of Object.entries(BUTTONS)) {
    const pad = id.startsWith("pad");
    const g = svg("g", { class: pad ? "tr-ctl tr-pad" : "tr-ctl", "data-id": id },
                  svg("rect", { x: x - w / 2, y: y - h / 2, width: w, height: h,
                                rx: id === "clear" ? w / 2 : 2, class: "tr-face" }));
    const cls = pad ? "tr-small" : x < 67 && id !== "start" ? "tr-left" : "tr-label";     // narrow left column
    root.append(g);
    if (place === "in") g.append(text(x, y + 2.8, label, cls));
    else label.split("|").forEach((s, i, lines) => root.append(
      text(x, place === "above" ? y - h / 2 - 3 - (lines.length - 1 - i) * 7 : y + h / 2 + 8, s, cls)));
    parts[id] = g;
  }
  // The colour groups of the pads
  ["red", "orange", "yellow", "white"].forEach((c, i) => root.append(svg("rect",
    { x: PAD_X(i * 4) - 9.5, y: 278, width: PAD_X(3) - PAD_X(0) + 19, height: 3, class: `tr-group-${c}` })));
  parts.holds = svg("g", {});
  root.append(parts.holds);
  return { root, parts };
}

const PAD_CLASS = { r: "on", g: "green", y: "yellow", w: "white", R: "cond", B: "blink" };

function draw(parts, frame, holdLabel) {
  for (const id of CONTROLS) {
    const g = parts[id];
    g.classList.toggle("lit", frame.lit.includes(id));
    g.classList.toggle("held", frame.held.includes(id));
    g.classList.toggle("blinking", frame.blink.includes(id));
    g.classList.remove("press", "hit");
    if (frame.sound.includes(id)) g.classList.add("hit");
    if (frame.tap.includes(id)) {
      g.getBoundingClientRect();          // restart the press animation on a repeated tap
      g.classList.add("press");
    }
  }
  for (let i = 0; i < 16; i++) {
    const g = parts[`pad${i + 1}`];
    for (const c of Object.values(PAD_CLASS)) g.classList.remove(c);
    if (PAD_CLASS[frame.pads[i]]) g.classList.add(PAD_CLASS[frame.pads[i]]);
    g.classList.toggle("cursor", frame.cursor === i);
  }
  parts.display.textContent = frame.display;
  parts.pointer.style.transform = `rotate(${frame.dial}deg)`;
  for (const [id, needle] of Object.entries(parts.pointers))
    needle.style.transform = `rotate(${frame.knobs[id] ?? 0}deg)`;
  parts.holds.replaceChildren(...frame.held.map((id) => {
    const [x, y, w, h, , place] = BUTTONS[id];
    const width = holdLabel.length * 5.2 + 8;
    // away from the button's name; CLEAR's tag goes right, above it would hide TR-REC
    const top = id === "clear" ? y - 4.75 : place === "above" ? y + h / 2 + 1 : y - h / 2 - 11;
    const mid = id === "clear" ? x + w / 2 + 3 + width / 2 : x;
    return svg("g", { class: "tr-hold" },
               svg("rect", { x: mid - width / 2, y: top, width, height: 9.5, rx: 2 }),
               text(mid, top + 7.5, holdLabel, "tr-holdtext"));
  }));
}

function button(cls, onclick) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = cls;
  b.addEventListener("click", onclick);
  return b;
}

// scene: [{still, frames}] (scenes.js). Returns {el, goTo, relabel, destroy}.
// options: caption(step) -> Node, labels {play, pause, prev, next, step, hold, name},
// badge(frame.badge) -> string, onStep(step).
export function createPlayer(scene, options) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let opt = options, step = 0, at = 0, playing = !still, visible = false, timer = null;

  const { root, parts } = drawPanel();
  const el = document.createElement("div");
  el.className = "player";
  el.setAttribute("role", "group");
  const badge = document.createElement("span");
  badge.className = "player-badge";
  const stage = document.createElement("div");
  stage.className = "player-stage";
  stage.append(root, badge);
  const caption = document.createElement("p");
  caption.className = "player-caption";
  caption.setAttribute("aria-live", "polite");
  const bar = document.createElement("div");
  bar.className = "player-bar";
  const prev = button("player-btn", () => goTo(step - 1));
  const play = button("player-btn player-play", () => {
    playing = !playing;
    if (playing && step === scene.length - 1 && at === scene[step].frames.length - 1) goTo(0);
    else { label(); schedule(); }
  });
  const next = button("player-btn", () => goTo(step + 1));
  const dots = scene.map((_, i) => button("player-dot", () => goTo(i)));
  bar.append(prev, play, next, ...dots);
  el.append(stage, caption, bar);

  function show() {
    const frame = scene[step].frames[at];
    draw(parts, frame, opt.labels.hold);
    badge.textContent = frame.badge ? opt.badge(frame.badge) : "";
    badge.hidden = !frame.badge;
  }

  function label() {
    el.setAttribute("aria-label", opt.labels.name);
    prev.textContent = "◀";
    next.textContent = "▶";
    play.textContent = playing ? opt.labels.pause : opt.labels.play;
    prev.setAttribute("aria-label", opt.labels.prev);
    next.setAttribute("aria-label", opt.labels.next);
    prev.disabled = step === 0;
    next.disabled = step === scene.length - 1;
    dots.forEach((d, i) => {
      d.textContent = String(i + 1);
      d.setAttribute("aria-label", `${opt.labels.step} ${i + 1}`);
      d.setAttribute("aria-current", String(i === step));
    });
  }

  function enter() {
    caption.replaceChildren(opt.caption(step));
    label();
    show();
    opt.onStep(step);
  }

  function schedule() {
    clearTimeout(timer);
    if (!playing || !visible) return;
    timer = setTimeout(() => {
      if (at + 1 < scene[step].frames.length) { at++; show(); }
      else if (step + 1 < scene.length) { step++; at = 0; enter(); }
      else { playing = false; label(); return; }
      schedule();
    }, scene[step].frames[at].ms);
  }

  // Playing: the step runs from its start. Paused: its most telling frame.
  function goTo(i) {
    step = Math.max(0, Math.min(scene.length - 1, i));
    at = playing ? 0 : scene[step].still;
    enter();
    schedule();
  }

  const watch = new IntersectionObserver((entries) => {
    visible = entries[entries.length - 1].isIntersecting;
    schedule();
  }, { threshold: 0.3 });
  watch.observe(el);
  goTo(0);

  return {
    el,
    goTo,
    relabel(next) { opt = next; enter(); },
    destroy() { clearTimeout(timer); watch.disconnect(); },
  };
}
