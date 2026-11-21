#ifndef MH4G_MEMORY_PROBE_H
#define MH4G_MEMORY_PROBE_H

/* G07 (Switch only): measures what Horizon offers to the native runtime's memory contract and the
 * process memory budget; prints one JSON object per line and returns 0 when every step ran. */
int run_memory_probe(void);

#endif
