#include "arena_probe.h"
#include "platform.h"

int main(int argc, char **argv)
{
    arena_probe_set_args(argc, argv);
    return platform_run(run_arena_probe);
}
