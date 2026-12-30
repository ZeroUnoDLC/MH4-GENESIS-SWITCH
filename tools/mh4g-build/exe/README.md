# The Windows program (S7-09d)

Sources of `mh4g-genesis.exe`: the window and the command line (`mh4g_genesis.py`, `../mh4g_build/gui.py`, `../mh4g_build/winbuild.py`),
and the scripts that make what travels with it. The `.exe`, the toolchain and the prebuilt libraries are NOT in the repository.

Build order (Linux image `mh4g-build:s7-09d`, devkitA64 r30 = GCC 16.1.0; Windows host for the last two):
1. `../mh4g-build.sh` on the player's inputs, once, to make the build directories (volumes `mh4g-build-*`).
2. `probe_nogame.sh` (the gate: the runtime built with no game input equals the real build) and `make_prebuilt.sh` (the game-free set).
3. `make_snapshot.py` (the patched Python generators), `make_toolchain.py` (the trimmed devkitA64 from a Windows install).
4. `build_exe.py` with a venv that has PyInstaller 6.22.3 and Pillow 13.0.0: bundle + payload next to it. The venv is made with python.org's own
   Python 3.13.9 (another distribution's is refused): `msiexec /a <package>.msi /qn TARGETDIR=<dir>` on its `core`, `exe`, `lib` and `tcltk`
   packages gives it without installing anything.

The program: `mh4g-genesis.exe` opens the window; with arguments it is the CLI (`--help`). Unit tests: `python -I -m unittest discover -t tools/mh4g-build -s tools/mh4g-build/tests`.
