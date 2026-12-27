#!/usr/bin/env python3
"""Run the FM clave and bell (patches/fmrs) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmrs.py CLONE [out.wav]          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch applied."""
import ctypes, json, os, struct, sys, wave
from multiprocessing import Pool
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu')]
import asm, dspref, s1rules
import numpy as np
FS = 96000
# what the stock knob functions of RS tone 3 write (0x6000955F and before, appB)
AT = (0, 64, 128, 192, 255)
TUNE = dict(zip(AT, (-.5, -.31152, .0029451, .44339, 1)))
DECAY = dict(zip(AT, (1.5, .65331, -.0044062, -.47315, -.75)))
MAX = .035                      # peak at LEVEL 128 with a trigger of 12.25


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


text = open(os.path.join(HERE, '../../patches/fmrs/fmrs.s')).read()
source = asm.Assembler().assemble(text)
assert source.ok, source.errors
lines = [x for x in text.splitlines() if x.strip() and x[0] not in ';.']
PROGRAM = split(source.words)
peak = lambda x: float(np.abs(x).max())


class Tone:
    def __init__(self, tune=128, decay=128, level=128, junk=None):
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM)
        if junk is not None:
            for a in range(0xF0, 0x140):
                self.m.mem[a] = junk
        for a, v in ((0xC016, TUNE[tune]), (0xC017, DECAY[decay]), (0xC014, .063096 * level / 255)):
            self.m.mem[a] = v

    def run(self, secs, trig, gate=.02):
        out = []
        for i in range(int(secs * FS)):
            self.m.mem[0x6011] = trig if i < gate * FS else 0.0
            self.m.run_program(self.pid)
            out.append(self.m.mem[0x2001])
            for a, n in ((0, 0x800), (0x2000, 0x400)):          # the rings of banks 0 and 1 move by one word
                ctypes.memmove(self.base + 8 * (a + 1), self.base + 8 * a, 8 * (n - 1))
            self.m.end_sample()
        return np.array(out)


def hit(case):
    knobs = dict(case)
    trig = knobs.pop('trig', 12.25)
    t = Tone(**knobs)
    idle, x = peak(t.run(.03, 0)), t.run(1.5, trig)
    p = peak(x)
    env = np.array([peak(x[i:i + 192]) for i in range(0, len(x) - 191, 192)])
    ms = 2 * (int(np.nonzero(env > p * .1)[0].max()) + 1)
    sp = np.abs(np.fft.rfft(x[:19200] * np.hanning(38400)[19200:], 1 << 16))
    f = np.fft.rfftfreq(1 << 16, 1 / FS)
    return idle, p, ms, float(f[(f > 100)][sp[f > 100].argmax()]), peak(x[-960:])


def roll(decay):
    """12 hits every 62.5 ms: the step at the moment when a hit cuts the last one, as a part of the peak."""
    t, n = Tone(decay=decay), int(.0625 * FS)
    t.run(.01, 0)
    x = np.concatenate([t.run(.0625, 12.25) for _ in range(12)])
    d = np.abs(np.diff(x)) / peak(x)
    return max(float(d[k * n - 60:k * n + 4].max()) for k in range(1, 12))


def junk(value):
    x = Tone(decay=255, junk=value).run(1.6, 0)
    return peak(x), peak(x[144000:])


def loud(_):
    t = Tone(tune=255, decay=255, level=255)
    return max(peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5, 36.5))


if __name__ == '__main__':
    s1rules.check('fmrs', lines)
    # the assembler accepts ph_* with a wrong middle register and encodes another operation
    assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
    pay = json.load(open(os.path.join(HERE, '../../patches/fmrs/payload_b.json')))['regions'][0]
    data = bytes.fromhex(pay['data'])
    at = data.index(struct.pack('<I', 0x2100))
    size, start = struct.unpack_from('<II', data, at + 4)
    program = data[start - pay['addr']:][:size]
    shipped = [h for (w,) in struct.iter_unpack('<I', program) for h in (w >> 16, w & 0xFFFF)]
    assert shipped[:len(source.words)] == source.words and len(shipped) == len(source.words) + 4, 'payload_b.json is not built from fmrs.s'
    print('fmrs: %d instructions without the end words, %d bytes' % (len(PROGRAM), size))
    cases = [{}] + [{k: v} for k in ('tune', 'decay') for v in AT if v != 128] + [dict(trig=v) for v in (.5, 4, 36.5)]
    rolls, junks = AT, (500.0, -500.0, 37.3)
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        a, b, c, d = (pool.map_async(f, v, 1) for f, v in ((hit, cases), (roll, rolls), (junk, junks), (loud, [0])))
        print('%-16s peak   ms to 10%%   Hz' % '')
        for case, (idle, p, ms, f0, end) in zip(cases, a.get()):
            print('%-16s %.4f %5d %9.0f' % (' '.join('%s=%s' % i for i in case.items()), p, ms, f0))
            assert idle < 1e-6 and p < MAX * 2 and end < .05 * p
        for v, step in zip(rolls, b.get()):
            print('roll, DECAY %3d: step at the cuts %.3f of the peak' % (v, step))
            assert step < .4
        for v, (p, end) in zip(junks, c.get()):
            print('cells full of %6.1f: peak %.4f, after 1.5 s %.1g' % (v, p, end))
            assert p < MAX * 2 and end < 2e-3
        print('fast hits, all knobs at maximum: peak %.4f' % d.get()[0])
        assert d.get()[0] < .08
    if len(sys.argv) > 2:
        x = np.concatenate([Tone(**k).run(.7, 12.25) for k in ({}, dict(decay=0), dict(decay=64), dict(decay=192), dict(decay=255),
                                                               dict(tune=0), dict(tune=255))])
        with wave.open(sys.argv[2], 'wb') as f:
            f.setparams((1, 2, FS, 0, 'NONE', ''))
            f.writeframes((x * 30000 / peak(x)).astype('<i2').tobytes())
    print('ALL PASS (emulation only)')
