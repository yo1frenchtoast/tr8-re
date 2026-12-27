"""The code that opens pad 8 for the FM drums (docs/FMBD.md "How it works"), shared by patches/fmbd and patches/fmsd.

tone_last takes the place of the four calls of FUN_6001AB08(object, instrument), the last tone that the panel can select. At all four
r4 holds the tone that is asked for, and the next instruction compares it with the result.

tone_keep takes the place of the call of FUN_6000FA2C(object, id, value) in FUN_60051098. After each kit load, power-on included, that function
puts every tone above the panel's limit back to tone 1 on a unit without the 7X7. The tone read is at sp+0xE8 of the caller."""
import struct
ADDR = 0x6029FE48                            # TONEPAD_IMAGE in tools/tr8patch.py
STOCK = 0x6001AB08
SET = 0x6000FA2C


KEEP = ADDR + 20


def b_w(src, dst):
    d = (dst - src - 4) >> 1
    s, i1, i2 = (d >> 23) & 1, (d >> 22) & 1, (d >> 21) & 1
    return struct.pack("<HH", 0xF000 | s << 10 | (d >> 11) & 0x3FF,
                       0x9000 | (1 - (i1 ^ s)) << 13 | (1 - (i2 ^ s)) << 11 | d & 0x7FF)


def region(first, last):
    """Open tone 8 for the instruments first..last (0 = BD, 1 = SD)."""
    code = struct.pack("<8H",
                       0x2C07,               # cmp  r4, #7        tone 8 ?
                       0xD105,               # bne  stock
                       0x2900 | first,       # cmp  r1, #first
                       0xD303,               # blo  stock
                       0x2900 | last,        # cmp  r1, #last
                       0xD801,               # bhi  stock
                       0x2007,               # movs r0, #7        yes: the last tone is this one
                       0x4770)               # bx   lr
    code += b_w(ADDR + len(code), STOCK)     # stock: b.w FUN_6001AB08
    assert ADDR + len(code) == KEEP
    code += struct.pack("<2H2H6H",
                        0xF8DD, 0xC0E8,       # ldr.w ip, [sp, #0xE8]   the kit's tone
                        0xF1BC, 0x0F07,       # cmp.w ip, #7            tone 8 ?
                        0xD104,               # bne  set
                        0x298C + first,       # cmp  r1, #0x8C + first  (parameter id of the tone)
                        0xD302,               # blo  set
                        0x298C + last,        # cmp  r1, #0x8C + last
                        0xD800,               # bhi  set
                        0x4770)               # bx   lr                 yes: keep it
    code += b_w(ADDR + len(code), SET)       # set: b.w FUN_6000FA2C
    return {"section": ".tonepad", "addr": ADDR, "data": code.hex()}


SYMBOLS = {"tone_last": ADDR | 1, "tone_keep": KEEP | 1}
