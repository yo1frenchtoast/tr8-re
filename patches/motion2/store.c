/*
 * Motion v2 store (docs/MOTION2.md "Storage"): the motion of each pattern in flash. Panel task only.
 *
 * The log of the pattern memory (patches/kitlink/store.c) with its own place, keys and record
 * size: a ring of 12 blocks of 4 KB at 0x3AE000, below the pattern memory's log. One 2 KB slot
 * holds one record: the motion of one pattern.
 *   word 0 magic "MTN2", 1 sequence number, 2 key (pattern 0..15), 3 checksum (FNV-1a),
 *   4..52 the 49 slot masks, 53..444 the 49 x 32 values.
 * The newest valid record of a key wins. One block is kept erased: when the head block fills, the
 * head moves to it, and the block with the fewest current records is reclaimed (its records are
 * copied to the head first, then it is erased). So a power cut at any step leaves every record
 * that was stored before.
 *
 * Every program and erase is read back. A failed one changes no index, and the key stays dirty.
 * A pattern is written after 2 s without a change (QUIET), one record per tick.
 *
 * The firmware's own store runs in the system task, which this (panel) task preempts, and the
 * flash primitives have no lock. Nothing here touches the flash while the store's busy byte
 * TR8_STORE_BUSY is set (FINDINGS section 6).
 */
#include "motion2.h"

#define FL_BASE 0x3AE000u
#define NBLK  12
#define SPB   2                   /* slots per block    */
#define NSLOTS (NBLK * SPB)
#define SLOTB 2048u
#define SLOTW 512
#define DATW  (NCTRL + NCTRL * NSLOT / 4)   /* masks, then the values */
#define RECW  (4 + DATW)          /* words of a record: 445 */
#define NKEY  NPAT
#define MAGIC 0x324E544Du         /* "MTN2"             */
#define QUIET 40                  /* ticks of 50 ms without a change before a write */

uint8_t  m_val[NPAT][NCTRL][NSLOT] __attribute__((aligned(4)));   /* read as words by save and load */
uint32_t m_mask[NPAT][NCTRL];

static uint16_t where[NKEY];      /* slot + 1 of the newest record of each key, 0 = none */
static uint32_t kseq[NKEY];       /* its sequence number */
static uint8_t used[NBLK];        /* bit i: slot i of the block is not erased */
static uint32_t seq;              /* last sequence number used */
static uint8_t head;              /* block that takes the next record */
static uint8_t loaded;
static uint16_t dirty;            /* bit k: key k changed since it was stored */
static uint8_t stalled;           /* a write failed: wait for the next change */
static uint32_t buf[SLOTW];
static uint8_t quiet;             /* ticks since the last change, up to QUIET */

int store_ready(void)
{
    return loaded;
}

void store_mark(int pat)
{
    dirty |= (uint16_t)(1u << pat);
    stalled = 0;
    quiet = 0;
}

static uint32_t off_of(int slot)
{
    return FL_BASE + (uint32_t)slot * SLOTB;
}

static void rd(int slot, int words)
{
    TR8_FL_READ(off_of(slot), words * 4, buf);
}

/* FNV-1a over the record in buf, without the checksum word. */
static uint32_t sum(void)
{
    uint32_t h = 0x811C9DC5u;
    for (int i = 0; i < RECW; i++)
        if (i != 3)
            h = (h ^ buf[i]) * 0x01000193u;
    return h;
}

/* Read slot `slot`; 1 if it holds a whole record. */
static int valid(int slot)
{
    rd(slot, RECW);
    return buf[0] == MAGIC && buf[2] < NKEY && buf[3] == sum();
}

static int erased(int slot)
{
    rd(slot, SLOTW);
    for (int i = 0; i < SLOTW; i++)
        if (buf[i] != 0xFFFFFFFFu)
            return 0;
    return 1;
}

static int free_slot(int b)
{
    for (int i = 0; i < SPB; i++)
        if (!(used[b] >> i & 1))
            return b * SPB + i;
    return -1;
}

static int free_count(int b)
{
    int n = SPB;
    for (uint32_t m = used[b]; m; m &= m - 1)
        n--;
    return n;
}

/* Number of keys whose newest record is in block b. */
static int live(int b)
{
    int n = 0;
    for (int k = 0; k < NKEY; k++)
        n += where[k] && (where[k] - 1) / SPB == b;
    return n;
}

static int erase(int b)
{
    TR8_FL_BEGIN();
    TR8_FL_ERASE(FL_BASE + (uint32_t)b * 0x1000u);
    TR8_FL_END();
    for (int i = 0; i < SPB; i++)
        if (!erased(b * SPB + i))
            return 0;
    used[b] = 0;
    return 1;
}

/* Write the data words already in buf[4..] as a record of key k into the erased slot. The slot
 * starts on a page, so the firmware's program splits it into whole 256-byte pages. */
static int put(int slot, uint32_t k)
{
    uint32_t kw = k;
    buf[0] = MAGIC;
    buf[1] = ++seq;
    buf[2] = kw;
    uint32_t want = buf[3] = sum();
    used[slot / SPB] |= (uint8_t)(1u << (slot % SPB));      /* even if the write fails */
    TR8_FL_BEGIN();
    TR8_FL_PROG(off_of(slot), RECW * 4, buf);
    TR8_FL_END();
    if (!valid(slot) || buf[3] != want)
        return 0;
    where[k] = (uint16_t)(slot + 1);
    kseq[k] = seq;
    return 1;
}

/* Copy the current records of a block into the head, then erase it. */
static int reclaim(int b)
{
    for (int k = 0; k < NKEY; k++) {
        if (!where[k] || (where[k] - 1) / SPB != b)
            continue;
        int to = free_slot(head);
        if (to < 0 || !valid(where[k] - 1) || !put(to, buf[2]))   /* the record as it is */
            return 0;
    }
    return erase(b);
}

/* Read every slot: the newest record of each key, the last sequence number and the head (the
 * block of the newest record). */
static void scan(void)
{
    int any = 0;

    for (int k = 0; k < NKEY; k++)
        where[k] = 0;
    for (int b = 0; b < NBLK; b++)
        used[b] = 0;
    for (int i = 0; i < NSLOTS; i++) {
        if (!erased(i))
            used[i / SPB] |= (uint8_t)(1u << (i % SPB));
        if (!valid(i))
            continue;
        uint32_t k = buf[2], n = buf[1];
        if (!where[k] || (int32_t)(n - kseq[k]) > 0) {
            where[k] = (uint16_t)(i + 1);
            kseq[k] = n;
        }
        if (!any || (int32_t)(n - seq) > 0) {
            seq = n;
            head = (uint8_t)(i / SPB);
            any = 1;
        }
    }
}

static int erased_block(void)
{
    for (int b = 0; b < NBLK; b++)
        if (b != head && !used[b])
            return b;
    return -1;
}

/* Keep one block other than the head erased. If none is, a block was just entered or a reclaim
 * was interrupted: reclaim the block with the fewest current records. */
static int make_spare(void)
{
    int victim = -1;

    if (erased_block() >= 0)
        return 1;
    for (int b = 0; b < NBLK; b++)
        if (b != head && (victim < 0 || live(b) < live(victim)))
            victim = b;
    if (live(victim) <= free_count(head))
        return reclaim(victim);
    /* Repeated power cuts filled the head with half-written slots. It holds only copies of
     * records that are still in the other blocks (no new record is written before the spare
     * exists): erase it and start again from those. */
    if (!erase(head))
        return 0;
    scan();
    return 1;
}

static int save(int k)
{
    if (!make_spare())
        return 0;
    if (free_slot(head) < 0) {
        head = (uint8_t)erased_block();
        if (!make_spare())
            return 0;
    }
    int to = free_slot(head);
    if (to < 0)
        return 0;
    for (int i = 0; i < NCTRL; i++)
        buf[4 + i] = m_mask[k][i];
    const uint32_t *v = (const uint32_t *)m_val[k];
    for (int i = 0; i < NCTRL * NSLOT / 4; i++)
        buf[4 + NCTRL + i] = v[i];
    return put(to, (uint32_t)k);
}

/* Fill the motion from the newest record of each key. A pattern without a record keeps no motion
 * (the bss is zero at boot). */
static void load(void)
{
    scan();
    for (int k = 0; k < NKEY; k++) {
        if (!where[k] || !valid(where[k] - 1))
            continue;
        for (int i = 0; i < NCTRL; i++)
            m_mask[k][i] = buf[4 + i];
        uint32_t *v = (uint32_t *)m_val[k];
        for (int i = 0; i < NCTRL * NSLOT / 4; i++)
            v[i] = buf[4 + NCTRL + i];
    }
    loaded = 1;
}

/* Panel tick. One record per tick, and only after QUIET ticks without a change, so recording
 * does not wear the flash. */
int store_tick(int still)
{
    if (!still)
        quiet = 0;
    else if (quiet < QUIET)
        quiet++;
    if (TR8_STORE_BUSY)
        return 1;                              /* the firmware is writing: next tick */
    if (!loaded) {
        load();
        return 1;
    }
    if (!dirty || stalled || quiet < QUIET || TR8_SYSTEM_GET(TR8_HMI_SYSTEM, TR8_SYSTEM_LOCK, 0))
        return 1;                              /* nothing to do, not quiet, or Pattern Lock */
    int k = __builtin_ctz(dirty);
    if (!save(k)) {
        stalled = 1;                           /* the key stays dirty: tried at the next change */
        return 0;
    }
    dirty &= (uint16_t)~(1u << k);
    return 1;
}
