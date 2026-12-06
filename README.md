# MH4 Genesis

[Español](README.es.md)

An unofficial, fan-made port of **Monster Hunter 4 Ultimate** (Nintendo 3DS) to the **Nintendo Switch 1**, built on static recompilation.

> [!IMPORTANT]
> This repository contains **no game code, data or assets**, and there is **nothing to download**. To build it you need your own legally obtained copy of the game. Do not ask for, share or link game files, keys, or builds that contain them.

## What it is

The recompiler of [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC) translates the game's 3DS code to C ahead of time. That C is compiled for the Switch's ARM64 CPU, so the game's code is not emulated instruction by instruction. A runtime provides the rest of the 3DS: its system services, its GPU and its audio.

The project has taken two routes:

- **Hybrid (November 2026).** [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), a Switch port of Azahar, keeps its system and its GPU; only its CPU is replaced by the recompiled code. On a Switch it went from boot through the village, the menus, saving and quests. At 2× it held a steady 30 fps in the village and in a fight against a large monster.
- **Native (current).** The native runtime of MH4UltimateDC is ported to Horizon, the Switch's operating system. It uses a modified version of the renderer of [4u-native](https://github.com/khorne-hub/4u-native) (MH4U for Android and PC, by khorne-hub), which draws through Vulkan with [NXVK](https://github.com/PalindromicBreadLoaf/nxvk). No emulator runs underneath.

The native build is **MH4 Genesis (modified version)**: it contains material from 4u-native, modified. It is not the official 4u-native, and it is not made or endorsed by khorne-hub.

## Status (December 2026)

The native route, tested on a Switch 1 in handheld mode:

- It boots and plays through the village and the field, with sound and controls.
- An in-game menu changes the internal resolution (2× or 3×), AMD FSR 1 upscaling and its sharpness, and edge smoothing while you play. It keeps them in `settings.ini`.
- Game frames per second, median of each run:

| Clocks | Resolution | Village | Field |
|---|---|---|---|
| CPU 1020 MHz, GPU 460.8 MHz | 2× | 35.4 | 36.3 |
| CPU 1020 MHz, GPU 460.8 MHz | 3× | — | 25.2 |
| sys-clk at its maximum | 3× | — | 33.5 |

The clocks are set with sys-clk. The figures come from E165 and E167 in the [experiment log](docs/EXPERIMENTOS.md).

**Not done yet:**
- A steady 30 fps at 3× on the clocks above. The GPU is the limit there.
- Docked mode, which has not been tested.
- Long sessions through a full hunt and a save on the native route.

The current work is the renderer's CPU cost, in [sprint 7](docs/roadmap/SPRINT-07.md).

## What you need

- A Nintendo Switch 1 that runs homebrew.
- Your own copy of Monster Hunter 4 Ultimate and its update. The reference is the North American release with update 1.3.0, the main profile of MH4UltimateDC. The European release with update 1.1.0 has less testing there, and none here.
- To build it: a PC with Git and Docker. The recipes are written for Git Bash on Windows.

How you obtain and use your copy is up to you and to the law of your country.

## Building

There is no guided build for players yet. Building it today is a developer workflow:

1. Check out the upstream trees at the pinned commits: MH4UltimateDC, 4u-native `cd1b36ed` and NXVK.
2. Extract the game's files from your own copy into a Docker volume.
3. Apply this repository's patch series and build the NRO in a devkitA64 image with `tools/s6_native.sh`.

The recipes are in Spanish: the [native build](docs/platform/native-switch-build-mh4n.md) and the [patch series](runtime/switch_native/patches-mh4n/README.md). Everything generated from your game stays on your machine: never commit it or share it.

## Documentation

The technical documentation is in Spanish.

| What for | Document |
|---|---|
| Architecture, priorities, risks and success criteria | [Master plan](docs/PLAN.md) |
| The current sprint and its tasks | [Sprint 7](docs/roadmap/SPRINT-07.md) |
| Everything tried, with its commands and results | [Experiment log](docs/EXPERIMENTOS.md) |
| Architecture decisions | [ADRs](docs/decisions/) |
| Building the native route | [Native build](docs/platform/native-switch-build-mh4n.md) and [patch series](runtime/switch_native/patches-mh4n/README.md) |
| Changes over time | [Changelog](CHANGELOG.md) and [earlier status notes](docs/roadmap/HISTORIA.md) |
| How tasks are taken and handed over | [AGENTS.md](AGENTS.md) |

## Contributing

- **Bug reports are welcome.** Say:
  - what you did;
  - the console model and the mode (handheld or docked);
  - the clocks.

  Attach the log the build writes to the SD card (`run.txt` or `stdout.txt`).
- **Never attach or link game files, keys, dumps, or builds that contain game code.** Issues that do will be closed.

## Support

If you'd like to support me, you can also listen to my music: I'm a singer as well as a software engineer. 🎵 [ZeroDLC on YouTube](https://www.youtube.com/@ZeroDLC/videos)

## Credits

- [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC), by CompaLarios18 and its contributors: the recompiler and the native runtime.
- [4u-native](https://github.com/khorne-hub/4u-native) (MH4U for Android and PC), by khorne-hub: the renderer and the runtime changes the native route builds on, used here in a modified version. Its credits and license are copied below, as its terms require.
- [Azahar](https://github.com/azahar-emu/azahar) and Citra: parts of the runtime, and the base of Dekopon.
- [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), by PalindromicBreadLoaf: the hybrid route.
- [NXVK](https://github.com/PalindromicBreadLoaf/nxvk), by PalindromicBreadLoaf, built on Mesa: Vulkan on the Switch.
- [libnx](https://github.com/switchbrew/libnx) and switch-tools, by switchbrew, and devkitA64, by devkitPro: the Switch toolchain.
- Single-screen mode places the menus where [Heavenfall](https://github.com/popzol/4u-heavenfall-mod-beta)'s single-screen mode puts them, by popzol and BlitzWOLF (GPL-3.0), without Heavenfall's changes to the game.
- AMD FidelityFX Super Resolution 1 (MIT) and font8x8 (public domain). Their notices are in [`runtime/switch_native/patches-mh4n/`](runtime/switch_native/patches-mh4n/).

## License

MH4 Genesis is free software under the [GNU General Public License, version 3](LICENSE) or (at your option) any later version.

- **The material from 4u-native**, by khorne-hub, modified here, also carries khorne-hub's [additional terms](ADDITIONAL-TERMS), under section 7 of the GPL:
  - keep the author's credits;
  - mark a modified version as modified, and do not present it as the official one;
  - do not use the name "4u-native" or the author's name to name or promote a modified version.
- **Third-party code keeps its own license:**
  - AMD FSR 1, MIT ([notice](runtime/switch_native/patches-mh4n/THIRD-PARTY-FSR1));
  - font8x8, public domain ([notice](runtime/switch_native/patches-mh4n/THIRD-PARTY-FONT8X8));
  - MH4UltimateDC, Azahar, Dekopon, NXVK and libnx, each with its own license (section 18 of the [plan](docs/PLAN.md)).
- **The project distributes no builds**, because a build contains code generated from the game. Whoever shares one must give with it its license, these terms and its complete corresponding source, as the GPL requires.

MH4 Genesis is not affiliated with, endorsed by or sponsored by Nintendo or Capcom. Monster Hunter is a trademark of Capcom. Nintendo Switch and Nintendo 3DS are trademarks of Nintendo.

<details>
<summary>Credits and License of 4u-native, copied as they are</summary>

From `README.md` of [4u-native](https://github.com/khorne-hub/4u-native) at `cd1b36ed`, as its additional terms require. Its relative links point to the files of that commit.

## Credits

- The game's recompiler and the native runtime come from [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC)
  by CompaLarios18 and its contributors.
- Parts of the runtime are derived from [Azahar](https://github.com/azahar-emu/azahar) and Citra.
- From the same author: [MHGU for Android and PC](https://github.com/khorne-hub/gu-native), Monster Hunter Generations
  Ultimate recompiled for Android and Windows the same way. Parts of the PC version (its stats readout, its zip reader and
  Discord Rich Presence) follow MHGU for PC's.
- The single-screen mod is [jM5557's](https://github.com/jM5557/mh4u-single-screen-mod), and is not part of this project.
- Contributed to development:
  - tabarong
  - Klark231
  - Alfonso Matador
  - popzol
  - BlitzWOLF
  - jM5557
- Single-screen mode places the menus where [Heavenfall](https://github.com/popzol/4u-heavenfall-mod-beta)'s
  single-screen mode puts them, by popzol and BlitzWOLF (GPL-3.0), without Heavenfall's changes to the game.
- The app's builder, which makes the game's code on the phone, downloads Python ([python.org](https://www.python.org), PSF
  License) and [Zig](https://ziglang.org) (MIT; with LLVM, Apache 2.0 with LLVM exceptions) the first time it runs; their
  licenses are in the app's **Licenses** too.
- The libraries this project uses, with their licenses, are listed in [THIRD_PARTY_NOTICES](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/THIRD_PARTY_NOTICES). Their
  licenses are also in the app: gear, **Credits & Licenses**, **Licenses**.

## License

MH4U for Android and PC is free software under the [GNU General Public License, version 3](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/LICENSE) or (at your option) any later
version, like the MH4UltimateDC runtime it builds on. The third-party parts keep their own licenses.

The code by khorne-hub carries [additional terms](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/ADDITIONAL-TERMS), which section 7 of the GPL allows. Whoever shares the
app, changed or not, must:

- keep the author's credits: the ones the app shows when it opens, its **Credits & Licenses** page, and this file's
  **Credits** and **License** sections;
- mark a changed version as changed, and not present it as the official one;
- give, with the app, its license and its complete source code, as the GPL requires.

</details>
