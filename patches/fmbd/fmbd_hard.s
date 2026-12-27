; Industrial FM bass drum for the Roland DSP of the TR-8, in the place of BD model 8 (BD tone 9, which no pad selects).
; Made from fmbd.s: same inputs, output, envelopes and care for the chip (read the rules there). What is new:
; - the modulator has an inharmonic ratio (2.76) and modulates itself; the depth is about three times that of fmbd.s and a part of it
;   stays for the whole note;
; - the voice is driven into a soft limiter. So the envelopes start at 1 for every hit, and the level of the hit is kept apart
;   (0091/0092, smoothed in 0093/0094) and applied after the limiter: a soft hit stays soft.
; In: A100 trigger, C007 TUNE, C008 ATTACK (FM depth), C004 DECAY, C009 LEVEL. Out: A107. State: 0083-0096.
.free @1 0x0140
f7 r7, r1 | ld r1, [a100]@0
; r0 = trigger on its rising edge, else 0
ld r2, [0084]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; r7 = decay per sample, never above -0.00003, so a note always ends
ld r7, [c004]@0
subxy r7, r7, #0.461
mac_p1 r7, r7, #-0.0456, #-0.000047
min r7, r7, #-0.000030517578125
ld r3, [0086]@0
; r2 = 1 on a hit, else 0; r4 = level of the hit, the velocity curve of fmbd.s
mul r2, r0, #8@0:16
min r2, r2, #1
mac_p1 r4, r0, #0.065, #0.144
max r4, r4, #0.28125
min r4, r4, #1
mul r4, r4, r2
; the level that is kept: a hit puts a new one in its place
ld r6, [0092]@0
min r6, r6, #1
max r6, r6, #0
subxy r5, r2, #1
mac_p1 r6, r6, r5, r4
st r6, [0091]@0
ld r5, [0094]@0
min r5, r5, #1
max r5, r5, #0
mul r6, r6, #0.015625
mac_p1 r6, r5, #0.984375, r6
st r6, [0093]@0
; amplitude envelope r3, modulation envelope r5 (4 x faster), both from 1
mac_p1 r3, r3, r7, r3
max r3, r3, r2 | st r1, [202c]@0
min r3, r3, #1.25
st r3, [0085]@0
ld r5, [0088]@0
mul r6, r7, #4
mac_p1 r5, r5, r6, r5
max r5, r5, r2 | st r1, [0083]@0
min r5, r5, #1.25
; r3 = amplitude, smoothed (0.7 ms); r2 = its last value
ld r2, [008e]@0
min r2, r2, #2
max r2, r2, #0
mul r3, r3, #0.015625
mac_p1 r3, r2, #0.984375, r3
st r3, [008d]@0
; r0 = 0 on the edge (phase reset), else 1; no reset while the last hit still sounds
mul r0, r0, #8
min r0, r0, #1
subxy r0, r0, #1
mul r2, r2, #32
min r2, r2, #1
max r0, r0, r2 | st r5, [0087]@0
; r2 = carrier step with pitch sweep
ld r1, [c007]@0
mac_p1 r1, r1, #0.00095, #0.0011875
mul r2, r1, #2
mac_p1 r2, r2, r5, r1
; r5 = modulation envelope, smoothed in the same way
ld r4, [0090]@0
min r4, r4, #2
max r4, r4, #0
mul r5, r5, #0.015625
mac_p1 r5, r4, #0.984375, r5
st r5, [008f]@0
; modulator phase r6
ld r6, [008a]@0
mul r7, r2, #2.76
mac_p1 r6, r6, r0, r7
ph_wrap r6, r3, r6
st r6, [0089]@0
; carrier phase r7
ld r7, [008c]@0
mac_p1 r7, r7, r0, r2
ph_wrap r7, r3, r7
st r7, [008b]@0
; the modulator modulates itself with its last value
ld r4, [0096]@0
mac_p1 r6, r4, #0.25, r6
ph_wrap r6, r3, r6
; r0 = sin(pi r6): q = p(1-|p|), sin = q(3.1 + 3.6|q|)
ph_abs r1, r3, r6
subxy r1, r1, #1
mul r0, r6, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
st r0, [0095]@0
; phase modulation: depth = ATTACK x (modulation envelope + a part of the amplitude)
mul r4, r3, #0.25
addxy r5, r5, r4
ld r1, [c008]@0
mac_p1 r1, r1, #12, #0.0625
max r1, r1, #0
min r1, r1, #3
mul r1, r1, r5
mac_p1 r7, r0, r1, r7
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; amplitude, drive x 3 and soft limiter: x = -1..1, y = x(1.5 - 0.5 x x)
mul r0, r0, r3
mul r0, r0, #3
min r0, r0, #1
max r0, r0, #-1
mul r1, r0, r0
mac_p1 r1, r1, #-0.5, #1.5
mul r0, r0, r1
; level: as loud as fmbd.s (the limiter and the harmonics add 4.5 dB), then the level of the hit
mul r0, r0, #0.59375
ld r1, [0094]@0
min r1, r1, #1
max r1, r1, #0
mul r0, r0, r1
; the level follows DECAY as the stock tone 3 does
ld r1, [c004]@0
subxy r1, r1, #0.461
mac_p1 r2, r1, #83, #0.5
mac_p1 r1, r1, #-220, #2.32
min r1, r1, #0.875
min r2, r2, #1
mul r2, r2, r1
mul r0, r0, r2
ld r7, [c009]@0
mul r0, r0, r7
st r0, [a107]@0
