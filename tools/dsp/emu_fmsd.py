#!/usr/bin/env python3
"""Run the FM snare drum (patches/fmsd) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmsd.py CLONE [out.wav]          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch
applied. The noise word 6016 comes from another stock program (0178), whose noise instruction the
emulator does not model (it gives a constant). White noise stands for it here: -1..1, and 0..1 in one more case."""
import ctypes, json, os, random, struct, sys, wave
from multiprocessing import Pool
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu')]
import asm, dspref, s1rules
import numpy as np
FS = 96000
# what the stock knob functions write for model 1 (tools/dspknobs.py work/appA.bin sd1)
AT = (0, 64, 128, 192, 255)
TUNE = dict(zip(AT, (1.3647, 1.7278, 2.0905, 2.4152, 2.7348)))
DECAY = dict(zip(AT, (2.2163e-4, 6.3146e-5, 3.6818e-5, 2.5984e-5, 2.0148e-5)))
SNAPPY = dict(zip(AT, (0, .42667, .85667, 1.71, 2.55)))
MAX = .065                      # peak at LEVEL 128 with the strongest trigger: the level of the stock tone (docs/FMSD.md)


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


text = open(os.path.join(HERE, '../../patches/fmsd/fmsd.s')).read()
source = asm.Assembler().assemble(text)
assert source.ok, source.errors
lines = [x for x in text.splitlines() if x.strip() and x[0] not in ';.']
PROGRAM = split(source.words)
peak = lambda x: float(np.abs(x).max())


class Tone:
    def __init__(self, tune=128, snappy=128, decay=128, level=128, low=-1, junk=None):
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM)
        self.rnd, self.low = random.Random(1), low
        if junk is not None:
            for a in range(0x140, 0x1B0):
                self.m.mem[a] = junk
        for a, v in ((0xC013, TUNE[tune]), (0xC016, DECAY[decay]), (0xC017, SNAPPY[snappy]),
                     (0xC018, .005936 * level / 255)):
            self.m.mem[a] = v

    def run(self, secs, trig, gate=.02):
        out = []
        for i in range(int(secs * FS)):
            self.m.mem[0xA101] = trig if i < gate * FS else 0.0
            self.m.mem[0x6016] = self.rnd.uniform(self.low, 1)
            self.m.run_program(self.pid)
            out.append(self.m.mem[0xA108])
            for a, n in ((0, 0x800), (0x2000, 0x400)):          # the rings of banks 0 and 1 move by one word
                ctypes.memmove(self.base + 8 * (a + 1), self.base + 8 * a, 8 * (n - 1))
            self.m.end_sample()
        return np.array(out)


def hit(case):
    knobs = dict(case)
    trig = knobs.pop('trig', 12.25)
    t = Tone(**knobs)
    idle, x = peak(t.run(.03, 0)), t.run(.9, trig)
    p = peak(x)
    env = np.array([peak(x[i:i + 192]) for i in range(0, len(x) - 191, 192)])
    ms = lambda db: 2 * (int(np.nonzero(env > p * 10 ** (-db / 20))[0].max()) + 1)
    sp = np.abs(np.fft.rfft(x[:19200] * np.hanning(38400)[19200:], 1 << 16)) ** 2
    f = np.fft.rfftfreq(1 << 16, 1 / FS)
    low = (f > 80) & (f < 700)
    high = 10 * np.log10(sp[f > 1000].sum() / sp.sum())
    return idle, p, ms(20), ms(40), float(f[low][sp[low].argmax()]), high, peak(x[-960:])


def roll(case):
    """12 hits every 125 ms without noise: the sharpest step, as a part of the peak, beside that of one hit."""
    t = Tone(snappy=0, **case)
    t.run(.01, 0)
    one = Tone(snappy=0, **case).run(.125, 12.25)
    x = np.concatenate([t.run(.125, 12.25) for _ in range(12)])
    return float(np.abs(np.diff(x)).max() / peak(x)), float(np.abs(np.diff(one)).max() / peak(one))


def junk(value):
    x = Tone(junk=value).run(1.0, 0)
    return peak(x), peak(x[-4800:])


def loud(_):
    t = Tone(tune=255, snappy=255, decay=255)
    return max(peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5, 36.5))


if __name__ == '__main__':
    s1rules.check('fmsd', lines)
    # the assembler accepts ph_* with a wrong middle register and encodes another operation
    assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
    pay = json.load(open(os.path.join(HERE, '../../patches/fmsd/payload.json')))['regions'][0]
    shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(pay['data'])) for h in (w >> 16, w & 0xFFFF)]
    assert shipped[:len(source.words)] == source.words, 'payload.json is not built from fmsd.s'
    print('fmsd: %d instructions without the end words, %d bytes' % (len(PROGRAM), len(shipped) * 2))
    cases = [{}] + [{k: v} for k in ('tune', 'snappy', 'decay') for v in AT if v != 128] + \
            [dict(trig=v) for v in (1, 36.5)] + [dict(low=0), dict(low=0, snappy=255)]
    rolls, junks = [dict(decay=v) for v in AT], (500.0, -500.0, 37.3)
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        a, b, c, d = (pool.map_async(f, v, 1) for f, v in ((hit, cases), (roll, rolls), (junk, junks), (loud, [0])))
        print('%-16s peak   ms to 10%%, 1%%   Hz   dB above 1 kHz' % '')
        for case, (idle, p, t20, t40, f0, high, end) in zip(cases, a.get()):
            print('%-16s %.4f %5d %5d %7.0f %7.1f' % (' '.join('%s=%s' % i for i in case.items()), p, t20, t40, f0, high))
            assert idle < 1e-6 and p < MAX and end < .02 * p
        for case, (many, one) in zip(rolls, b.get()):
            print('roll, no noise, DECAY %3d: sharpest step %.3f of the peak (one hit: %.3f)' % (case['decay'], many, one))
            assert many < .1                                   # the attack itself lasts 0.25 ms
        for v, (p, end) in zip(junks, c.get()):
            print('cells full of %6.1f: peak %.4f, after 1 s %.1g' % (v, p, end))
            assert p < MAX and end < 1e-3
        print('fast hits, all knobs at maximum: peak %.4f' % d.get()[0])
        assert d.get()[0] < MAX * 1.5
    if len(sys.argv) > 2:
        x = np.concatenate([Tone(**k).run(.6, 22.1) for k in (dict(snappy=0), {}, dict(snappy=255), dict(tune=0),
                                                              dict(tune=255), dict(decay=0), dict(decay=255))])
        with wave.open(sys.argv[2], 'wb') as f:
            f.setparams((1, 2, FS, 0, 'NONE', ''))
            f.writeframes((x * 30000 / peak(x)).astype('<i2').tobytes())
    print('ALL PASS (emulation only)')
