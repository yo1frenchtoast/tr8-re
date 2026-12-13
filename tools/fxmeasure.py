#!/usr/bin/env python3
"""Measure the TR-8's reverb and delay types from its USB audio capture (docs/FXCC.md).

The TR-8 must run a build with `fxcc` (effect types by CC 102-104). The tool plays the
sequencer by MIDI clock, sets every instrument level to 0 except the probe instrument, hits the
probe once per take, records the USB capture with PipeWire's pw-record, and writes one WAV per
take and one JSON line of measurements per take.

  python3 -I tools/fxmeasure.py --midi hw:4,0,0 --monitor hw:4,0,1 --out fx all
  python3 -I tools/fxmeasure.py --midi hw:4,0,0 reverb        # without the monitor build

Plans: reverb (8 types x TIME 0/64/127), hidden-reverb (CC 102 = 8-14, the same), delay (CC 103 = 0-15), hidden (CC 103 = 8-15 with
TIME and FEEDBACK at 0/127), all. With --monitor (a build with the MIDI monitor, "TR-8 MIDI 2"),
the knob values and effect types are read before the run and sent back at the end; without it
they stay as the tool left them until the knobs are moved.

Needs numpy, pw-record (PipeWire) and alsa-lib.
"""
import argparse, ctypes, ctypes.util, json, os, subprocess, sys, time, wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import midimon as M  # noqa: E402

RATE = 96000
HIT_AT = 0.5                      # the probe hit, seconds after Start
GATE = 0.02                       # Note On to Note Off of the hit: under ~10 ms the TR-8 may
                                  # miss the note (FINDINGS section 10, "A MIDI note needs a gate")
INSTRUMENTS = {                   # name: (note, level CC, level id in area 1)
    "BD": (36, 24, 0x49), "SD": (38, 29, 0x50), "LT": (43, 48, 0x55), "MT": (47, 51, 0x5A),
    "HT": (50, 54, 0x5F), "RS": (37, 57, 0x64), "HC": (39, 60, 0x69), "CH": (42, 63, 0x6E),
    "OH": (46, 82, 0x73), "CC": (49, 85, 0x78), "RC": (51, 88, 0x7D)}
KNOBS = {                         # name: (CC, id in area 1)
    "reverb time": (89, 0x80), "reverb gate": (90, 0x81), "reverb level": (91, 0x82),
    "delay time": (17, 0x83), "delay feedback": (18, 0x84), "delay level": (16, 0x85)}
AREA1 = 0x60143DBC                # area 1 bank 0: word at AREA1 + 4 * (id - 0x2A)
EFX_TYPES = 0x60143F38            # area 2 slot 0: reverb, delay, side chain type words
TYPE_CC = (102, 103, 104)         # fxcc
NOTE_REVERB_ROW, NOTE_DELAY_ROW = 14, 16
BANDS = [(20, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000),
         (8000, 16000), (16000, 40000)]


# ---- analysis (no hardware; tests/check_fxmeasure.py) ----

def hit_onset(a, level=0.05):
    """Index of the first sample above `level`, or None."""
    m = np.abs(a).max(axis=1)
    return int(np.argmax(m > level)) if m.max() > level else None


def silent(a):
    return not np.any(a)


def band_levels(x):
    s = np.abs(np.fft.rfft(x.sum(axis=1) * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return [float(10 * np.log10(s[(f >= lo) & (f < hi)].sum() + 1e-20)) for lo, hi in BANDS]


def metrics(a):
    """Measurements of one take; `a` starts at the hit (float, shape (n, 2))."""
    hop = RATE // 100
    n = len(a) // hop
    blocks = a[:n * hop].reshape(n, hop, 2)
    eL = np.sqrt((blocks[:, :, 0] ** 2).mean(axis=1))
    eR = np.sqrt((blocks[:, :, 1] ** 2).mean(axis=1))
    e = np.maximum(eL, eR)
    d = 20 * np.log10(e / e.max() + 1e-12)

    def last_above(th):
        i = np.flatnonzero(d > th)
        return int(i[-1] * 10) if len(i) else 0

    echoes, i = [], 6
    while i < n - 1:
        if (e[i] > e.max() * 1e-3 and e[i] == e[max(0, i - 8):i + 8].max()
                and e[i] > 1.5 * e[max(0, i - 6)]):
            side = "L" if eL[i] > 2 * eR[i] else "R" if eR[i] > 2 * eL[i] else "C"
            echoes.append((i * 10, round(float(d[i]), 1), side))
            i += 8
        else:
            i += 1
    tail = a[int(0.15 * RATE):int(2.5 * RATE)]
    live = tail.std() > 1e-7
    return dict(peak=round(float(np.abs(a).max()), 4),
                t20=last_above(-20), t40=last_above(-40), t60=last_above(-60),
                echoes=echoes[:12],
                corr=round(float(np.corrcoef(tail[:, 0], tail[:, 1])[0, 1]), 3) if live else None,
                direct_bands=[round(x, 1) for x in band_levels(a[:int(0.05 * RATE)])],
                tail_bands=[round(x, 1) for x in band_levels(tail)] if live else None)


def hit_events(ch, note, gate=GATE, at=HIT_AT):
    """The probe hit: (seconds after Start, MIDI message). Note Off comes `gate` after Note On."""
    return [(at, [0x90 | ch, note, 127]), (at + gate, [0x80 | ch, note, 0])]


def to_cc(v):
    """A stored 0-255 knob value to the CC value that gives it back (CC v stores v * 255 / 127)."""
    return max(0, min(127, round(v * 127 / 255)))


def plan(name):
    """The takes of a plan: (label, settings {CC: value}, held notes, flush the reverb)."""
    takes = []
    if name in ("reverb", "all"):
        base = {16: 0, 90: 127, 91: 127}
        takes.append(("reverb_dry", {**base, 91: 0}, (), False))
        for t in range(8):
            for tm in (0, 64, 127):
                takes.append((f"rev{t}_time{tm}", {**base, 102: t, 89: tm}, (NOTE_REVERB_ROW,), True))
    if name in ("hidden-reverb", "all"):           # needs efx; types 0, 3, 5, 6 to compare with
        base = {16: 0, 90: 127, 91: 127}
        for t, times in [(t, (64,)) for t in (0, 3, 5, 6)] + [(t, (0, 64, 127)) for t in range(8, 15)]:
            for tm in times:
                takes.append((f"hrev{t}_time{tm}", {**base, 102: t, 89: tm}, (NOTE_REVERB_ROW,), True))
    if name in ("delay", "all"):
        base = {91: 0, 16: 100, 17: 64, 18: 64}
        takes.append(("delay_dry", {**base, 16: 0}, (), True))
        for v in range(16):
            takes.append((f"del{v}", {**base, 103: v}, (NOTE_DELAY_ROW,), False))
    if name in ("hidden", "all"):
        for v in range(8, 16):
            for tm, fb in ((0, 64), (127, 64), (64, 0), (64, 127)):
                takes.append((f"del{v}_t{tm}_f{fb}", {91: 0, 16: 100, 103: v, 17: tm, 18: fb},
                              (NOTE_DELAY_ROW,), False))
    if not takes:
        raise SystemExit(f"unknown plan {name!r}: reverb, hidden-reverb, delay, hidden or all")
    return takes


# ---- hardware ----

class MidiOut:
    """Output only. Do not open the TR-8's MIDI input without reading it: on the unit, a run with
    the input open and never read gave only silent takes (the TR-8's USB sending stalls when the
    computer does not take its MIDI [hyp]; audio came back with the input closed)."""

    def __init__(self, port):
        a = ctypes.CDLL(ctypes.util.find_library("asound") or "libasound.so.2")
        a.snd_rawmidi_write.restype = ctypes.c_ssize_t
        a.snd_strerror.restype = ctypes.c_char_p
        self.a, self.h = a, ctypes.c_void_p()
        r = a.snd_rawmidi_open(None, ctypes.byref(self.h), port.encode(), 0)
        if r < 0:
            raise SystemExit(f"cannot open {port}: {a.snd_strerror(r).decode()}")

    def send(self, msg):
        data = bytes(msg)
        if self.a.snd_rawmidi_write(self.h, data, len(data)) != len(data):
            raise SystemExit("MIDI write failed")

    def close(self):
        if self.h.value:
            self.a.snd_rawmidi_close(self.h)
            self.h.value = None


class Rig:
    def __init__(self, args):
        self.a = args
        self.midi = MidiOut(args.midi)
        self.ch = args.channel - 1
        self.probe = INSTRUMENTS[args.probe]
        os.makedirs(args.out, exist_ok=True)

    def cc(self, n, v):
        self.midi.send([0xB0 | self.ch, n, v])
        time.sleep(0.05)

    def mute_others(self):
        for name, (_, level_cc, _) in INSTRUMENTS.items():
            self.cc(level_cc, 127 if name == self.a.probe else 0)

    def record(self, path, hold, secs):
        rec = subprocess.Popen(["pw-record", "--target", self.a.source, "--rate", str(RATE),
                                "--channels", "2", "--format", "s16", path])
        time.sleep(1.0)
        note, tick = self.probe[0], 60 / self.a.bpm / 24
        for n in hold:
            self.midi.send([0x90 | self.ch, n, 100])
        self.midi.send([0xFA])
        t0, k, events = time.perf_counter(), 0, hit_events(self.ch, note)
        while (now := time.perf_counter() - t0) < secs:
            while events and now >= events[0][0]:
                self.midi.send(events.pop(0)[1])
            if now >= k * tick:
                self.midi.send([0xF8])
                k += 1
            time.sleep(0.0003)
        self.midi.send([0xFC])
        for n in hold:
            self.midi.send([0x80 | self.ch, n, 0])
        time.sleep(0.5)
        rec.terminate()
        rec.wait()
        with wave.open(path) as w:
            return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768.0

    def take(self, label, hold):
        """Record one take. Retries when pw-record gave no audio or a tail still rings."""
        path = os.path.join(self.a.out, label + ".wav")
        for _ in range(4):
            self.mute_others()
            a = self.record(path, hold, 4.0)
            on = hit_onset(a)
            if on is None:                       # pw-record sometimes writes only zeros
                time.sleep(0.5)
                continue
            if silent(a[:int(1.3 * RATE)]):      # nothing before Start + 0.3 s
                return a[on:]
            print(f"  {label}: sound before the hit, waiting", flush=True)
            time.sleep(6)
        return None


def read_state(args):
    """Knob values and effect types, read with the monitor (None without --monitor)."""
    if not args.monitor:
        return None
    with M.Link(args.monitor) as link:
        lo = min(i for *_, i in INSTRUMENTS.values())
        hi = max(i for _, i in KNOBS.values())
        words = M.read_block(link, AREA1 + 4 * (lo - 0x2A), 4 * (hi - lo + 1))
        types = M.read_block(link, EFX_TYPES, 12)
    word = lambda b, i: int.from_bytes(b[4 * i:4 * i + 4], "little", signed=True)
    st = {cc: to_cc(word(words, i - lo)) for _, cc, i in INSTRUMENTS.values()}
    st.update({cc: to_cc(word(words, i - lo)) for cc, i in KNOBS.values()})
    for k, cc in enumerate(TYPE_CC):
        v = word(types, k)
        if 0 <= v <= 15:
            st[cc] = v
    return st


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("plan", help="reverb, hidden-reverb, delay, hidden or all")
    p.add_argument("--midi", default="hw:4,0,0", help='"TR-8 MIDI 1" (amidi -l)')
    p.add_argument("--monitor", help='"TR-8 MIDI 2" of a monitor build: restore the settings')
    p.add_argument("--source", default="alsa_input.usb-Roland_TR-8-01.analog-stereo",
                   help="PipeWire capture node of the TR-8 (pactl list sources short)")
    p.add_argument("--probe", default="SD", choices=list(INSTRUMENTS),
                   help="instrument hit by MIDI; pick one the current pattern does not play")
    p.add_argument("--channel", type=int, default=10, help="the TR-8's MIDI channel (Setup)")
    p.add_argument("--bpm", type=float, default=120)
    p.add_argument("--out", default="fxmeasure")
    args = p.parse_args()

    takes = plan(args.plan)
    saved = read_state(args)
    rig = Rig(args)
    log = open(os.path.join(args.out, "metrics.jsonl"), "a")
    sent = {}
    try:
        for label, settings, hold, flush in takes:
            if flush:
                rig.cc(89, 0)                    # TIME 127 keeps the reverb's tail
                time.sleep(3.0)
                sent[89] = 0
            for cc, v in settings.items():
                if sent.get(cc) != v:
                    rig.cc(cc, v)
                    sent[cc] = v
            time.sleep(0.4)
            a = rig.take(label, hold)
            if a is None:
                rec = dict(name=label, settings=settings, error="no clean take")
                print(f"{label}: no clean take (does the pattern play --probe {args.probe}?)")
            else:
                rec = dict(name=label, settings=settings, **metrics(a))
                print(f"{label}: peak {rec['peak']} -20 dB at {rec['t20']} ms, -40 dB at "
                      f"{rec['t40']} ms, echoes {rec['echoes'][:4]}", flush=True)
            log.write(json.dumps(rec) + "\n")
            log.flush()
    finally:
        if saved:
            for cc, v in saved.items():
                rig.cc(cc, v)
            print("settings sent back:", saved)
        else:
            print("no --monitor: knobs and types stay as set; move the knobs to take them back")
        rig.midi.close()


if __name__ == "__main__":
    main()
