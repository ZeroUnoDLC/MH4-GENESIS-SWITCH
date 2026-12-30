# MH4 Genesis

[Español](README.es.md) · **[Website and step-by-step guide](https://zerounodlc.github.io/MH4-GENESIS-SWITCH/)**

An unofficial, fan-made port of **Monster Hunter 4 Ultimate** (Nintendo 3DS) to the **Nintendo Switch 1**, built on static recompilation.

> [!IMPORTANT]
> This repository contains **no game code, data or assets**. The only download is [the Windows program that builds your copy](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/releases/latest) from your own files: **there is no game and no ready-made `.nro` here**. To build it you need your own legally obtained copy of the game. Do not ask for, share or link game files, keys, or builds that contain them.

## What it is

The recompiler of [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC) translates the game's 3DS code to C ahead of time. That C is compiled for the Switch's ARM64 CPU, so the game's code is not emulated instruction by instruction. A runtime provides the rest of the 3DS: its system services, its GPU and its audio.

The project has taken two routes:

- **Hybrid (November 2026).** [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), a Switch port of Azahar, keeps its system and its GPU; only its CPU is replaced by the recompiled code. On a Switch it went from boot through the village, the menus, saving and quests. At 2× it held a steady 30 fps in the village and in a fight against a large monster.
- **Native (current).** The native runtime of MH4UltimateDC is ported to Horizon, the Switch's operating system. It uses a modified version of the renderer of [4u-native](https://github.com/khorne-hub/4u-native) (MH4U for Android and PC, by khorne-hub), which draws through Vulkan with [NXVK](https://github.com/PalindromicBreadLoaf/nxvk). No emulator runs underneath.

The native build is **MH4 Genesis (modified version)**: it contains material from 4u-native, modified. It is not the official 4u-native, and it is not made or endorsed by khorne-hub.

## Status (December 2026)

**The first playable version, for the European release only (EUR v1.1.0 with its update).** The native route, tested on a Switch 1 in handheld mode:

- It boots and plays through the village and the field, with sound and controls.
- **2× runs close to 60 frames per second** at the console's own CPU clock (1020 MHz), depending on the scene: 59.8 in one field (E193 in the [experiment log](docs/EXPERIMENTOS.md)) and 57 in another with HD textures, where showing the touch screen lowers it to 49 (E204). The CPU is the limit there. In handheld the game asks the console for a 460.8 MHz GPU by itself, since the console's own is 307.2 MHz; tested on a console (E204). **3× at 60 is not reached yet** and that work is paused.
- Only **EUR v1.1.0** is supported. Any other version (the North American 1.3.0 included) is refused by the tool with a message.

**Controls and menus**
- **L3** opens the picture menu (internal resolution 2× or 3×, AMD FSR 1 and its sharpness, edge smoothing, the touch screen). Its row **GPU en portátil** goes from 460 MHz to the console's own clock (*de fábrica*), which uses less battery. It is kept in `settings.ini`.
- **R3** shows or hides the touch screen, a 320×240 corner at the bottom right of the picture.
- **Save in the game before you quit.** To quit, hold **ZL + ZR + L + R + Plus + Minus** together, or press **HOME** and close the software.
- Start it from hbmenu in **application mode**: hold **R** while you open a game, then pick the program. Applet mode (for example from the Album) has too little memory.

**Not done yet:**
- A steady 60 fps at 3× (paused). Docked mode has only been played for a minute and a half.
- More long play: so far, one session of 67 minutes and one whole quest. Multiplayer has not been tested.

The current work is in [sprint 7](docs/roadmap/SPRINT-07.md).

## What you need

- A Nintendo Switch 1 that runs homebrew, with hbmenu and about 6 GB free on the SD card: 3 GB for the game, up to 1 GB of compiled shaders and about 1.4 GB more for a large texture pack.
- Your own **decrypted** copy of Monster Hunter 4 Ultimate, **European release (EUR)**: the base game (`.3ds`, `.cci` or `.cxi`) and its **v1.1.0 update** (`.cia`). Decrypting is out of scope for this project.
- **Windows (64-bit):** a PC with about 10 GB of free disk and some patience (8 minutes on a 32-thread PC; expect 15 to 30 on a laptop). **No Docker needed**, except to convert a texture pack. Tested on Windows 11 only.
- **Linux or macOS:** a PC with **Docker** (Docker Engine, or Docker Desktop): about 20 GB of free disk, the network on the first build, and some time for it (12 minutes on a 32-thread PC, plus about half an hour the first time to build the Docker image).

How you obtain and use your copy is up to you and to the law of your country.

**What has been tested.** `mh4g-genesis.exe` has been run on Windows 11 (command line and window). The Docker script has been run on Windows 11 with Docker Desktop, from Git Bash. **Linux and macOS are not tested yet.** The Docker image exists only for `amd64`: on a Mac with Apple Silicon (and on Linux ARM) Docker runs it under emulation, which may be too slow to be usable; that has not been measured. The copy that `mh4g-genesis.exe` builds has been played on a Switch 1 for 24 minutes, one whole quest, without a crash (E204, E205); one built by the Docker script has not been tried on a console yet.

## Building your copy

This project **distributes no built copy of the game**, because it would contain code generated from the game. Everything that depends on your game is made on your own PC, from your own files (read-only), and it leaves a folder to copy to the SD card.

**Windows**, step by step:

1. Download **`mh4g-genesis-win64.zip`** from the [latest release](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/releases/latest) and unzip it anywhere. To check the download, compare the result of `certutil -hashfile mh4g-genesis-win64.zip SHA256` with `SHA256SUMS.txt`, on the same page.
2. Open the folder and double-click `mh4g-genesis.exe`. The program is not signed, so Windows may say "Windows protected your PC": choose **More info**, then **Run anyway**.
3. Choose your base game, your update, and the SD card or a folder. Press **Build** and wait for the message "Done".

The program carries a trimmed copy of the Switch compiler and the runtime compiled by this project, with no game content. Its licenses, its credits, the exact commit it was made from and where each source is are in `payload/notices`. From a command line: `mh4g-genesis.exe --base "MH4U.3ds" --update "MH4U-update.cia" --sd E:` (or `--out C:\mh4g-out`; `--help` lists the rest).

**Linux and macOS, with Docker** (it works on Windows too), step by step:

1. Install Docker ([Docker Desktop](https://www.docker.com/products/docker-desktop/) on Windows and macOS) and Git ([Git for Windows](https://git-scm.com/download/win) brings Git Bash). Start Docker.
2. In a terminal (on Windows, **Git Bash**), get the project:

```
git clone https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH.git
cd MH4-GENESIS-SWITCH
```

3. Build your copy from your two files. In Git Bash `C:\Games` is written `/c/Games`:

```
./tools/mh4g-build/mh4g-build.sh --base "MH4U.3ds" --update "MH4U-update.cia" --out ~/mh4g-out
```

4. Copy the **content of `<out>/sd`** to the root of the SD card.

**On both routes.** If you chose a folder in the Windows program, copy the content of its `sd` folder to the root of the SD card too; if you chose the card, the program writes it itself, skips files already identical there and never touches an existing `switch/mh4g/native/user-play` (your save). The tools check the game's version and hashes before they build anything, and print only hashes and sizes of your files. The NRO's icon in hbmenu is your game's own icon, made on your PC. See [`tools/mh4g-build/README.md`](tools/mh4g-build/README.md) and the [design](docs/platform/herramienta-mh4g-build.md) (in Spanish).

**What is not included, and why.** No game files, no keys, no NRO, no Docker image and no generated C: the program links your game's own code, so it is yours alone. **Never share the NRO, the `game` folder or the tool's Docker volumes** (`mh4g-build-*`). The Windows download has none of these: it was searched for the game's code and data before publishing (E205).

### First start, updates and backups

- **Open it in application mode:** hold **R** while you open any installed game, then pick **mh4g-genesis** in hbmenu.
- **The first visit to each place stutters** while the console compiles its shaders, and some objects may take a moment to appear. The result is kept on the SD card (`switch/mh4g/native/cache` and `switch/.mesa_shader_cache`).
- **Your progress** is in `switch/mh4g/native/user-play`. Copy that folder to your PC now and then.
- **To update:** download the new release (or `git pull` for the Docker script), build again and copy the new files over. An update can make the console compile its shaders once more; your save is kept.

### If something goes wrong

| What you see | What to do |
|---|---|
| The tool refuses your files | Only EUR with its v1.1.0 update, both decrypted. The message says which check failed; a damaged dump is always refused |
| Windows blocks the program and offers no "Run anyway" | Smart App Control is on, and it blocks unsigned programs. Use the Docker script instead |
| "Docker is not running" | Start Docker Desktop (or the Docker service) and run the command again |
| It closes at the start, or lacks memory | Application mode (hold **R**), not the Album. Check that `switch/mh4g/native/game` was copied whole |
| It stutters in places you already know | Set 2× in the L3 menu, turn edge smoothing off and hide the touch screen with **R3** |
| Anything else | Copy `switch/mh4g/native/logs/stdout.txt` before you open the game again (each start overwrites it) and [open an issue](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/issues) |

### Texture packs

**No texture pack comes with this project.** Bring your own pack made for Azahar or Citra (a folder that holds the `tex1_…` PNG files, possibly in sub-folders) and convert it **once, on the PC**, into the single archive the console reads:

```
./tools/mh4g-build/mh4g-build.sh hdpack --pack "/path/to/pack" --out ~/mh4g-out
```

For now this conversion needs the Docker script (on Windows, Docker Desktop and Git Bash); a tab for it in `mh4g-genesis.exe` is the next step.

It writes `<out>/sd/switch/mh4g/native/hdpack/<name>.hdpk` (`--name` sets the name; the pack is only read). The archive holds BC7 textures with mipmaps, made at half size for the images that are four times the game's texture or more and at most 2048 pixels on the longest side; the conversion takes several minutes and, for a large community pack, the archive is about 1.4 GB. Copy that file into `switch/mh4g/native/hdpack/` on the SD card. Keep **one** `.hdpk` there: with several, the first one wins. `--exclude-dir NAME` (repeatable) leaves out a folder of the pack, for example an alternative sheet of button icons.

The console also reads loose PNG files from that folder, but it decodes them on its own CPU into uncompressed images without mipmaps, which is too heavy for a whole pack: use the archive.

### Bringing a Citra or Azahar save

Citra and Azahar keep the game's data under `sdmc/Nintendo 3DS/<32 zeros>/<32 zeros>/` in their user folder, and the runtime uses the same two all-zero folders, so the paths match. From there copy **two folders**, whole:

- `title/<high>/<low>/data` (the save: it holds the file `00000001.metadata` and the folder `00000001`), where `<high>/<low>` are the folders of the game in your emulator;
- `extdata/00000000/<id>` (the game's extra data), where `<id>` is the game's folder there.

Put them in the same place under `switch/mh4g/native/user-play/sdmc/Nintendo 3DS/<32 zeros>/<32 zeros>/` on the SD card, creating the missing folders. You do **not** need to start the game once first. Do it before you first play; if the game has already made a new save there, delete that `data` folder and the `extdata` one first. Do not replace `user-play` as a whole. Saves from a real 3DS are not covered.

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
- **The Windows program** is distributed with the license texts of its parts and a written offer of its complete corresponding source (`payload/notices`).
- **The project distributes no built copy of the game**, because it contains code generated from the game. Whoever shares one must give with it its license, these terms and its complete corresponding source, as the GPL requires.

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
