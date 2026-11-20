#ifndef MH4G_PLATFORM_H
#define MH4G_PLATFORM_H

/*
 * Runs a probe body and returns its status.
 * Host: calls it directly.
 * Switch launched with `nxlink -s`: stdout and stderr go to the PC and the app returns to hbmenu by itself.
 * Switch launched by hand: output goes to the screen and the app waits for +.
 */
int platform_run(int (*body)(void));

#endif
