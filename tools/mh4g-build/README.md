# mh4g-build: build your own copy of the port from your own copy of the game

A PC tool that needs **only Docker** (Docker Desktop on Windows/macOS, or Docker Engine on Linux). From **your own decrypted
copy** of Monster Hunter 4 Ultimate **EUR v1.1.0** (base game and its update) it checks the files, translates the game's code,
links it with the runtime of this repository and leaves a folder to copy to the SD card. **Nothing of the game and no
binary is distributed**: everything is built on your machine from public sources pinned by commit.
Only EUR v1.1.0 is supported in this release; anything else is refused with a message.

```
Linux / macOS / Git Bash:  ./tools/mh4g-build/mh4g-build.sh --base "MH4U.3ds" --update "MH4U-update.cia" --out ~/mh4g-out
Windows PowerShell:        .\tools\mh4g-build\mh4g-build.ps1 -Base "MH4U.3ds" -Update "MH4U-update.cia" -Out C:\mh4g-out
```

- Inputs: a **decrypted** base (`.3ds`, `.cci` or `.cxi`) and a **decrypted** update (`.cia`). Decrypting is out of scope.
  Folders of extracted ExeFS/RomFS files are not accepted.
- The output folder must be **outside** this repository (the tool refuses otherwise). It gets `sd/` (copy its CONTENT to the
  root of the SD card), `MANIFEST.txt` (names, sizes, SHA-256) and nothing else.
- Needs ~20 GB of free disk and the network the first time. The first build took 12 minutes on a 32-thread PC (plus about half an hour to build the image on the first run); expect longer on a smaller machine. Later runs reuse the caches.
- `--allow-unknown-romfs`: continue when a RomFS hash is not the known one. **Untested**; a damaged dump is always refused.
- `--clean` deletes the tool's Docker volumes (`mh4g-build-*`) and image after showing them.

**Texture packs: a second command.** The console reads one `.hdpk` archive (BC7 with mipmaps), not loose PNG files. Convert your own Azahar/Citra pack once, on the PC:

```
./tools/mh4g-build/mh4g-build.sh hdpack --pack "/path/to/pack" --out ~/mh4g-out [--name NAME] [--exclude-dir FOLDER_NAME ...]
.\tools\mh4g-build\mh4g-build.ps1 hdpack -Pack "C:\path\to\pack" -Out C:\mh4g-out [-Name NAME] [-ExcludeDir FOLDER_NAME, ...]
```

It builds `mh4n_hdpack` from the same pinned runtime tree, reads the pack read-only and writes `<out>/sd/switch/mh4g/native/hdpack/<name>.hdpk` with the project's own settings (`--scale half --max-size 2048 --verify`, BC7 quality `normal`). Copy it to the same folder of the SD card; keep one `.hdpk` there. No pack comes with this project.

**The NRO contains your game's code: never share it**, nor `sd/switch/mh4g/native/game`, nor the Docker volumes.
Play with the Switch in application mode (hold R while opening a game, then run the NRO from hbmenu).

Tested so far: Windows 11 with Docker Desktop, from Git Bash. The PowerShell script, Linux and macOS are untested; the image is amd64 only, so on Apple Silicon it runs emulated (speed not measured).

Tests of the tool (synthetic data only): `python -I -m unittest discover -t tools/mh4g-build -s tools/mh4g-build/tests`.
Design: `docs/platform/herramienta-mh4g-build.md`; decision: `docs/decisions/ADR-010-distribucion-herramienta.md`.
