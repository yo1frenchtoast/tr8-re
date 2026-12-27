; Two-operator FM bass drum for the Roland DSP of the TR-8, in the place of BD model 2 (BD tone 3).
; Runs on a TR-8 (build 55, 2026-12-27, docs/FMBD.md). Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT).
; In: A100 trigger, and the parameters that the stock knob functions write for model 2: C007 TUNE (-1/3..1/3),
; C008 ATTACK (0.0203..0.841, FM depth here), C004 DECAY (0.453..0.461), C009 LEVEL. Out: A107. State: 0083-0090.
; No condition flags, no jumps. ph_* must name r3 as the middle register: another one encodes another operation.
; The envelopes are limited to 1.25: the cells can hold another tone's values when this tone is loaded.
; The two immediates of a mac_p1 can share bits: "#1, #-0.461" gives a coefficient of 1.19 without a message. Test each pair.
; Only forms of Roland's TR-8 programs: a max of two registers shares its instruction with a store, limits are short immediates.
; build.py adds the end words of the stock tone (1a03 ff70 00f8, 0001).
.free @1 0x0140
f7 r7, r1 | ld r1, [a100]@0
; e = trigger on its rising edge, else 0 (no condition flags needed)
ld r2, [0084]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; amplitude envelope r3, modulation envelope r5 (4 x faster)
; r7 = decay per sample: -0.00041 (DECAY 0) to -0.000047 (DECAY 255), never above -0.00003, so a note always ends
ld r7, [c004]@0
subxy r7, r7, #0.461
mac_p1 r7, r7, #-0.0456, #-0.000047
min r7, r7, #-0.000030517578125
ld r3, [0086]@0
; level of the hit r4: the velocity curve of the stock tone, 0.144 + 0.065 x trigger, at least 0.28125 (a weak step of the
; sequencer gives 0.5 to 4), at most 1; r2 = 1 on a hit, else 0
mul r2, r0, #8@0:16
min r2, r2, #1
mac_p1 r4, r0, #0.065, #0.144
max r4, r4, #0.28125
min r4, r4, #1
mul r4, r4, r2
mac_p1 r3, r3, r7, r3
max r3, r3, r4 | st r1, [202c]@0
min r3, r3, #1.25
st r3, [0085]@0
; r3 = amplitude, smoothed (0.7 ms) so that a new hit makes no step; x 1.41 = 3 dB; r2 = its last value
ld r2, [008e]@0
min r2, r2, #2
max r2, r2, #0
mul r3, r3, #0.022
mac_p1 r3, r2, #0.984375, r3
st r3, [008d]@0
ld r5, [0088]@0
mul r6, r7, #4
mac_p1 r5, r5, r6, r5
max r5, r5, r4 | st r1, [0083]@0
min r5, r5, #1.25
; r0 = 0 on the edge (phase reset), else 1; no reset while the last hit still sounds (r2 above 1/32)
mul r0, r0, #8
min r0, r0, #1
subxy r0, r0, #1
mul r2, r2, #32
min r2, r2, #1
max r0, r0, r2 | st r5, [0087]@0
; r2 = carrier step with pitch sweep
ld r1, [c007]@0
mac_p1 r1, r1, #0.00095, #0.0011875
mul r2, r1, #1.5
mac_p1 r2, r2, r5, r1
; r5 = modulation envelope, smoothed in the same way
ld r4, [0090]@0
min r4, r4, #2
max r4, r4, #0
mul r5, r5, #0.015625
mac_p1 r5, r4, #0.984375, r5
st r5, [008f]@0
; modulator phase r6, ratio 1.4
ld r6, [008a]@0
mul r7, r2, #1.4
mac_p1 r6, r6, r0, r7
ph_wrap r6, r3, r6
st r6, [0089]@0
; carrier phase r7
ld r7, [008c]@0
mac_p1 r7, r7, r0, r2
ph_wrap r7, r3, r7
st r7, [008b]@0
; r0 = sin(pi r6): q = p(1-|p|), sin = q(3.1 + 3.6|q|), error < 0.0011
ph_abs r1, r3, r6
subxy r1, r1, #1
mul r0, r6, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; phase modulation, depth = ATTACK x envelope
ld r1, [c008]@0
mac_p1 r1, r1, #5.6, #-0.114
max r1, r1, #0
min r1, r1, #1.5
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
; the level follows DECAY as the stock tone does: 0.875 in the middle, about 0.5 at both ends (u = 0.461 - C004: 0.008 to 0)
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
