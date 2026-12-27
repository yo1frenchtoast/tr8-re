#!/usr/bin/env python3
"""Run the FM bass drums (patches/fmbd, BD tones 8 and 9) and the stock BD model 2 in enorrmann's DSP emulator. Emulation only.

    python3 -I tools/dsp/emu_tr8.py CLONE appA.bin [out.wav]

CLONE = a clone of github.com/enorrmann/roland-plugout-reveng (MIT, commit 83ead8f) with emu_tr8.patch
applied (`git apply`). The patch adds what the stock TR-8 tone needs: implicit condition flags (their
dsplift.md section 5.1, found on the TB-03) and a second condition word in instruction class 0x590.
appA.bin = the decoded main image (work/appA.bin); it stays out of git."""
import contextlib, ctypes, io, json, math, os, struct, sys, traceback, wave
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
FS = 96000
# what the stock knob functions write for model 2 (tools/dspknobs.py), at knob 0, 64, 128, 192, 255
AT = (0, 64, 128, 192, 255)
TUNE = (-1 / 3, -.16601, .0013072, .16863, 1 / 3)
ATTACK = (.020345, .043629, .074212, .15017, .84106)
DECAY = ((0, .99947, .453, .3, .9992), (.72752, .99955, .454, .20978, .9991), (.84227, .99963, .45502, .19004, .99819),
         (.88901, .99971, .45804, .19506, .99729), (.91408, .99979, .461, .2, .9964))


def main(clone, image, wav=None):
    jobs = [(clone, image, source, k, wav and (wav if not k else wav.replace('.wav', '_hard.wav')))
            for k, source in enumerate(('fmbd.s', 'fmbd_hard.s'))]
    with ProcessPoolExecutor(len(jobs)) as pool:
        results = list(pool.map(run_quiet, jobs))
    print(''.join(text for _, text in results), end='')
    if not all(ok for ok, _ in results):
        sys.exit('FAILED')
    print('ALL PASS (emulation only)')


def run_quiet(job):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            run(*job)
            return True, out.getvalue()
        except Exception:
            traceback.print_exc(file=out)
            return False, out.getvalue()


def run(clone, image, source, k, wav):
    # the hard voice changes by more than its peak from one sample to the next (FM depth, limiter): no test of the largest step
    hard = source == 'fmbd_hard.s'
    sys.path[:0] = [os.path.join(clone, 'asm'), os.path.join(clone, 'examples/from_scratch/emu'),
                    os.path.dirname(HERE)]
    import asm, dspprogs, dspref, s1rules

    def split(w):
        o, i = [], 0
        while i < len(w):
            o.append(list(w[i:i + (w[i] & 31)]))
            i += w[i] & 31
        return o

    class Tone:
        def __init__(self, prog, tune=128, attack=128, decay=128, level=128):
            self.m = dspref.Machine()
            self.base = ctypes.addressof(self.m.mem.a)
            self.pid = self.m.add(prog)
            for a, v in zip(range(0xC002, 0xC00A), (*DECAY[AT.index(decay)], TUNE[AT.index(tune)],
                                                    ATTACK[AT.index(attack)], .063096 * level / 255)):
                self.m.mem[a] = v

        def run(self, secs, trig, gate=.02):
            out = []
            for i in range(int(secs * FS)):
                self.m.mem[0xA100] = trig if i < gate * FS else 0.0
                self.m.run_program(self.pid)
                out.append(self.m.mem[0xA107])
                for a, n in ((0, 0x800), (0x2000, 0x400)):      # the rings of banks 0 and 1 move by one word
                    ctypes.memmove(self.base + 8 * (a + 1), self.base + 8 * a, 8 * (n - 1))
                self.m.end_sample()
            return out

    text = open(os.path.join(HERE, '../../patches/fmbd', source)).read()
    r = asm.Assembler().assemble(text)
    assert r.ok, r.errors
    lines = [x for x in text.splitlines() if x.strip() and x[0] not in ';.']
    s1rules.check(source[:-2], lines)
    fm = split(r.words)
    # the assembler accepts ph_* with a wrong middle register and encodes another operation
    assert all(x.split(',')[1].strip() == 'r3' for x in lines if x.startswith('ph_'))
    img = open(image, 'rb').read()
    # what the patch ships is this source, then the stock end words
    pay = json.load(open(os.path.join(HERE, '../../patches/fmbd/payload.json')))['regions'][k]
    raw = bytes.fromhex(pay['data'])
    shipped = [h for (w,) in struct.iter_unpack('<I', raw) for h in (w >> 16, w & 0xFFFF)]
    assert shipped == r.words + [0x1A03, 0xFF70, 0x00F8, 0x0001], 'payload.json is not built from ' + source
    stock = [i for i in split(dspprogs.stream(img, 0x600871C4, 954)) if i[1:] != [0xFF70, 0x00F8]]
    print('%s: %d instructions, %d bytes; stock: %d instructions' % (source, len(fm), 2 * len(r.words), len(stock)))
    peak = lambda x: max(map(abs, x))

    idles = []

    def measure(prog, trig=12.25, secs=.6, **knobs):
        t = Tone(prog, **knobs)
        idle = peak(t.run(.03, 0))
        assert prog is stock or idle == 0, 'sound without a trigger'
        idles.append(idle)
        x = t.run(secs, trig)
        p = peak(x)
        end = max(i for i, v in enumerate(x) if abs(v) > .1 * p) / 96
        s = x[int(.03 * FS):int(.1 * FS)]
        z = [i for i in range(1, len(s)) if s[i - 1] < 0 <= s[i]]
        return p, end, FS * (len(z) - 1) / (z[-1] - z[0]) if len(z) > 1 else 0, max(abs(a - b) for a, b in zip(x, x[1:]))

    cases = [dict(trig=v) for v in (.5, 1, 1.4, 4, 9, 12.25, 22.1, 36.5)] + [dict(tune=v) for v in (0, 64, 192, 255)] + \
            [dict(attack=v) for v in (0, 64, 192, 255)] + [dict(decay=v) for v in (0, 64, 192, 255)] + [dict(level=255)]
    print('%-18s %-38s %s' % ('', 'stock: peak, ms to 10%, Hz', 'FM: peak, ms to 10%, Hz, largest step'))
    for c in cases:
        a, b = measure(stock, **c), measure(fm, **c)
        print('%-18s %.4f %5.0f %6.1f %18s %.4f %5.0f %6.1f %.4f' % (c, *a[:3], '', *b))
        assert b[0] < .115 and (hard or b[3] < b[0] / 2)
    print('stock tone before its first trigger: peak %.2g' % max(idles))
    t = Tone(fm, attack=255, decay=255)                         # new hits while the last one still sounds
    t.run(.01, 0)
    hits = [peak(t.run(.06, v)) for v in (36.5, 12.25, 36.5, 1, 36.5)]
    print('hits every 60 ms:', ['%.4f' % h for h in hits])
    assert max(hits) < .115
    for dec in (128, 255):                                     # a roll: no step where a hit cuts the tail of the last one
        t = Tone(fm, attack=0, decay=dec)
        t.run(.01, 0)
        x = [v for _ in range(12) for v in t.run(.125, 12.25)]
        top = peak(x)
        step = [abs(a - b) / top for a, b in zip(x, x[1:])]
        cut = max(max(step[n - 300:n + 15]) for n in range(12000, len(x), 12000))      # where a hit cuts the tail
        print('roll every 125 ms, DECAY %d: sharpest step %.3f of the peak, %.3f at the cuts' % (dec, max(step), cut))
        assert cut < (.1 if hard else .05) and (hard or max(step) < .05)
    for junk in (500.0, -500.0, 37.3):                         # cells left by another tone: no loud burst, no lasting sound
        t = Tone(fm)
        for a in range(0x80, 0xB0):
            t.m.mem[a] = junk
        x = t.run(.6, 0)
        print('cells full of %6.1f: peak %.4f, after 0.5 s %.1g' % (junk, peak(x), peak(x[48000:])))
        assert peak(x) < .115 and peak(x[48000:]) < 1e-4
    if wav:
        x = []
        for k in (dict(attack=0), dict(attack=128), dict(attack=255), dict(attack=255, tune=255, decay=0),
                  dict(attack=255, decay=255)):
            x += Tone(fm, **k).run(.6, 22.1)
        g = 30000 / peak(x)
        with wave.open(wav, 'wb') as f:
            f.setparams((1, 2, FS, 0, 'NONE', ''))
            f.writeframes(b''.join(struct.pack('<h', int(g * v)) for v in x))


if __name__ == '__main__':
    main(*sys.argv[1:4])
