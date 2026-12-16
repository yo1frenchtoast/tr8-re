/* Motion v2 (docs/MOTION2.md): what motion2.c and store.c share. */
#ifndef MOTION2_H
#define MOTION2_H
#include "tr8_v161.h"

#define NPAT  16
#define NCTRL TR8_NCTRL                   /* control ids 0..48 */
#define NSLOT 32                          /* 16 steps x 2 variations (A = 0..15, B = 16..31) */

/* The motion of each pattern (store.c). Written in the panel task only (controls, locks, the
 * load from flash); read by the sequencer task (playback). */
extern uint8_t  m_val[NPAT][NCTRL][NSLOT];
extern uint32_t m_mask[NPAT][NCTRL];      /* bit s: m_val[p][id][s] is set */

int  store_ready(void);                   /* 1 once the motion is read from flash */
void store_mark(int pat);                 /* the motion of pat changed: write it when quiet */
int  store_tick(int quiet);               /* each screen tick; quiet = the controls are still;
                                             0 when a write failed */
#endif
