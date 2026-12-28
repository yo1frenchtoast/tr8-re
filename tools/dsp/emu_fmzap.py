#!/usr/bin/env python3
"""Run the FM zaps (patches/fmtom/zap.s, voices C and D) in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_fmzap.py CLONE [folder for WAV files]          (needs numpy)

CLONE: see emu_fmtom.py, whose machine this test uses."""
import json, math, os, struct, sys, wave
from multiprocessing import get_context
if len(sys.argv) < 2:
    sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu_fmtom import FS, PROGRAM, SOURCE, STOCK, V100, Tone, loudness, peak, s1rules, tom
import numpy as np
VOICES = [(d, v) for d in tom.ZAPS for v in 'CD']
FALL = (.05, .16, .6)                                          # s, DECAY left, middle, right


def pitch(x, at):
    """Pitch at a time, from the zero crossings of 12 periods or fewer around it."""
    i = int(at * FS)
    z = [n + x[n] / (x[n] - x[n + 1]) for n in range(max(1, i - 2400), min(len(x) - 1, i + 2400)) if x[n] < 0 <= x[n + 1]]
    z.sort(key=lambda n: abs(n - i))
    z = sorted(z[:4])
    return (len(z) - 1) * FS / (z[-1] - z[0])


def hit(case):
    k, knobs = case[0], dict(case[1])
    trig = knobs.pop('trig', V100)
    t = Tone(k, **knobs)
    idle, x = peak(t.run(.02, 0)), t.run(2.6 if knobs.get('decay') == 2 else .9, trig)
    e = np.sqrt((x[:len(x) // 480 * 480].reshape(-1, 480) ** 2).mean(1))
    ms = 5 * (int(np.nonzero(e > e.max() * .1)[0].max()) + 1)
    X = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / FS)
    T = FALL[knobs.get('decay', 1)]
    return idle, peak(x), loudness(x), ms, pitch(x, .004), pitch(x, T), 10 * np.log10(X[f > 20000].sum() / X.sum() + 1e-12), peak(x[-960:]), x


def junk(case):
    k, v = case
    x = Tone(k, junk=v).run(1.2, 0)
    return peak(x), peak(x[-9600:])


def roll(k):
    """Hits every 125 ms on a long note: the largest jump between two samples against a single hit, and the peak."""
    t, one = Tone(k, decay=2), Tone(k, decay=2).run(.3, 12.25)
    x = np.concatenate([t.run(.125, v) for v in (12.25, 12.25, 4, 12.25, .5, 12.25)])
    return peak(np.diff(x)) / peak(np.diff(one)), peak(x) / peak(one)


if __name__ == '__main__':
    path = os.path.join(HERE, '../../patches/fmtom/payload_b.json')
    pay = json.load(open(path))['regions'][0]
    shipped = [h for (w,) in struct.iter_unpack('<I', bytes.fromhex(pay['data'])) for h in (w >> 16, w & 0xFFFF)]
    for k in VOICES:
        lines = [x for x in tom.source(*k).splitlines() if x.strip() and x[0] not in ';.']
        s1rules.check('zap %s %s' % k, lines)
        assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
        w = SOURCE[k].words
        if 'draft' not in sys.argv:
            assert any(shipped[i:i + len(w)] == w for i in range(len(shipped))), 'payload_b.json is not built from this source'
        assert len(PROGRAM[k]) + 2 <= STOCK
        print('%s %s: %d instructions' % (*k, len(PROGRAM[k]) + 2))
    cases = [(k, tuple(c.items())) for k in VOICES for c in
             [{}] + [{n: v} for n in ('tune', 'decay') for v in (0, 2)] + [dict(trig=v) for v in (.5, 4, 22.5)]]
    junks = [(k, v) for k in VOICES for v in (500.0, -500.0, 37.3)]
    with get_context('fork').Pool(min(8, os.cpu_count() or 1)) as pool:
        a, c, d = pool.map_async(hit, cases, 1), pool.map_async(junk, junks, 1), pool.map_async(roll, VOICES, 1)
        print('%-19s peak   loudness  ms to -20 dB   Hz at 4 ms   Hz at the end   above 20 kHz' % '')
        length = {}
        for (k, case), (idle, p, db, ms, hz, low, hi, end, x) in zip(cases, a.get()):
            print('%s %s %-13s %.4f %7.1f %8d %12.0f %12.0f %12.1f dB' % (*k, ' '.join('%s=%s' % i for i in case), p, db, ms, hz, low, hi))
            length[k, case] = ms
            assert idle < 1e-6 and p < .06 and end < .1 * p
            if k[1] == 'C' and not (case and case[0][0] == 'trig'):                 # the zero crossings give the pitch of a sine only
                z, y = tom.ZAPS[k[0]], dict(case)
                top, r = z['HZ'][y.get('tune', 1)], z['RATIO']
                want = lambda t: top * (.6 / r + r ** (-t / FALL[y.get('decay', 1)]))
                assert abs(math.log2(hz / want(.004))) < .25 and abs(math.log2(low / want(FALL[y.get('decay', 1)]))) < .4, 'pitch'
            if not case and len(sys.argv) > 2 and os.path.isdir(sys.argv[2]):
                with wave.open(os.path.join(sys.argv[2], 'dsp_%s_%s.wav' % k), 'wb') as f:
                    f.setparams((1, 2, FS, 0, 'NONE', ''))
                    f.writeframes((x / p * 16000).astype('<i2').tobytes())
        for k in VOICES:
            assert length[k, (('decay', 0),)] * 1.8 < length[k, ()] < length[k, (('decay', 2),)] / 1.8, 'DECAY'
        for (k, v), (p, end) in zip(junks, c.get()):
            assert p < .06 and end < 2e-3, (k, v, p, end)
        print('cells full of another tone: loudest %.4f' % max(p for p, _ in c.get()))
        for k, (step, p) in zip(VOICES, d.get()):
            print('%s %s roll: largest step %.2f, peak %.2f of a single hit' % (*k, step, p))
            assert step < 1.5 and p < 1.6
    print('ALL PASS (emulation only)')
