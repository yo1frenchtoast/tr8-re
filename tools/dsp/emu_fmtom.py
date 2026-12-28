#!/usr/bin/env python3
"""Run the FM toms (patches/fmtom) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmtom.py CLONE [folder for WAV files]          (needs numpy)

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch applied."""
import ctypes, json, os, struct, sys, wave
from multiprocessing import get_context
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(sys.argv[1], 'asm'), os.path.join(sys.argv[1], 'examples/from_scratch/emu'),
                os.path.join(HERE, '../../patches/fmtom')]
import asm, dspref, s1rules, tom
import numpy as np
FS = 96000
# what the stock knob functions of tone 9 write for 0, 128, 255 (docs/FINDINGS.md section 10)
TUNE = {'LT': (.00439, .005896, .00739), 'MT': (.006812, .008318, .009812), 'HT': (.011917, .013423, .014917)}
DECAY = (.062969, .04289, .022969)
STOCK = 210                     # the longest stock program of each tom, in instructions, with its end words
HZ = {'LT': (45, 62.5, 80), 'MT': (68, 91.5, 115), 'HT': (100, 135, 170)}
V100 = 12.25                    # trigger of a MIDI note at velocity 100, and of a step with full accent
VOICES = [(d, v) for d in tom.DRUMS for v in 'AB']
ALL = [(d, v) for d in tom.DRUMS for v in 'ABCD']  # C and D: emu_fmzap.py
peak = lambda x: float(np.abs(x).max()) if len(x) else 0.


def split(w):
    o, i = [], 0
    while i < len(w):
        o.append(list(w[i:i + (w[i] & 31)]))
        i += w[i] & 31
    return o


SOURCE = {k: asm.Assembler().assemble(tom.source(*k)) for k in ALL}
for r in SOURCE.values():
    assert r.ok, r.errors
PROGRAM = {k: split(r.words) for k, r in SOURCE.items()}


def loudness(x):
    """Loudest 100 ms with K-weighting (ITU-R BS.1770, analogue prototypes), dB."""
    n = 1 << 18
    f = np.fft.rfftfreq(n, 1 / FS)
    s, f0, q, g = 1j * f, 1681.97, .7072, 10 ** (3.99984 / 20)
    w = s * s / (s * s + s * 38.135 / .5003 + 38.135 ** 2) * (g * s * s + g ** .4997 * s * f0 / q + f0 * f0) / (s * s + s * f0 / q + f0 * f0)
    y = np.cumsum(np.r_[0, np.fft.irfft(np.fft.rfft(x, n) * w, n)[:len(x)] ** 2])
    return 10 * np.log10((y[9600:] - y[:-9600]).max() / 9600 + 1e-15)


class Tone:
    def __init__(self, k, tune=1, decay=1, level=128, junk=None):
        self.d = tom.DRUMS[k[0]]
        self.m = dspref.Machine()
        self.base = ctypes.addressof(self.m.mem.a)
        self.pid = self.m.add(PROGRAM[k])
        if junk is not None:
            for a in range(self.d['cells'], self.d['cells'] + 0x14):
                self.m.mem[a] = junk
        for a, v in ((self.d['TUNE'], TUNE[k[0]][tune]), (self.d['DECAY'], DECAY[decay]), (self.d['LEVEL'], .063096 * level / 255)):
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
    k, knobs = case[0], dict(case[1])
    trig = knobs.pop('trig', V100)
    t = Tone(k, **knobs)
    idle, x = peak(t.run(.02, 0)), t.run(1.7 if knobs.get('decay') == 2 else .9, trig)
    e = np.sqrt((x[:len(x) // 1920 * 1920].reshape(-1, 1920) ** 2).mean(1))
    ms = 20 * (int(np.nonzero(e > e.max() * .1)[0].max()) + 1)
    X = np.abs(np.fft.rfft(x[:9600] * np.hanning(19200)[9600:], 1 << 19)) ** 2     # the first 100 ms, the attack included
    f = np.fft.rfftfreq(1 << 19, 1 / FS)
    late = x[int(.15 * FS):int(.55 * FS)]
    Y = np.abs(np.fft.rfft(late * np.hanning(len(late)), 1 << 19))
    return idle, peak(x), loudness(x), ms, float(f[Y.argmax()]), 10 * np.log10(X[f > 300].sum() / X.sum() + 1e-12), peak(x[-960:]), x


def junk(case):
    k, v = case
    x = Tone(k, junk=v).run(1.2, 0)
    return peak(x), peak(x[-9600:])


def roll(k):
    """Hard and soft hits every 125 ms on a long note: the largest jump between two samples, as a part of the peak (BD pad 8: 3 %, no click by ear).
    The FM attack of voice B has larger steps of its own: there, against a single hit."""
    t = Tone(k, decay=2)
    one = Tone(k, decay=2).run(.3, 12.25)
    x = np.concatenate([t.run(.125, v) for v in (12.25, 12.25, 4, 12.25, .5, 12.25)])
    return peak(np.diff(x)) / peak(x), peak(x), peak(one), peak(np.diff(one)) / peak(one)


if __name__ == '__main__':
    path = os.path.join(HERE, '../../patches/fmtom/payload_b.json')
    pay = json.load(open(path))['regions'][0] if os.path.exists(path) else sys.exit('payload_b.json is missing') if len(sys.argv) < 3 else None
    shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(pay['data'])) for h in (w >> 16, w & 0xFFFF)] if pay else None
    for k in VOICES:
        lines = [x for x in tom.source(*k).splitlines() if x.strip() and x[0] not in ';.']
        s1rules.check('fmtom %s %s' % k, lines)
        # the assembler accepts ph_* with a wrong middle register and encodes another operation
        assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
        w = SOURCE[k].words
        assert shipped is None or any(shipped[i:i + len(w)] == w for i in range(len(shipped))), 'payload_b.json is not built from this source'
        assert len(PROGRAM[k]) + 2 <= STOCK
    cases = [(k, tuple(c.items())) for k in VOICES for c in
             [{}] + [{n: v} for n in ('tune', 'decay') for v in (0, 2)] + [dict(trig=v) for v in (.5, 1, 2.6, 4, 5.8, 22.5)]]
    junks = [(k, v) for k in VOICES for v in (500.0, -500.0, 37.3)]
    with get_context('fork').Pool(min(8, os.cpu_count() or 1)) as pool:
        a, c, d = pool.map_async(hit, cases, 1), pool.map_async(junk, junks, 1), pool.map_async(roll, VOICES, 1)
        print('%-19s peak   loudness  ms to -20 dB   Hz   above 300 Hz' % '')
        length = {}
        for (k, case), (idle, p, db, ms, hz, hi, end, x) in zip(cases, a.get()):
            print('%s %s %-13s %.4f %7.1f %8d %8.1f %8.1f dB' % (*k, ' '.join('%s=%s' % i for i in case), p, db, ms, hz, hi))
            length[k, case] = ms
            assert idle < 1e-6 and p < .06 and end < .1 * p
            if not case or case[0][0] == 'tune':
                want = HZ[k[0]][case[0][1] if case else 1]
                assert .97 * want < hz < 1.08 * want, 'pitch'
            if not case and len(sys.argv) > 2:
                with wave.open(os.path.join(sys.argv[2], 'dsp_%s_%s.wav' % k), 'wb') as f:
                    f.setparams((1, 2, FS, 0, 'NONE', ''))
                    f.writeframes((x / p * 16000).astype('<i2').tobytes())
        for k in VOICES:
            assert length[k, (('decay', 0),)] * 1.8 < length[k, ()] < length[k, (('decay', 2),)] / 1.8, 'DECAY'
        for (k, v), (p, end) in zip(junks, c.get()):
            assert p < .06 and end < 2e-3, (k, v, p, end)
        print('cells full of another tone: loudest %.4f' % max(p for p, _ in c.get()))
        for k, (step, p, one, own) in zip(VOICES, d.get()):
            print('%s %s roll: largest step %.1f %% of the peak (single hit: %.1f %%), peak %.2f of a single hit' % (*k, 100 * step, 100 * own, p / one))
            assert step < max(.03, 1.3 * own) and p < 1.6 * one
    print('ALL PASS (emulation only)')
