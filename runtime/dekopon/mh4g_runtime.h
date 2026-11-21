// MH4 Genesis G06: the hooks Dekopon's frontend calls when it is built with MH4G_RUNTIME_DIR
// (runtime/dekopon/patches/0001-dekopon-mh4g-hooks.patch).
#pragma once

namespace Core {
class System;
}

namespace MH4G {

/// Reads the options that follow the program path (argv[1]): `--cpu recomp|jit`, `--trace` and
/// `--exit` (leave Dekopon once the guest process exits, so nxlink -s ends by itself).
void ParseArgs(int argc, char* argv[]);

/// Whether the guest called svcExitProcess. Azahar's kernel keeps running afterwards, so the
/// emulation loop asks after every RunLoop (S2-07).
bool GuestExited();

/// Whether to leave Dekopon now: `--exit` was given and the guest has exited.
bool ExitAfterGuest();

/// Called before System::Load. With `--cpu recomp`, registers the statically linked recompiled
/// code and makes the system create upstream's ARM_Recomp cores instead of Dynarmic. With any
/// option, installs a system call observer that prints the guest's debug output, plus one line
/// per system call with `--trace`, to stdout (which nxlink -s forwards to the PC).
void BeforeLoad(Core::System& system);

} // namespace MH4G
