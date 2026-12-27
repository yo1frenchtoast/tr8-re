"""The code that opens pads for the FM drums (docs/FMBD.md "How it works"), shared by patches/fmbd and patches/fmsd.

tone_last takes the place of the four calls of FUN_6001AB08(object, instrument), the last tone that the panel can select. At all four
r4 holds the tone that is asked for, and the next instruction compares it with the result.

tone_keep takes the place of the call of FUN_6000FA2C(object, id, value) in FUN_60051098. After each kit load, power-on included, that function
puts every tone above the panel's limit back to tone 1 on a unit without the 7X7. The tone read is at sp+0xE8 of the caller."""
import struct
ADDR = 0x6029FE48                            # TONEPAD_IMAGE in tools/tr8patch.py
KEEP = ADDR + 26
STOCK, SET = 0x6001AB08, 0x6000FA2C
FIRST = 7                                    # tone 8, the first tone that no pad selects


def b_w(src, dst):
    d = (dst - src - 4) >> 1
    s, i1, i2 = (d >> 23) & 1, (d >> 22) & 1, (d >> 21) & 1
    return struct.pack("<HH", 0xF000 | s << 10 | (d >> 11) & 0x3FF,
                       0x9000 | (1 - (i1 ^ s)) << 13 | (1 - (i2 ^ s)) << 11 | d & 0x7FF)


def region(bd, sd):
    """Open the pads from 8 to bd for BD and from 8 to sd for SD (0 = none)."""
    bd, sd = max(bd - 1, 0), max(sd - 1, 0)  # tone indexes; 0 is below FIRST, so no tone passes both tests
    code = struct.pack("<11H",
                       0x2C00 | FIRST,       #  0 cmp  r4, #7
                       0xD308,               #  2 blo  stock
                       0xB119,               #  4 cbz  r1, bd
                       0x2901,               #  6 cmp  r1, #1         SD ?
                       0xD105,               #  8 bne  stock
                       0x2C00 | sd,          # 10 cmp  r4, #sd
                       0xE000,               # 12 b    limit
                       0x2C00 | bd,          # 14 bd: cmp r4, #bd
                       0xD801,               # 16 limit: bhi stock
                       0x4620,               # 18 mov  r0, r4         yes: the last tone is this one
                       0x4770)               # 20 bx   lr
    code += b_w(ADDR + len(code), STOCK)     # 22 stock: b.w FUN_6001AB08
    assert ADDR + len(code) == KEEP
    code += struct.pack("<14H",
                        0xF8DD, 0xC0E8,       #  0 ldr.w ip, [sp, #0xE8]   the kit's tone
                        0xF1BC, FIRST | 0x0F00,  # 4 cmp.w ip, #7
                        0xD30A,               #  8 blo  set
                        0x298C,               # 10 cmp  r1, #0x8C          parameter id: the tone of BD ?
                        0xD004,               # 12 beq  bd
                        0x298D,               # 14 cmp  r1, #0x8D          of SD ?
                        0xD106,               # 16 bne  set
                        0xF1BC, 0x0F00 | sd,  # 18 cmp.w ip, #sd
                        0xE001,               # 22 b    limit
                        0xF1BC, 0x0F00 | bd)  # 24 bd: cmp.w ip, #bd
    code += struct.pack("<2H", 0xD800,        # 28 limit: bhi set
                        0x4770)               # 30 bx   lr                 yes: keep it
    code += b_w(ADDR + len(code), SET)       # 32 set: b.w FUN_6000FA2C
    assert len(code) <= 64                   # TONEPAD_IMAGE
    return {"section": ".tonepad", "addr": ADDR, "data": code.hex()}


SYMBOLS = {"tone_last": ADDR | 1, "tone_keep": KEEP | 1}
if __name__ == "__main__":
    print(region(9, 8)["data"])
