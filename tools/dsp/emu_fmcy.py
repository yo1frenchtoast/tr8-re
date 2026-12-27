#!/usr/bin/env python3
"""Run the FM cymbals (patches/fmcy) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmcy.py CLONE          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch applied."""
import ctypes, json, os, struct, sys
from multiprocessing import Pool
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu'),
                os.path.join(HERE, '../../patches/fmcy')]
import asm, dspref, s1rules, cy
import numpy as np
FS = 96000
# what the stock knob functions write: CC tone 6, RC tone 1
AT = (0, 64, 128, 192, 255)
TUNE = {'CC': dict(zip(AT, (-.8, -.49843, .0014725, .2217, .5))), 'RC': dict(zip(AT, (-.5, -.31152, .0029451, .44339, 1)))}
DECAY = {'CC': dict(zip(AT, (.99988, .99992, .99997, .99998, .99999))), 'RC': dict(zip(AT, (-5e-4, -2.4902e-4, 5.8824e-7, 7.5882e-5, 1.5e-4)))}
STOCK = {'CC': 220, 'RC': 151}  # the longest stock program, in instructions, with its end words
MAX = .05                       # the output limit is 2 x gain x LEVEL: CC 0.035, RC 0.013 with LEVEL in the middle
peak = lambda x: float(np.abs(x).max()) if len(x) else 0.


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


SOURCE = {d: asm.Assembler().assemble(cy.source(d)) for d in cy.DRUMS}
for r in SOURCE.values():
    assert r.ok, r.errors
PROGRAM = {d: split(r.words) for d, r in SOURCE.items()}


class Tone:
    def __init__(self, drum, tune=128, decay=128, level=128, junk=None):
        self.d = cy.DRUMS[drum]
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM[drum])
        if junk is not None:
            for a in range(self.d['cells'], self.d['cells'] + 0x26):
                self.m.mem[a] = junk
        for a, v in ((self.d['TUNE'], TUNE[drum][tune]), (self.d['DECAY'], DECAY[drum][decay]), (self.d['LEVEL'], .063096 * level / 255)):
            self.m.mem[a] = v

    def run(self, secs, trig, gate=.02):
        out, on = [], int(gate * FS)
        for i in range(int(secs * FS)):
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
    idle, x = peak(t.run(.03, 0)), t.run(2 if knobs.get('decay', 0) > 128 else 1, trig)
    e = np.sqrt((x[:len(x) // 960 * 960].reshape(-1, 960) ** 2).mean(1))
    ms = 10 * (int(np.nonzero(e > e.max() * .1)[0].max()) + 1)
    X = np.abs(np.fft.rfft(x[:9600] * np.hanning(9600))) ** 2
    f = np.fft.rfftfreq(9600, 1 / FS)
    return idle, peak(x), ms, float((X * f).sum() / X.sum()), peak(x[-960:])


def junk(case):
    drum, v = case
    x = Tone(drum, junk=v).run(1.5, 0)
    return peak(x), peak(x[-9600:])


def loud(drum):
    t = Tone(drum, tune=255, decay=255, level=255)
    return max(peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5, 36.5))


if __name__ == '__main__':
    pay = json.load(open(os.path.join(HERE, '../../patches/fmcy/payload_b.json')))['regions'][0]
    shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(pay['data'])) for h in (w >> 16, w & 0xFFFF)]
    for d in cy.DRUMS:
        lines = [x for x in cy.source(d).splitlines() if x.strip() and x[0] not in ';.']
        s1rules.check('fmcy ' + d, lines)
        # the assembler accepts ph_* with a wrong middle register and encodes another operation
        assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
        w = SOURCE[d].words
        assert any(shipped[i:i + len(w)] == w for i in range(len(shipped))), 'payload_b.json is not built from this source'
        print('fmcy %s: %d instructions with the end words' % (d, len(PROGRAM[d]) + 2))
        assert len(PROGRAM[d]) + 2 <= STOCK[d]
    cases = [(d, tuple(c.items())) for d in cy.DRUMS for c in
             [{}] + [{k: v} for k in ('tune', 'decay') for v in (0, 255)] + [dict(trig=v) for v in (.5, 4, 36.5)]]
    junks = [(d, v) for d in cy.DRUMS for v in (500.0, -500.0, 37.3)]
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        a, c, d = (pool.map_async(f, v, 1) for f, v in ((hit, cases), (junk, junks), (loud, list(cy.DRUMS))))
        print('%-16s peak   ms to -20 dB   centroid Hz' % '')
        length = {}
        for (drum, case), (idle, p, ms, f0, end) in zip(cases, a.get()):
            print('%s %-13s %.4f %5d %12.0f' % (drum, ' '.join('%s=%s' % i for i in case), p, ms, f0))
            length[drum, case] = ms
            assert idle < 1e-6 and p < MAX and end < .1 * p
        for drum in cy.DRUMS:
            assert length[drum, (('decay', 0),)] * 2 < length[drum, ()] < length[drum, (('decay', 255),)] / 1.5
        for (drum, v), (p, end) in zip(junks, c.get()):
            print('%s, cells full of %6.1f: peak %.4f, at the end of 1.5 s %.1g' % (drum, v, p, end))
            assert p < MAX and end < 2e-3
        for drum, p in zip(cy.DRUMS, d.get()):
            print('%s, fast hits, all knobs at maximum: peak %.4f' % (drum, p))
            assert p < .1
    print('ALL PASS (emulation only)')
