#!/usr/bin/env python3
"""Run the FM hi-hats (patches/fmhh) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmhh.py CLONE [out.wav]          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch applied."""
import ctypes, json, os, struct, sys, wave
from multiprocessing import Pool
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu'),
                os.path.join(HERE, '../../patches/fmhh')]
import asm, dspref, s1rules, hh
import numpy as np
FS = 96000
# what the stock knob functions of tone 5 write
AT = (0, 64, 128, 192, 255)
TUNE = dict(zip(AT, (-.8, -.49843, .0014725, .2217, .5)))
DECAY = {'CH': (0xC025, dict(zip(AT, (.99909, .99924, .99939, .99954, .99969)))),
         'OH': (0xC036, dict(zip(AT, (4.2e-4, 3.3467e-4, 2.4914e-4, 1.3871e-4, 3e-5))))}
MAX = .03                       # peak at LEVEL 128 with a trigger of 12.25
STOCK = {'CH': 137, 'OH': 176}  # the longest stock program, in instructions, with its end words
peak = lambda x: float(np.abs(x).max()) if len(x) else 0.


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


SOURCE = {d: asm.Assembler().assemble(hh.source(d)) for d in hh.DRUMS}
for r in SOURCE.values():
    assert r.ok, r.errors
PROGRAM = {d: split(r.words) for d, r in SOURCE.items()}


class Tone:
    def __init__(self, drum, tune=128, decay=128, level=128, junk=None):
        self.d = hh.DRUMS[drum]
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM[drum])
        if junk is not None:
            for a in range(self.d['cells'], self.d['cells'] + 0x20):
                self.m.mem[a] = junk
        for a, v in ((self.d['TUNE'], TUNE[tune]), (DECAY[drum][0], DECAY[drum][1][decay]), (self.d['LEVEL'], .063096 * level / 255)):
            self.m.mem[a] = v

    def run(self, secs, trig, ch=0., gate=.02):
        """trig: the drum's own trigger; ch: that of CH, for OH."""
        out, on = [], int(gate * FS)
        for i in range(int(secs * FS)):
            self.m.mem[0x6012] = ch if i < on else 0.
            self.m.mem[self.d['TRIG']] = trig if i < on else 0.
            self.m.run_program(self.pid)
            out.append(self.m.mem[self.d['OUT']])
            for a, n in ((0, 0x800), (0x2000, 0x400)):          # the rings of banks 0 and 1 move by one word
                ctypes.memmove(self.base + 8 * (a + 1), self.base + 8 * a, 8 * (n - 1))
            self.m.end_sample()
        return np.array(out)


def hit(case):
    drum, knobs = case[0], dict(case[1])
    trig = knobs.pop('trig', 12.25)
    t = Tone(drum, **knobs)
    idle, x = peak(t.run(.03, 0)), t.run(1.6 if drum == 'OH' else .5, trig)
    p = peak(x)
    env = np.array([peak(x[i:i + 192]) for i in range(0, len(x) - 191, 192)])
    ms = 2 * (int(np.nonzero(env > p * .1)[0].max()) + 1)
    X = np.abs(np.fft.rfft(x[:9600] * np.hanning(9600))) ** 2
    f = np.fft.rfftfreq(9600, 1 / FS)
    band = X[(f > 5000) & (f < 15000)]
    return idle, p, ms, float((X * f).sum() / X.sum()), float(np.exp(np.log(band + 1e-30).mean()) / band.mean()), peak(x[-960:])


def choke(_):
    """Peaks of OH: before a hit of CH, 5 and 20 ms after it, after the next hit of OH, and with both triggers at once."""
    t = Tone('OH', decay=255)
    a = t.run(.1, 12.25)
    b = t.run(.1, 0, ch=12.25)
    c = t.run(.1, 12.25)
    d = Tone('OH', decay=255).run(.1, 12.25, ch=12.25)
    return peak(a[4800:]), peak(b[480:1920]), peak(b[1920:]), peak(c[4800:]), peak(d[480:]), float(np.abs(np.diff(b[:480])).max() / np.abs(np.diff(a)).max())


def junk(case):
    drum, v = case
    x = Tone(drum, decay=255, junk=v).run(2.0, 0)
    return peak(x), peak(x[-9600:])


def loud(drum):
    t = Tone(drum, tune=255, decay=255, level=255)
    return max(peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5, 36.5))


if __name__ == '__main__':
    for d in hh.DRUMS:
        lines = [x for x in hh.source(d).splitlines() if x.strip() and x[0] not in ';.']
        s1rules.check('fmhh ' + d, lines)
        # the assembler accepts ph_* with a wrong middle register and encodes another operation
        assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
        pay = json.load(open(os.path.join(HERE, '../../patches/fmhh/payload_b.json')))['regions'][0]
        shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(pay['data'])) for h in (w >> 16, w & 0xFFFF)]
        w = SOURCE[d].words
        assert any(shipped[i:i + len(w)] == w for i in range(len(shipped))), 'payload_b.json is not built from fmhh.s'
        print('fmhh %s: %d instructions without the end words' % (d, len(PROGRAM[d])))
        assert len(PROGRAM[d]) + 2 <= STOCK[d]
    cases = [(d, tuple(c.items())) for d in hh.DRUMS for c in
             [{}] + [{k: v} for k in ('tune', 'decay') for v in AT if v != 128] + [dict(trig=v) for v in (.5, 4, 36.5)]]
    junks = [(d, v) for d in hh.DRUMS for v in (500.0, -500.0, 37.3)]
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        a, b, c, d = (pool.map_async(f, v, 1) for f, v in ((hit, cases), (choke, [0]), (junk, junks), (loud, list(hh.DRUMS))))
        print('%-16s peak   ms to 10%%   centroid Hz   flatness 5-15 kHz' % '')
        for (drum, case), (idle, p, ms, f0, flat, end) in zip(cases, a.get()):
            print('%s %-13s %.4f %5d %9.0f %9.2f' % (drum, ' '.join('%s=%s' % i for i in case), p, ms, f0, flat))
            assert idle < 1e-6 and p < MAX * 3 and end < .05 * p and flat > .1
        before, five, twenty, again, both, step = b.get()[0]
        print('OH cut by CH: peak %.4f before, %.4f from 5 ms, %.1g from 20 ms; %.4f after the next OH; both at once: %.1g; step %.2f' %
              (before, five, twenty, again, both, step))
        assert five < .1 * before and twenty < 1e-3 * before and again > .5 * before and both < .01 * before and step < 1.2
        for (drum, v), (p, end) in zip(junks, c.get()):
            print('%s, cells full of %6.1f: peak %.4f, at the end of 2 s %.1g' % (drum, v, p, end))
            assert p < MAX * 3 and end < 2e-3
        for drum, p in zip(hh.DRUMS, d.get()):
            print('%s, fast hits, all knobs at maximum: peak %.4f' % (drum, p))
            assert p < .1
    if len(sys.argv) > 2:
        t = Tone('OH')
        x = np.concatenate([Tone('CH').run(.25, 12.25), Tone('CH', decay=0).run(.25, 12.25), Tone('CH', decay=255).run(.25, 12.25),
                            t.run(.25, 12.25), t.run(.25, 0, ch=12.25), Tone('OH', decay=255).run(1, 12.25)])
        with wave.open(sys.argv[2], 'wb') as f:
            f.setparams((1, 2, FS, 0, 'NONE', ''))
            f.writeframes((x * 30000 / peak(x)).astype('<i2').tobytes())
    print('ALL PASS (emulation only)')
