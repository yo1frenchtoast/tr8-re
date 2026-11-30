/* Pattern memory (docs/KITLINK.md): what kitlink.c and store.c share. Panel task only. */
#ifndef KITLINK_H
#define KITLINK_H
#include "tr8_v161.h"

#define NPAT 16
#define NCTL 48                       /* control ids 1..48: every control but the master volume */

extern uint8_t snap[NPAT][NCTL];      /* the controls of each pattern, index = id - 1 */
extern uint16_t have;                 /* bit p: snap[p] holds a snapshot */

int store_ready(void);                /* 1 once the snapshots are read from flash */
void store_mark(int pat);             /* snap[pat] changed: write it */
int store_tick(void);                 /* each screen tick; 0 when a write failed */

#endif
