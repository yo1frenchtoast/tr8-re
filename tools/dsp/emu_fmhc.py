#!/usr/bin/env python3
"""Run the FM shaker (patches/fmhc) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmhc.py CLONE [out.wav]          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch applied.
The noise word 6016 comes from another stock program, which the emulator does not model. White noise stands for it: -1..1, and smaller or
of another shape in some cases, because the real one is known by its level only."""
import ctypes, json, os, random, struct, sys, wave
from multiprocessing import Pool
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu')]
import asm, dspref, s1rules
import numpy as np
FS = 96000
# what the stock knob functions write for tone 2 (tests/emu_fmhc.py checks the ends)
AT = (0, 64, 128, 192, 255)
TUNE = dict(zip(AT, (-.33333, -.16601, .0013072, .16863, .33333)))
DECAY = dict(zip(AT, ((.99932, 0), (.9995, .50196), (.99961, 1.0079), (.99967, 2.2677), (.99967, 4))))
NOISE = {'even': lambda r: r.uniform(-1, 1), 'small': lambda r: r.uniform(-.5, .5), 'normal': lambda r: max(-1, min(1, r.gauss(0, .45))),
         '0..1': lambda r: r.uniform(0, 1)}
MAX = .11                       # peak at LEVEL 128 with the strongest trigger; on the unit the stock HC tones peak 6 dB higher (docs/FMHC.md)


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


text = open(os.path.join(HERE, '../../patches/fmhc/fmhc.s')).read()
source = asm.Assembler().assemble(text)
assert source.ok, source.errors
lines = [x for x in text.splitlines() if x.strip() and x[0] not in ';.']
PROGRAM = split(source.words)
peak = lambda x: float(np.abs(x).max())


class Tone:
    def __init__(self, tune=128, decay=128, level=128, noise='even', junk=None):
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM)
        self.rnd, self.noise = random.Random(1), NOISE[noise]
        if junk is not None:
            for a in range(0x210, 0x250):
                self.m.mem[a] = junk
        for a, v in ((0xC022, .063096 * level / 255), (0xC023, DECAY[decay][0]), (0xC026, DECAY[decay][1]), (0xC027, TUNE[tune])):
            self.m.mem[a] = v

    def run(self, secs, trig, gate=.02):
        out, grains, last = [], 0, 0
        for i in range(int(secs * FS)):
            self.m.mem[0xA102] = trig if i < gate * FS else 0.0
            self.m.mem[0x6016] = self.noise(self.rnd)
            self.m.run_program(self.pid)
            out.append(self.m.mem[0xA109])
            g = self.m.mem[0x218]
            grains, last = grains + (g > last), g
            for a, n in ((0, 0x800), (0x2000, 0x400)):          # the rings of banks 0 and 1 move by one word
                ctypes.memmove(self.base + 8 * (a + 1), self.base + 8 * a, 8 * (n - 1))
            self.m.end_sample()
        self.grains = grains / secs
        return np.array(out)


def hit(case):
    knobs = dict(case)
    trig = knobs.pop('trig', 12.25)
    t = Tone(**knobs)
    idle, x = peak(t.run(.03, 0)), t.run(.9, trig)
    env = np.convolve(x ** 2, np.ones(960) / 960, 'same') ** .5
    top = int(env.argmax())
    ms = (int(np.nonzero(env > env.max() / 10)[0].max()) - top) / 96
    sp, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / FS)
    return idle, peak(x), float(env.max()), top / 96, ms, float((sp * f).sum() / sp.sum()), t.grains, peak(x[-960:])


def junk(value):
    x = Tone(junk=value).run(1.0, 0)
    return peak(x), peak(x[-4800:])


def loud(_):
    t = Tone(tune=255, decay=255)
    return max(peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5, 36.5))


if __name__ == '__main__':
    s1rules.check('fmhc', lines)
    # the assembler accepts ph_* with a wrong middle register and encodes another operation
    assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
    pay = os.path.join(HERE, '../../patches/fmhc/payload.json')
    if os.path.exists(pay):
        code = next(r for r in json.load(open(pay))['regions'] if r['section'] == '.dsp_hc')
        shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(code['data'])) for h in (w >> 16, w & 0xFFFF)]
        assert shipped[:len(source.words)] == source.words, 'payload.json is not built from fmhc.s'
    print('fmhc: %d instructions without the end words, %d bytes with them' % (len(PROGRAM), 2 * len(source.words) + 8))
    cases = [{}] + [{k: v} for k in ('tune', 'decay') for v in AT if v != 128] + [dict(trig=v) for v in (.5, 1, 4, 21, 36.5)] + [dict(noise=n) for n in NOISE if n != 'even']
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        a, b, c = (pool.map_async(f, v, 1) for f, v in ((hit, cases), (junk, (500.0, -500.0, 37.3)), (loud, [0])))
        print('%-14s peak   rms    ms to the top, then to 10 %%   centre Hz   grains/s' % '')
        for case, (idle, p, rms, rise, fall, centre, grains, end) in zip(cases, a.get()):
            print('%-14s %.4f %.4f %6.0f %6.0f %18.0f %9.0f' % (' '.join('%s=%s' % i for i in case.items()), p, rms, rise, fall, centre, grains))
            assert idle < 1e-6 and p < MAX and end < .05 * p and 1500 < grains < 3500
        for v, (p, end) in zip((500.0, -500.0, 37.3), b.get()):
            print('cells full of %6.1f: peak %.4f, after 1 s %.1g' % (v, p, end))
            assert p < MAX * 1.5 and end < 1e-3
        print('fast hits, all knobs at maximum: peak %.4f' % c.get()[0])
        assert c.get()[0] < MAX * 1.5
    if len(sys.argv) > 2:
        beat = lambda **k: (lambda t: np.concatenate([t.run(.134, v) for v in (22, 5, 12, 5) * 2]))(Tone(**k))
        x = np.concatenate([beat(**k) for k in ({}, {}, dict(tune=0), dict(tune=255), dict(decay=0), dict(decay=255))])
        with wave.open(sys.argv[2], 'wb') as f:
            f.setparams((1, 2, FS, 0, 'NONE', ''))
            f.writeframes((x * 28000 / peak(x)).astype('<i2').tobytes())
    print('ALL PASS (emulation only)')
