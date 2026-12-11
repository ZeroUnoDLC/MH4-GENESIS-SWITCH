def credits():
    return (
        "MH4 Genesis (modified): a native runtime for Monster Hunter 4 Ultimate on the Nintendo Switch.\n"
        "  - Runtime: 4u-native by khorne-hub (GPL-3.0-or-later with additional terms, section 7), modified here.\n"
        "  - Recompiler and port: MH4UltimateDC by CompaLarios18 (GPL-3.0-or-later).\n"
        "  - Vulkan driver: NXVK by PalindromicBreadLoaf (Mesa/NVK, GPL-2.0-or-later additions).\n"
        "  - Toolchain: devkitPro devkitA64 and libnx (see their licences).\n"
        "This tool distributes no game content and no binary: it builds from your own copy, on your PC.\n")


def final_notice(nro_path):
    bar = "!" * 72
    return (
        f"{bar}\n"
        f"The file {nro_path} contains YOUR OWN GAME CODE (translated to C and linked in).\n"
        "NEVER share, upload or publish it, nor the folder 'game', nor the Docker volumes mh4g-build-*.\n"
        "Cada archivo de salida contiene código de tu propio juego: NUNCA lo compartas.\n"
        f"{bar}\n")
