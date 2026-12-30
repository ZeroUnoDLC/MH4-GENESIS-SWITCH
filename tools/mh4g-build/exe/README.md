# The Windows program (S7-09d, S7-10)

Sources of `mh4g-genesis.exe` (the guided window) and `mh4g-genesis-cli.exe` (the command line): `mh4g_genesis.py`, `../mh4g_build/gui.py` with
its texts (`texts.py`, Spanish and English) and look (`theme.py`), `../mh4g_build/winbuild.py` (the build), `../mh4g_build/textures.py` (texture
packs); and the scripts that make what travels with them. The `.exe`, the toolchain and the prebuilt libraries are NOT in the repository.

Build order (Linux image `mh4g-build:s7-09d`, devkitA64 r30 = GCC 16.1.0; Windows host for the last two):
1. `../mh4g-build.sh` on the player's inputs, once, to make the build directories (volumes `mh4g-build-*`).
2. `probe_nogame.sh` (the gate: the runtime built with no game input equals the real build) and `make_prebuilt.sh` (the game-free set).
3. `make_snapshot.py` (the patched Python generators), `make_toolchain.py` (the trimmed devkitA64 from a Windows install).
4. `make_hdpack_exe.sh`: the texture converter, `mh4n_hdpack.exe`, cross-compiled from the same runtime tree.
5. `build_exe.py` with a venv that has PyInstaller 6.22.3 and Pillow 13.0.0: bundle + payload next to it. The venv is made with python.org's own
   Python 3.13.9 (another distribution's is refused): `msiexec /a <package>.msi /qn TARGETDIR=<dir>` on its `core`, `exe`, `lib` and `tcltk`
   packages gives it without installing anything.

6. `installer.iss` with Inno Setup 7.1.1 (`innosetup-7.1.1-x64.exe /PORTABLE=1 /CURRENTUSER /DIR=<dir>` leaves it in a folder of its own):
   `ISCC.exe /DBundle=<dist>\mh4g-genesis /DArt=<dist>\installer-art /DOut=<dir> installer.iss` gives `mh4g-genesis-setup.exe`, one file, per
   user, with no administrator rights.

The logo is `../assets/zero-logo.png`; the icon and the installer's images are drawn from it each time. It is not under the GPL (`notices/NOTICE.txt`).

`mh4g-genesis-cli.exe --help` lists the command line. Unit tests: `python -I -m unittest discover -t tools/mh4g-build -s tools/mh4g-build/tests`.
