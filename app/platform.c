#include "platform.h"

#ifdef __SWITCH__
#include <netinet/in.h>
#include <stdbool.h>
#include <stdio.h>
#include <switch.h>
#include <unistd.h>

/* stdout and stderr redirected to the nxlink host, plus the descriptors needed to undo it. */
typedef struct {
    int sock;
    int saved_out;
    int saved_err;
} NxlinkStdio;

/* True when launched with `nxlink -s` and stdout now reaches the host; otherwise the caller uses the screen. */
static bool open_nxlink_stdio(NxlinkStdio *link)
{
    if (__nxlink_host.s_addr == 0 || R_FAILED(socketInitializeDefault()))
        return false;
    link->saved_out = dup(STDOUT_FILENO);
    link->saved_err = dup(STDERR_FILENO);
    link->sock = (link->saved_out >= 0 && link->saved_err >= 0) ? nxlinkStdio() : -1;
    if (link->sock >= 0)
        return true;
    if (link->saved_out >= 0)
        close(link->saved_out);
    if (link->saved_err >= 0)
        close(link->saved_err);
    socketExit();
    return false;
}

/*
 * nxlinkStdio() dup2s the socket onto stdout and stderr, and socketExit() removes the socket device.
 * Put both streams back first: exit() closes them, and closing the last reference to a socket whose
 * device is gone dereferences a null devoptab (E07, fatal 2168-0002).
 */
static void close_nxlink_stdio(const NxlinkStdio *link)
{
    fflush(stdout);
    fflush(stderr);
    dup2(link->saved_out, STDOUT_FILENO);
    dup2(link->saved_err, STDERR_FILENO);
    close(link->saved_out);
    close(link->saved_err);
    close(link->sock);
    socketExit();
}

static int run_on_screen(int (*body)(void))
{
    consoleInit(NULL);
    PadState pad;
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pad);

    int status = body();

    puts("Pulsa + para salir.");
    while (appletMainLoop()) {
        consoleUpdate(NULL);
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & HidNpadButton_Plus)
            break;
    }
    consoleExit(NULL);
    return status;
}

int platform_run(int (*body)(void))
{
    NxlinkStdio link;
    if (!open_nxlink_stdio(&link))
        return run_on_screen(body);
    int status = body();
    close_nxlink_stdio(&link);
    return status;
}
#else
int platform_run(int (*body)(void))
{
    return body();
}
#endif
