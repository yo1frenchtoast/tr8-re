; FM closed and open hi-hat for the Roland DSP of the TR-8, as tone 6 of CH and OH. They run with the knob functions of tone 5 (docs/FMHH.md).
; One text for both: hh.py keeps the lines that start with "CH:" or "OH:" for that drum only, and puts addresses in the place of the names in <>.
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT). Rules: patches/fmbd/fmbd.s.
; Two operators modulate each other (a dense, metallic spectrum), both modulate a third one; then a high-pass at 5 kHz and a low-pass at 10 kHz.
; No condition flags, no jumps. ph_* must name r3 as the middle register. A name with + is the value of the last sample.
.free @1 0x0140
f7 r7, r1 | ld r1, [<TRIG>]@0
; r0 = trigger on its rising edge, else 0
ld r2, [<T+>]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; r2 = 1 on a hit, else 0; r4 = level of the hit: 0.28 + 0.0588 x trigger, at most 2 (the velocity curve of the stock tones 2, measured)
mul r2, r0, #8@0:16
min r2, r2, #1
mac_p1 r4, r0, #0.0588, #0.28
min r4, r4, #2
mul r4, r4, r2
st r1, [<T>]@0
; the level that is kept: a hit puts a new one in its place
ld r6, [<L+>]@0
min r6, r6, #2
max r6, r6, #0
subxy r5, r2, #1
mac_p1 r6, r6, r5, r4
st r6, [<L>]@0
; choke: r0 = 0 on a hit of CH, else 1; r5 = 1 from a hit of OH to the next hit of CH, else 0. CH wins when both come together, as in stock
OH: ld r1, [6012]@0
OH: ld r5, [<K+>]@0
OH: mac_p1 r0, r5, #-2, r1
OH: max r0, r0, #0
OH: mul r0, r0, #8
OH: min r0, r0, #1
OH: subxy r0, r0, #1
OH: ld r5, [<C+>]@0
OH: min r5, r5, #1
OH: max r5, r5, #0
OH: max r5, r5, r2 | st r1, [<K>]@0
OH: mul r5, r5, r0
OH: st r5, [<C>]@0
OH: mul r2, r2, r5
; r7 = decay per sample
CH: ld r7, [c025]@0
CH: subxy r7, r7, #1
CH: mul r7, r7, #500
CH: mul r7, r7, #3.334
CH: addxy r7, r7, #-0.517
CH: max r7, r7, #0
CH: min r7, r7, #1.5
CH: mul r7, r7, r7
CH: mul r7, r7, #-0.00152
CH: addxy r7, r7, #-0.00018
OH: ld r7, [c036]@0
OH: mul r7, r7, #500
OH: mul r7, r7, #5.128
OH: addxy r7, r7, #-0.077
OH: max r7, r7, #0
OH: min r7, r7, #1.5
OH: mul r1, r7, r7
OH: mul r7, r1, r7
OH: mul r7, r7, #-0.0002
OH: addxy r7, r7, #-0.000032
; after a choke the sound ends in about 3 ms
OH: subxy r5, r5, #1
OH: mul r5, r5, #-0.0104
OH: addxy r7, r7, r5
; amplitude envelope r3
ld r3, [<E+>]@0
mac_p1 r3, r3, r7, r3
max r3, r3, r2 | st r6, [<L>]@0
min r3, r3, #1.25
st r3, [<E>]@0
; r3 = amplitude x level, smoothed (0.08 ms)
mul r3, r3, r6
ld r2, [<A+>]@0
min r2, r2, #2
max r2, r2, #0
mul r3, r3, #0.125
mac_p1 r3, r2, #0.875, r3
st r3, [<A>]@0
; r2 = pitch factor 1 + 0.6 x TUNE: 0.52 to 1.3
ld r1, [<TUNE>]@0
max r1, r1, #-1
min r1, r1, #1
mul r2, r1, #0.6
addxy r2, r2, #1
; first operator r4, 1210 Hz, modulated by the second one (depth 3)
ld r6, [<P1+>]@0
mul r1, r2, #0.02521
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P1>]@0
ld r5, [<Y2+>]@0
mac_p1 r7, r5, #0.955, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r4, r0, r1
; second operator r0, 1873 Hz, modulated by the first one
ld r6, [<P2+>]@0
mul r1, r2, #0.03902
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P2>]@0
ld r5, [<Y1+>]@0
mac_p1 r7, r5, #0.955, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; what they hear of each other is the mean with the last value: it steadies the loop
addxy r5, r5, r4
mul r5, r5, #0.5
st r5, [<Y1>]@0
ld r5, [<Y2+>]@0
addxy r5, r5, r0
mul r5, r5, #0.5
st r5, [<Y2>]@0
; third operator r0, 7300 Hz, modulated by the sum (depth 1.5)
addxy r4, r4, r0
ld r6, [<P3+>]@0
mul r1, r2, #0.1521
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P3>]@0
mac_p1 r7, r4, #0.4775, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; two high-passes at 5 kHz
ld r1, [<H1+>]@0
mul r4, r0, #0.279
mac_p1 r1, r1, #0.721, r4
st r1, [<H1>]@0
mac_p1 r0, r1, #-1, r0
ld r1, [<H2+>]@0
mul r4, r0, #0.279
mac_p1 r1, r1, #0.721, r4
st r1, [<H2>]@0
mac_p1 r0, r1, #-1, r0
; two low-passes at 10 kHz
ld r1, [<M1+>]@0
mul r0, r0, #0.48
mac_p1 r0, r1, #0.52, r0
st r0, [<M1>]@0
ld r1, [<M2+>]@0
mul r0, r0, #0.48
mac_p1 r0, r1, #0.52, r0
st r0, [<M2>]@0
; the filters can hold another tone's values when this tone is loaded: without a limit, a burst (the sound itself stays below 0.45)
min r0, r0, #0.5
max r0, r0, #-0.5
; amplitude, level, output
mul r0, r0, r3
ld r7, [<LEVEL>]@0
mul r0, r0, r7
CH: mul r0, r0, #1.2
st r0, [<OUT>]@0
