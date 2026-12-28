; FM shaker for the Roland DSP of the TR-8, HC tone 8. It runs with the knob functions of HC tone 2 (docs/FMHC.md).
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT).
; A sine whose phase is modulated by noise, cut in grains: a random draw starts a grain about 2600 times per second, as the beads of a shaker do.
; In: A102 trigger, 6016 noise, C022 LEVEL (0..0.063), C023 (0.99932..0.99967) and C026 (0..4) DECAY, C027 TUNE (-1/3..1/3).
; Out: A109. State: 0214-0221, inside the cells of the stock tone. No condition flags, no jumps.
; ph_* must name r3 as the middle register: another one encodes another operation.
.free @1 0x0140
f7 r7, r1 | ld r0, [6016]@0 | ld r1, [a102]@1
; the modulator: noise below about 9 kHz
ld r2, [0215]@0
mul r7, r0, #0.445
mac_p1 r7, r2, #0.555, r7
st r7, [0214]@0
; the draw: the noise is added to a phase, so every value in -1..1 comes as often, whatever the size of the noise
ld r4, [0217]@0
mac_p1 r4, r0, #0.9, r4
ph_wrap r4, r3, r4
st r4, [0216]@0
; r6 = 0, or for 2.7 % of the samples the strength of a new grain, 0..1
ph_abs r6, r3, r4
addxy r6, r6, #-0.973
max r6, r6, #0
mul r6, r6, #37
; r5 = grain envelope, 0.5 ms
ld r5, [0219]@0
min r5, r5, #1
mul r5, r5, #0.9794
max r5, r5, r6
st r5, [0218]@0
; r0 = trigger on its rising edge, else 0; r2 = 1 on a hit, else 0
ld r2, [021b]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
mul r2, r0, #8@0:16
min r2, r2, #1
; r4 = level of the hit: the softest is 17 dB below the hardest, as with the stock tones (measured, docs/FMHC.md)
mul r4, r0, #0.0299
addxy r4, r4, #0.16
min r4, r4, #1.25
mul r4, r4, r2
; r6 = decay per sample, -0.00053 (DECAY left) to -0.00006
ld r6, [c023]@0
addxy r6, r6, #-1
mul r6, r6, #1.0555
addxy r6, r6, #0.000185
ld r7, [c026]@0
mac_p1 r6, r7, #0.0000266, r6
min r6, r6, #-0.00004
; r3 = envelope
ld r3, [021d]@0
mac_p1 r3, r3, r6, r3
max r3, r3, r4 | st r1, [021a]@0
min r3, r3, #1.25
st r3, [021c]@0
; r7 = envelope with a soft attack: 9 ms, 5 ms for a strong hit
ld r7, [021f]@0
min r7, r7, #1.25
max r7, r7, #0
mac_p1 r1, r3, #0.00093, #0.00116
addxy r2, r3, -r7
mac_p1 r7, r2, r1, r7
st r7, [021e]@0
; r2 = step of the carrier, 3.4 to 11 kHz
ld r1, [c027]@0
mac_p1 r2, r1, #0.2075, #0.2417
mul r2, r2, r1
addxy r2, r2, #0.1292
min r2, r2, #0.3
; the noise moves the step and the phase
ld r6, [0214]@0
mac_p1 r1, r6, #0.9, #1
ld r4, [0221]@0
mac_p1 r4, r2, r1, r4
ph_wrap r4, r3, r4
st r4, [0220]@0
mac_p1 r4, r6, #0.55, r4
ph_wrap r4, r3, r4
; r0 = sin(pi r4): q = p(1-|p|), sin = q(3.1 + 3.6|q|)
ph_abs r1, r3, r4
subxy r1, r1, #1
mul r0, r4, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; the grains over a soft bed, the envelope, LEVEL
mac_p1 r5, r5, #2, #0.1
mul r0, r0, r5
mul r0, r0, r7
ld r7, [c022]@0
mul r0, r0, r7
mul r0, r0, #1.7
st r0, [a109]@0
