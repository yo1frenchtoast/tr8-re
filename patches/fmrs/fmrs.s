; FM clave and bell for the Roland DSP of the TR-8, as RS tone 6. It runs with the knob functions of RS tone 3 (docs/FMRS.md).
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT). Rules: patches/fmbd/fmbd.s.
; In: 6011 trigger, C016 TUNE (-0.5..1), C017 DECAY (1.5..-0.75), C014 LEVEL. Out: 2001. State: 00FA-0109, inside the stock tones' own cells.
; Two operators, 1 : 2.76 (the second mode of a free bar). No condition flags, no jumps. ph_* must name r3 as the middle register.
.free @1 0x0140
f7 r7, r1 | ld r1, [6011]@0
; r0 = trigger on its rising edge, else 0
ld r2, [00fb]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; r2 = 1 on a hit, else 0; r4 = level of the hit: 0.0816 x trigger, from 0.0078 to 2
mul r2, r0, #8@0:16
min r2, r2, #1
mul r4, r0, #0.0816
max r4, r4, #0.0078125
min r4, r4, #2
mul r4, r4, r2
; the level that is kept: a hit puts a new one in its place
ld r6, [00fd]@0
min r6, r6, #2
max r6, r6, #0
subxy r5, r2, #1
mac_p1 r6, r6, r5, r4
st r6, [00fc]@0
; r7 = decay per sample: x = DECAY + 0.75, -(0.00049 x x + 0.000026), never above -0.00003, so a note always ends
ld r7, [c017]@0
addxy r7, r7, #0.75
max r7, r7, #0
mul r7, r7, r7
mul r7, r7, #-0.00049
addxy r7, r7, #-0.000026
min r7, r7, #-0.000030517578125
; amplitude envelope r3
ld r3, [00ff]@0
mac_p1 r3, r3, r7, r3
max r3, r3, r2 | st r1, [00fa]@0
min r3, r3, #1.25
st r3, [00fe]@0
; modulation envelope r5, 2.5 x faster
ld r5, [0101]@0
mul r6, r7, #2.5
mac_p1 r5, r5, r6, r5
max r5, r5, r2 | st r3, [00fe]@0
min r5, r5, #1.25
st r5, [0100]@0
; r3 = amplitude x level, smoothed (0.08 ms); r2 = its last value
ld r1, [00fc]@0
mul r3, r3, r1
ld r2, [0103]@0
min r2, r2, #2
max r2, r2, #0
mul r3, r3, #0.125
mac_p1 r3, r2, #0.875, r3
st r3, [0102]@0
; r0 = 0 on the edge (phase reset), else 1; no reset while the last hit still sounds
mul r0, r0, #8
min r0, r0, #1
subxy r0, r0, #1
mul r2, r2, #64
min r2, r2, #1
max r0, r0, r2 | st r5, [0100]@0
; r5 = modulation envelope, smoothed in the same way
ld r4, [0109]@0
min r4, r4, #2
max r4, r4, #0
mul r5, r5, #0.0625
mac_p1 r5, r4, #0.9375, r5
st r5, [0108]@0
; r2 = carrier step, 1250 Hz with TUNE in the middle
ld r1, [c016]@0
max r1, r1, #-0.75
min r1, r1, #1.5
mac_p1 r2, r1, #0.026, #0.026
; modulator phase r6, carrier phase r7
ld r6, [0105]@0
mul r7, r2, #2.76
mac_p1 r6, r6, r0, r7
ph_wrap r6, r3, r6
st r6, [0104]@0
ld r7, [0107]@0
mac_p1 r7, r7, r0, r2
ph_wrap r7, r3, r7
st r7, [0106]@0
; r0 = sin(pi r6): q = p(1-|p|), sin = q(3.1 + 3.6|q|)
ph_abs r1, r3, r6
subxy r1, r1, #1
mul r0, r6, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; phase modulation: depth = modulation envelope x (0.2 + 0.3 x level of the hit)
ld r1, [00fc]@0
min r1, r1, #1
mul r1, r1, #0.3
addxy r1, r1, #0.2
mul r1, r1, r5
mac_p1 r7, r0, r1, r7
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
mul r0, r0, r3
; a long note is quieter: 0.5 + 0.22 x, at most 1; so the loudness over DECAY is close to that of RS tone 3
ld r1, [c017]@0
mul r1, r1, #0.22
addxy r1, r1, #0.665
max r1, r1, #0.5
min r1, r1, #1
mul r0, r0, r1
; level
ld r7, [c014]@0
mul r0, r0, r7
st r0, [2001]@0
