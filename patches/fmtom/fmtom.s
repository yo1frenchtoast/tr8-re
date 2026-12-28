; FM toms for the Roland DSP of the TR-8, LT, MT and HT tones 10 (voice A) and 11 (voice B). They run with the knob functions of tone 9 (docs/FMTOM.md).
; Source for asm/asm.py of enorrmann/roland-plugout-reveng (MIT). Rules: patches/fmbd/fmbd.s. tom.py puts the addresses and constants in the place of <...>;
; a line that starts with "B: " is in voice B only. No condition flags, no jumps. ph_* must name r3 as the middle register.
; A sine with a pitch drop and a soft saturation. B adds a second operator at 1.41, for the attack.
.free @1 0x0140
f7 r7, r1 | ld r1, [<TRIG>]@0
; r0 = trigger on its rising edge, else 0; r2 = 1 on a hit, else 0
ld r2, [<T+>]@0
mac_p1 r0, r2, #-2, r1
max r0, r0, #0
mul r2, r0, #8@0:16
min r2, r2, #1
; r4 = level of the hit: the velocity curve of the stock tone 2, at most 1.25
mul r4, r0, #0.044
addxy r4, r4, #0.081
min r4, r4, #1.25
mul r4, r4, r2
; the level that is kept: a hit puts a new one in its place
ld r6, [<L+>]@0
min r6, r6, #2
max r6, r6, #0
subxy r5, r2, #1
mac_p1 r6, r6, r5, r4
st r6, [<L>]@0
; r7 = decay per sample
ld r7, [<DECAY>]@0
addxy r7, r7, #-0.022969
mul r7, r7, #25
max r7, r7, #0
min r7, r7, #1
mul r7, r7, r7
mul r7, r7, #-<D1>
addxy r7, r7, #-<D0>
; amplitude envelope r3
ld r3, [<E+>]@0
mac_p1 r3, r3, r7, r3
max r3, r3, r2 | st r1, [<T>]@0
min r3, r3, #1.25
st r3, [<E>]@0
; envelope of the pitch drop and of the FM r5, 18 ms
ld r5, [<P+>]@0
mul r6, r5, #-0.00058
addxy r5, r5, r6
max r5, r5, r2 | st r3, [<E>]@0
min r5, r5, #1.25
st r5, [<P>]@0
; r3 = amplitude, smoothed (0.7 ms) so that a new hit makes no step; r2 = its last value
ld r2, [<A+>]@0
min r2, r2, #2
max r2, r2, #0
mul r3, r3, #0.015625
mac_p1 r3, r2, #0.984375, r3
st r3, [<A>]@0
; the level, smoothed in the same way
ld r4, [<V+>]@0
min r4, r4, #2
max r4, r4, #0
ld r6, [<L>]@0
mul r6, r6, #0.015625
mac_p1 r4, r4, #0.984375, r6
st r4, [<V>]@0
; r0 = 0 on the edge (phase reset), else 1; no reset while the last hit still sounds
mul r0, r0, #8
min r0, r0, #1
subxy r0, r0, #1
mul r2, r2, #32
min r2, r2, #1
max r0, r0, r2 | st r5, [<P>]@0
; r5 = the second envelope, smoothed in the same way
ld r6, [<S+>]@0
min r6, r6, #2
max r6, r6, #0
mul r5, r5, #0.015625
mac_p1 r5, r6, #0.984375, r5
st r5, [<S>]@0
; r2 = step of the carrier: x (1 + (0.55 + 0.35 x level) x second envelope + 0.1 x amplitude)
ld r1, [<TUNE>]@0
addxy r1, r1, #-<T0>
mul r1, r1, #<SLOPE>
max r1, r1, #0
min r1, r1, #0.015625
mac_p1 r4, r4, #0.35, #0.55
mul r4, r4, r5
mul r6, r3, #0.1
addxy r4, r4, r6
mac_p1 r2, r1, r4, r1
; the modulator
B: ld r6, [<M+>]@0
B: mul r7, r2, #1.41
B: mac_p1 r6, r6, r0, r7
B: ph_wrap r6, r3, r6
B: st r6, [<M>]@0
; carrier phase r7
ld r7, [<C+>]@0
mac_p1 r7, r7, r0, r2
ph_wrap r7, r3, r7
st r7, [<C>]@0
; r0 = sin(pi r6): q = p(1-|p|), sin = q(3.1 + 3.6|q|); depth = second envelope x (0.35 + 0.6 x level) + 0.038 x amplitude
B: ph_abs r1, r3, r6
B: subxy r1, r1, #1
B: mul r0, r6, r1
B: ph_abs r1, r3, r0
B: mac_p1 r1, r1, #3.6, #3.1
B: mul r0, r0, r1
B: ld r1, [<V>]@0
B: min r1, r1, #1
B: mac_p1 r1, r1, #0.6, #0.35
B: mul r1, r1, r5
B: mul r6, r3, #0.038
B: addxy r1, r1, r6
B: mac_p1 r7, r0, r1, r7
B: ph_wrap r7, r3, r7
ph_abs r1, r3, r7
subxy r1, r1, #1
mul r0, r7, r1
ph_abs r1, r3, r0
mac_p1 r1, r1, #3.6, #3.1
mul r0, r0, r1
; amplitude, then the saturation s (1.5 - 0.5 s s), then the level: a soft hit has the same shape as a hard one
mul r0, r0, r3
mul r1, r0, r0
mac_p1 r1, r1, #-0.5, #1.5
mul r0, r0, r1
ld r1, [<V>]@0
mul r0, r0, r1
mul r0, r0, #0.75
ld r7, [<LEVEL>]@0
mul r0, r0, r7
st r0, [<OUT>]@0
