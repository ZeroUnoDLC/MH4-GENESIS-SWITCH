#include <stdio.h>

#include "abi_probe.h"

#ifdef __SWITCH__
#include <switch.h>
#endif

int main(void)
{
#ifdef __SWITCH__
    consoleInit(NULL);
    PadState pad;
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pad);
#endif

    int status = run_abi_probe();

#ifdef __SWITCH__
    puts("Pulsa + para salir.");
    while (appletMainLoop()) {
        consoleUpdate(NULL);
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & HidNpadButton_Plus)
            break;
    }
    consoleExit(NULL);
#endif
    return status;
}
