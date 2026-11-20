#include "abi_probe.h"
#include "platform.h"

int main(void)
{
    return platform_run(run_abi_probe);
}
