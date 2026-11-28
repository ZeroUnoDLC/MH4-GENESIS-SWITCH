#ifndef MH4G_ARENA_PROBE_H
#define MH4G_ARENA_PROBE_H

/* S6-06 (Switch only): native's Reserve/Commit/Decommit on Dekopon's arena technique
 * (AliasCodeData backing aliased into a 4 GiB window with svcMapProcessMemory), stress-tested.
 * Prints PASS/FAIL/INFO lines and returns 0 when every check passed.
 *
 * Arguments (after the NRO path in `nxlink`): `guard` runs the deliberate fault into the guard
 * (test 4, off by default), `backing=<MiB>`, `ops=<n>`, `seed=<n>`, `blocks=<n>` (the largest
 * number of isolated ranges that test 2 tries). */
void arena_probe_set_args(int argc, char **argv);
int run_arena_probe(void);

#endif
