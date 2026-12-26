; Two-operator FM bass drum for the Roland DSP of the TR-8, in the place of BD model 6.
; EMULATION ONLY: never run on a TR-8. Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT).
; In: A100 trigger, C002 TUNE, C003 ATTACK (FM depth), C004 DECAY, C005 LEVEL. Out: A107. State: 0083-008C.
; No condition flags, no jumps. ph_* must name r3 as the middle register: another one encodes another operation.
; The envelopes are limited to 1.25: the cells can hold another tone's values when this tone is loaded.
; build.py adds the end words of the stock tone (1a03 ff70 00f8, 0001).
.free @1 0x0140
f7 r7, r1 | ld r1, [a100]@0
; e = trigger on its rising edge, else 0 (no condition flags needed)
ld r2, [0084]@0
st r1, [202c]@0
st r1, [0083]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; amplitude envelope r3, modulation envelope r5 (4 x faster)
ld r7, [c004]@0
mul r7, r7, #-0.00187
ld r3, [0086]@0
mul r4, r0, #0.08
min r4, r4, #1.25
mac_p1 r3, r3, r7, r3
max r3, r3, r4
min r3, r3, #1.25
st r3, [0085]@0
ld r5, [0088]@0
mul r6, r7, #4
mac_p1 r5, r5, r6, r5
max r5, r5, r4
min r5, r5, #1.25
st r5, [0087]@0
; r0 = 0 on the edge (phase reset), else 1
mul r0, r0, #8
min r0, r0, #1
subxy r0, r0, #1
; r2 = carrier step with pitch sweep
ld r1, [c002]@0
mul r1, r1, #0.3172
mul r2, r1, #1.5
mac_p1 r2, r2, r5, r1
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
ld r1, [c003]@0
mul r1, r1, r5
mul r1, r1, #0.4
mac_p1 r7, r0, r1, r7
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
mul r0, r0, r3
ld r7, [c005]@0
mul r0, r0, r7
st r0, [a107]@0
