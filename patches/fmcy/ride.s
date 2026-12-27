; FM ride for the Roland DSP of the TR-8, as tone 9 of RC, with the knob functions of tone 1 (docs/FMCY.md)
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT). Rules: patches/fmbd/fmbd.s and patches/fmhh/fmhh.s. cy.py puts addresses in the place of the names in <>;
; a name with + is the value of the last sample.
.free @1 0x0140
f7 r7, r1 | ld r1, [<TRIG>]@0
; r0 = trigger on its rising edge, else 0
ld r2, [<T+>]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
; r2 = 1 on a hit, else 0; r4 = level of the hit: 0.28 + 0.0588 x trigger, at most 2 (the velocity curve of the stock hi-hats and cymbals, measured)
mul r2, r0, #8@0:16
min r2, r2, #1
mac_p1 r4, r0, #0.0588, #0.28
min r4, r4, #2
mul r4, r4, r2
; r6 = the level that is kept: a hit puts a new one in its place
ld r6, [<L+>]@0
min r6, r6, #2
max r6, r6, #0
subxy r5, r2, #1
mac_p1 r6, r6, r5, r4
; r7 = decay per sample from DECAY (-0.0005 to 0.00015): 75 ms, 300 ms, 650 ms
ld r7, [<DECAY>]@0
mul r7, r7, #-480
mul r7, r7, #5
addxy r7, r7, #0.216
max r7, r7, #0
mul r7, r7, #-0.0000869
addxy r7, r7, #-0.000016
; the metal part
; a register-only max goes with a store in one instruction: Roland's programs have no other form
ld r3, [<E+>]@0
mac_p1 r3, r3, r7, r3
max r3, r3, r2 | st r6, [<L>]@0
min r3, r3, #1.25
st r3, [<E>]@0
mul r3, r3, r6
ld r5, [<A+>]@0
min r5, r5, #2
max r5, r5, #0
mul r3, r3, #0.125
mac_p1 r3, r5, #0.875, r3
st r3, [<A>]@0
; the ping is 2.3 times shorter
mul r7, r7, #2.3
ld r4, [<D+>]@0
mac_p1 r4, r4, r7, r4
max r4, r4, r2 | st r1, [<T>]@0
min r4, r4, #1.25
st r4, [<D>]@0
mul r4, r4, r6
ld r5, [<B+>]@0
min r5, r5, #2
max r5, r5, #0
mul r4, r4, #0.125
mac_p1 r4, r5, #0.875, r4
st r4, [<B>]@0
; r2 = pitch factor 1 + 0.6 x TUNE: 0.7 to 1.6
ld r1, [<TUNE>]@0
max r1, r1, #-1
min r1, r1, #1
mul r2, r1, #0.6
addxy r2, r2, #1
; two operators, 1210 and 1873 Hz, modulate each other (depth 3), as in the FM hi-hats. To save instructions their sine is a plain parabola
; with a height of 1/4, and the depths have the factor 4
ld r6, [<P1+>]@0
mul r1, r2, #0.02521
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P1>]@0
ld r5, [<Y2+>]@0
mac_p1 r7, r5, #3.82, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r4, r7, r1
ld r6, [<P2+>]@0
mul r1, r2, #0.03902
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P2>]@0
ld r5, [<Y1+>]@0
mac_p1 r7, r5, #3.82, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
; what they hear of each other is the mean with the last value: it steadies the loop
addxy r5, r5, r4
mul r5, r5, #0.5
st r5, [<Y1>]@0
ld r5, [<Y2+>]@0
addxy r5, r5, r0
mul r5, r5, #0.5
st r5, [<Y2>]@0
; third operator r0, 6100 Hz, modulated by the sum (depth 1.5)
addxy r4, r4, r0
ld r6, [<P3+>]@0
mul r1, r2, #0.12708
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P3>]@0
mac_p1 r7, r4, #1.91, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; two high-passes at 4.5 kHz, two low-passes at 10 kHz
ld r1, [<H1+>]@0
mul r4, r0, #0.2551
mac_p1 r1, r1, #0.7449, r4
st r1, [<H1>]@0
mac_p1 r0, r1, #-1, r0
ld r1, [<H2+>]@0
mul r4, r0, #0.2551
mac_p1 r1, r1, #0.7449, r4
st r1, [<H2>]@0
mac_p1 r0, r1, #-1, r0
ld r1, [<M1+>]@0
mul r0, r0, #0.48
mac_p1 r0, r1, #0.52, r0
st r0, [<M1>]@0
ld r1, [<M2+>]@0
mul r0, r0, #0.48
mac_p1 r0, r1, #0.52, r0
st r0, [<M2>]@0
ld r1, [<A+>]@0
mul r0, r0, r1
; the ping: 5293 Hz modulates 3350 Hz, less and less, and more on a strong hit (r5 = amplitude of the ping); its sine is a parabola too
ld r6, [<P5+>]@0
mul r1, r2, #0.11027
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P5>]@0
ph_abs r1, r3, r6
subxy r1, r1, #1
mul r4, r6, r1
ld r5, [<B+>]@0
mac_p1 r7, r5, #1.07, #0.458
mul r7, r7, r4
ld r6, [<P4+>]@0
mul r1, r2, #0.06979
addxy r6, r6, r1
ph_wrap r6, r3, r6
st r6, [<P4>]@0
addxy r7, r7, r6
ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r4, r7, r1
ph_abs r1, r3, r4
mac_p1 r1, r1, #3.6, #3.1
mul r4, r4, r1
; sum, level, output
mul r4, r4, #0.2
mac_p1 r0, r4, r5, r0
; the cells can hold another tone's values when this tone is loaded: without a limit, a click (the sound itself stays below it)
min r0, r0, #2
max r0, r0, #-2
ld r7, [<LEVEL>]@0
mul r0, r0, r7
mul r0, r0, #0.195
st r0, [<OUT>]@0
