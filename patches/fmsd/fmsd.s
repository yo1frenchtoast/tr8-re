; FM snare drum for the Roland DSP of the TR-8, in the place of SD model 1 (SD tone 2).
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT). docs/FMSD.md.
; The recipe (two shell modes at 1 : 1.47, a short pitch drop, noise for the wires) is that of the synthetic snare of
; Mutable Instruments Plaits (Emilie Gillet, MIT); here the second mode modulates the first.
; In: A101 trigger, 6016 the noise of the stock tones (the only source of the stock tone's SNAPPY path; its size is not known,
; 0..1 or -1..1), and the parameters that the stock knob functions write for model 1: C013 TUNE (1.36..2.73), C016 DECAY (0.00022..0.00002), C017 SNAPPY (0..2.55), C018 LEVEL.
; Out: A108. State: 014B-0160, inside the stock tone's own cells. No condition flags, no jumps.
; ph_* must name r3 as the middle register: another one encodes another operation.
.free @1 0x0140
f7 r7, r1 | ld r0, [6016]@0 | ld r1, [a101]@1
; noise: low-pass 9 kHz, high-pass 1.2 kHz, limited (the cells can hold another tone's values)
ld r2, [014c]@0
mul r0, r0, #0.445
mac_p1 r0, r2, #0.555, r0
st r0, [014b]@0
ld r3, [014e]@0
mul r4, r0, #0.0755
mac_p1 r4, r3, #0.9245, r4
st r4, [014d]@0
addxy r0, r0, -r4
min r0, r0, #1
max r0, r0, #-1
st r0, [014f]@0
; r0 = trigger on its rising edge, else 0; r4 = the level of the hit
ld r2, [0152]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
mul r4, r0, #0.034
min r4, r4, #1.25
; r7 = decay of the noise per sample, never slower than -0.00003, so a note always ends
ld r7, [c016]@0
mac_p1 r7, r7, #-1.5, #-0.00002
min r7, r7, #-0.000030517578125
; r3 = noise envelope
ld r3, [0154]@0
mac_p1 r3, r3, r7, r3
max r3, r3, r4 | st r1, [0151]@0
min r3, r3, #1.25
st r3, [0153]@0
; r5 = shell envelope, shorter (subxy a, b is b - a, so this one is an addxy)
ld r5, [0156]@0
addxy r7, r7, #-0.00012
mac_p1 r5, r5, r7, r5
max r5, r5, r4 | st r3, [0153]@0
min r5, r5, #1.25
st r5, [0155]@0
; r6 = pitch and FM envelope, 8 ms; its level r4 is at its limit from a middle velocity on
mul r4, r4, #2.35
min r4, r4, #1.25
ld r6, [015a]@0
mul r6, r6, #0.9987
max r6, r6, r4 | st r5, [0155]@0
min r6, r6, #1.25
st r6, [0159]@0
; r5 = shell envelope smoothed (0.25 ms); r2 = its last value
ld r2, [0158]@0
min r2, r2, #2
max r2, r2, #0
mul r5, r5, #0.041667
mac_p1 r5, r2, #0.958333, r5
st r5, [0157]@0
; r0 = 0 on the edge (phase reset), else 1; no reset while the last shell still sounds
mul r0, r0, #8@0:16
min r0, r0, #1
subxy r0, r0, #1
mul r2, r2, #32
min r2, r2, #1
max r0, r0, r2 | st r6, [0159]@0
; r6 = pitch and FM envelope, smoothed in the same way
ld r2, [0160]@0
min r2, r2, #2
max r2, r2, #0
mul r6, r6, #0.041667
mac_p1 r6, r2, #0.958333, r6
st r6, [015f]@0
; r2 = step of the first mode with the pitch drop
ld r1, [c013]@0
mul r1, r1, #0.001875
mul r2, r1, #0.8
mac_p1 r2, r2, r6, r1
; second mode r4, then first mode r7
ld r4, [015c]@0
mul r7, r2, #1.47
mac_p1 r4, r4, r0, r7
ph_wrap r4, r3, r4
st r4, [015b]@0
ld r7, [015e]@0
mac_p1 r7, r7, r0, r2
ph_wrap r7, r3, r7
st r7, [015d]@0
; r0 = sin(pi r4) x FM depth, added to the phase of the first mode
ph_abs r1, r3, r4
subxy r1, r1, #1
mul r0, r4, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
mac_p1 r1, r6, #0.35, #0.08
mac_p1 r7, r0, r1, r7
ph_wrap r7, r3, r7
; r0 = sin(pi r7) x shell envelope
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
mul r0, r0, r5
; plus the noise x its envelope x SNAPPY, then LEVEL
ld r1, [014f]@0
ld r4, [c017]@0
mul r1, r1, r3
mul r1, r1, #1
mac_p1 r0, r1, r4, r0
ld r7, [c018]@0
mul r0, r0, #5.5@0:16
mul r0, r0, r7
st r0, [a108]@0
