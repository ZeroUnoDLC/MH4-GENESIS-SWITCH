// MH4 Genesis G06: the hooks Dekopon's frontend calls when it is built with MH4G_RUNTIME_DIR
// (runtime/dekopon/patches/0001-dekopon-mh4g-hooks.patch).
#pragma once

namespace Core {
class System;
}

namespace MH4G {

/// Reads the options that follow the program path (argv[1]): `--cpu recomp|jit` and `--trace`.
void ParseArgs(int argc, char* argv[]);

/// Called before System::Load. With `--cpu recomp`, registers the statically linked recompiled
/// code and makes the system create upstream's ARM_Recomp cores instead of Dynarmic. With any
/// option, installs a system call observer that prints the guest's debug output, plus one line
/// per system call with `--trace`, to stdout (which nxlink -s forwards to the PC).
void BeforeLoad(Core::System& system);

} // namespace MH4G
