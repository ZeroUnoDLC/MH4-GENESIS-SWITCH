# La herramienta del jugador: de su copia del juego al NRO en la SD (S7-09b)

Estado: **construida y verificada en nuestra PC (partes 1 y 2 de S7-09b; resultados en la sección 10); la prueba en la consola con el NRO de la herramienta es del director.** Decisiones del director del 10 de diciembre de 2026 (opción A de [ADR-010](../decisions/ADR-010-distribucion-herramienta.md), **Propuesta** hasta su visto bueno): una herramienta de PC en Docker; **sólo EUR v1.1.0**; la pantalla táctil en su esquina a 1× (0175, 320×240); **ningún NRO en ninguna entrega**: la primera versión jugable se entrega como **una herramienta de PC en Docker**. Toma la copia del jugador de MH4U **EUR v1.1.0** (base y actualización), la comprueba, traduce el código a C, lo enlaza con el runtime y deja una carpeta lista para copiar a la SD. **No se distribuye ningún binario ni contenido del juego**: la imagen de Docker se construye en la máquina del jugador desde un Dockerfile del repositorio, con imágenes base públicas fijadas por *digest* y fuentes públicas fijadas por *commit* (PLAN §18, AGENTS.md regla 5). El NRO que sale **enlaza el código traducido del título** (`--code static`, [native-switch-build-mh4n.md:222](native-switch-build-mh4n.md)) y por eso es del jugador y no se comparte nunca.

Todo lo que sigue se leyó de los *scripts*, los parches, los volúmenes de Docker (sólo lectura) y los registros; lo que no se pudo comprobar va marcado **[?]**.

## 1. La tubería de hoy, de los archivos del jugador al NRO

```
 base .3ds/.cci/.cxi ─┐                                               ┌─> game/{exheader,code,icon,romfs,update_romfs}.bin
 update .cia ─────────┴─ prepare_game.py (native 4115c4e) ────────────┤
                                                                      └─> code.bin + exheader.bin del UPDATE ──┐
 MH4UltimateDC 68251476 + 0004 ── emit_game.py ── C del juego (209 archivos, 323 MB) <──────────────────────────┘
 RomFS base ── tools/pica_native.py (mh4n) ── pica_native.c
 C del juego + rc_dll.c + recomp.h (árbol mh4n parcheado) ── devkitA64 -O1 ── libcode.a (+ pica_native.o)
 4u-native cd1b36ed/mh4n + patches-mh4n ── árbol ─┐
 NXVK a5841f80 ── libnvk.a + 17 archivos ─────────┴── runner-nro view ── dekopon-game.nro
```

### 1.1 Entradas que necesitan el generador y el runtime

| Archivo (en `switch/mh4g/native/game/` de la SD) | Qué es | De dónde sale | Quién lo lee |
|---|---|---|---|
| `exheader.bin` (2048 B) | el exheader **de la actualización** | `prepare_game.py:315-317` | `loader.cpp:103`; el generador (`emit_game.py:34`) |
| `code.bin` (16 261 120 B = 0xF82000) | el `.code` **de la actualización**, **descomprimido** | `prepare_game.py:279-284,307-308` | `loader.cpp:104`; el generador, que lo descomprime él mismo desde el volcado (`codebin2elf.load_code`) |
| `icon.bin` (14 016 B) | el SMDH del ExeFS de la actualización (la región «auto» sale de aquí) | `prepare_game.py:300-313` | `fs_state.cpp:178` |
| `romfs.bin` (2 718 121 984 B) | la sección RomFS **del juego base** | `prepare_game.py:318` | `fs_state.cpp:154`; `pica_native.py` |
| `update_romfs.bin` (34 476 032 B) | la sección RomFS de la actualización | `prepare_game.py:319` | `fs_state.cpp:155` |

Las rutas de `fs_state.cpp` y `loader.cpp` son del árbol parcheado del volumen `mh4g-s7` (`/mh4n-src/native/src/...`). Un `source.txt` con `base=`/`update=` puede sustituir a los dos RomFS (`fs_state.cpp:157-170`, `dump_source.h:1-8`), pero apunta a un `.3ds` de 4 GiB que no cabe en FAT32 ([E17](../EXPERIMENTOS.md)): **no se usa**. Total en la SD: ~2,77 GB; el mayor, `romfs.bin`, está por debajo del tope FAT32 de 4 GiB − 1 ([s6-09-g1-pc.md:91](../testing/s6-09-g1-pc.md)). Qué hashes comprueba la herramienta: sección 6. Su `exheader.bin` y el `.code` de la actualización que se extrajo para el generador (`/g04/game/dump`) son **el mismo exheader** (mismos bytes) y el `code.bin` descomprimido es el de la lista de versiones (sección 7).

Cómo se hizo en S6-09: `tools/s6_g1_pc.sh game` (`:74-83`) corre `prepare_game.py --base --update -o` de MH4UltimateDC `native` **4115c4e** dentro de la imagen de la PC, con los volcados montados `:ro`; mueve `info.txt` (nombra los archivos de entrada) fuera de la carpeta de la SD. El script lee `config/versions.json` de **su** árbol (`prepare_game.py:51`); ese archivo es **idéntico** al de MH4UltimateDC `68251476` (comprobado con `cmp`).

### 1.2 El C del juego (el «generador de S1»)

- **Qué es `/g04/s1/new/src`.** El C de la etapa S2-14 ([E26](../EXPERIMENTOS.md), [vida-de-flags.md](../recompilation/vida-de-flags.md)): el traductor de **MH4UltimateDC `68251476c441ef0c716967b8345f1b89988dc3c8`** con **nuestro parche** `runtime/dekopon/patches/0004-recomp-nzcv-liveness.patch` (754 líneas, SHA-256 `d939f65f…`) sobre `tools/recompile.py`, `tools/recomp/emit.py`, `tools/recomp/gametest.py` y `tools/recomp/runtime/recomp.h`. Comprobado en el volumen `mh4g-g04`: `/s1/mh4u/{config,tools}` difiere de `/mh4u` (el árbol limpio en `68251476`) **exactamente** en esos cuatro archivos, y `config/` es igual.
- **El comando.** `tools/emit_game.py <tools> <dump> <out>` (`emit_game.py:21-59`): lee `exheader.bin` y `code.bin` del volcado extraído de la **actualización** (en `g04:/game/dump`, `info.txt`: «source: update.cia», no descifrado: no hace falta), comprueba la versión con `config/versions.json` por el SHA-1 del código descomprimido (`:39-42`, `build_game.check_version`, `build_game.py:265-272`), traduce las tablas de entradas, *hooks* y *tunables* de USA v1.3.0 a EUR v1.1.0 con `config/shifts/eur_v110.txt` (`build_game.py:294-312`; 80 líneas, 31364 de 31409 funciones) y llama a `recompile.recompile`.
- **Resultado** (`/g04/s1/new/report.txt`): 40 562 funciones, 3 257 056 instrucciones, 0 problemas, 208 archivos C (+ `rc_dll.c` = 209 objetos), 32 puntos de *hook*, 3 *tunables*; análisis 29 s y emisión 92 s en Python 3.13 ([E26](../EXPERIMENTOS.md)).
- **No es** `tools/build_game.py --game-version eur_v110` de 4u-native ([s7-06-onescreen.md:159](../research/s7-06-onescreen.md)): ese camino da una biblioteca con `rc_game_version` y `rc_port_addr_*`; la nuestra no los tiene y por eso existe `0075`.
- **El contrato de `recomp.h`.** El C emitido usa `RC_TICKF`, que no está en ninguna copia upstream. `patches-mh4n/0010` lo trae al `recomp.h` del árbol mh4n (su cabecera lo dice); por eso el C se compila contra **el `recomp.h` del árbol parcheado** (`s6_native.sh:349-351`, `-I$rt`), no contra el de MH4UltimateDC. S7-01 comprobó que una biblioteca así sale con el mismo tamaño y SHA-256 que la de S6-09b ([native-switch-build-mh4n.md:50](native-switch-build-mh4n.md)).
- Dependencias de Python: sólo biblioteca estándar en `recompile.py`, `recomp/analysis.py`, `recomp/emit.py`, `exheader.py` (`rg '^import|^from'`); `pyelftools`, `unicorn` y `capstone` del *venv* de `g04` son de `gametest` y de las pruebas, no del generador. Python 3.11.2 (la imagen de la herramienta) da el **mismo C**, byte a byte, que 3.13.5 (la de S1): sección 10.

### 1.3 La tabla de PICA (`pica_native.c`)

`tools/pica_native.py --romfs romfs.bin -o pica_native.c` del árbol mh4n (de 4u-native, **no** de MH4UltimateDC; `s6_native.sh:325`) lee `system/ltshader/LtShaderPackage.lfx` del RomFS **base** y escribe C: «155 shader entry points as C (57 with control flow … 1 left to the interpreter)» (`/code/pica-g1rt.log` del volumen `mh4g-s609a`). Se compila con las banderas del código y se agrega a `libcode.a` como `pica_native.o`, con su propio sello (`s6_native.sh:314-336`). El NRO la enlaza con `-Wl,-u,pica_native_table` (`:387-392`). Es **privado** como el resto del C ([native-switch-build-mh4n.md:218](native-switch-build-mh4n.md)).

### 1.4 La biblioteca de código para la consola (`code-switch g1rt`)

`s6_native.sh:338-373`: `aarch64-none-elf-gcc` de devkitA64 (GCC 15.2.0 al hacerse S7-09b; **GCC 16.1.0 desde S7-09d**, sección 12), banderas `-march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -ffunction-sections -D__SWITCH__ -O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w -fno-lto -std=gnu11 -DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT -I<runtime del árbol> -I<C>` (`:349-351`, variante `g1rt`/`view` en `:300-302`). Un objeto por archivo C más `rc_dll.c` del árbol parcheado; `ar rcs libcode.a`. Medido: 209 objetos en **347 s** con `JOBS=14` ([native-switch-build-mh4n.md:63](native-switch-build-mh4n.md); ~1 GB de RAM por trabajo, `s6_native.sh:63`); `libcode.a` pesa 171 153 262 B y el volumen `mh4g-s609a` 332 MB (164 MB de objetos).

### 1.5 El runtime (el árbol de 4u-native más nuestra serie)

- **Árbol.** `git archive … cd1b36ed502c4a457497ee457ab64ebeae220bb4 mh4n` de `github.com/khorne-hub/4u-native`, extraído con `--strip-components=1` (`s6_native.sh:114,170`; `prepare` comprueba el id del commit del tar con `git get-tar-commit-id`, `:166-169`). Árbol Git `cd1b36ed:mh4n` = `d45a9b3d6dd447994294a0f05cd5208359f50cda`.
- **Serie.** `runtime/switch_native/patches-mh4n/*.patch`, 152 parches (0001–0176, sin `0111`), aplicados en orden con `git apply --check` y `git apply` sobre un commit base `s7-base` (`s6_native.sh:175-192`, sello = SHA-256 de todos los parches). Cada cabecera lleva el aviso de la sección 7 de khorne-hub (`patches-mh4n/README.md`).
- **Compilación.** `cmake -S $TREE/native -G Ninja -DCMAKE_TOOLCHAIN_FILE=/opt/devkitpro/cmake/Switch.cmake -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF -DMH4N_STATIC_CODE_LIBRARY=<libcode.a> -DMH4N_PREEMPT_DIRECT=ON -DMH4N_NXVK_ROOT=/nxvk -DCMAKE_EXE_LINKER_FLAGS_RELEASE=-Wl,-u,pica_native_table -UCMAKE_EXE_LINKER_FLAGS` y `ninja mh4u_native_runner_nx_nro` (`s6_native.sh:402-408`); la receta de hoy es `artifacts/S7-08-20261210/scripts/nro8.sh:5-6` (`runner-nro view`). Sin red (todo el código de terceros está en el árbol: `native/third_party/{basisu,bc7,enet,fmt,glslang,inih,png,rhi,vulkan,xxhash}`; el único `find_package` es `Threads` y `SDL3`, que sólo se pide con `MH4N_APP`).
- **Comprobaciones del *script*** (`:415-431`): sin `dlopen`, `rc_code_init` y `pica_native_table` definidos, `vk_icdGetInstanceProcAddr`, el presentador y el *renderer* enlazados.
- **Resultado actual:** NRO de 141 916 357 B, ELF de 369 MB (`.text` 125,7 MB), 0 avisos (`artifacts/S7-08-20261210/logs/nro-run.log:38-53`).
- **Toolchain.** (S7-09b) devkitA64 r29.2-1 (GCC 15.2.0); **desde S7-09d, devkitA64 r30-1 (GCC 16.1.0, binutils 2.46.0)**, libnx 4.12.0-1, switch-tools 1.13.1-1, CMake 3.31.6, Ninja 1.11.1, en la imagen `mh4g-nxvk:a5841f80` (sección 3).

### 1.6 NXVK (el controlador de Vulkan) y «lo de Dekopon»

- NXVK `a5841f80f80567a15a27653ded53a50d565d28c9` (rama `switch` de `github.com/PalindromicBreadLoaf/nxvk`, Mesa 26.2.2), árbol Git `81a8d0bd4d3ddc9eb481d49d42192b79ded0558e`, limpio en el volumen `mh4g-g03`.
- Se compila con `make driver CONTAINER= DEVKITPRO=/opt/devkitpro` **con sólo la carpeta `nxvk` montada en `/work`** (sus *scripts* fijan `/work` como raíz; [dekopon-nxvk.md:43,47](dekopon-nxvk.md); `g03_dekopon.sh:27-44`). Da `libnvk.a` (SHA-256 `684b8d8d…2e19`, `artifacts/G03-20261120/nxvk-sha256.txt`) y 17 archivos de apoyo, que el CMake del *runner* enlaza por ruta (`0023`, líneas 37-56 del parche). Compilación medida: 1230 pasos en 97 s (`nxvk-driver.log`, tras la configuración de las herramientas nativas); el volumen ocupa 1,7 GB (658 MB de `.git`, 462 MB de `switch/build`).
- Necesita red: Meson descarga *crates* de `static.crates.io` y zlib/expat (los `.wrap` fijan el SHA-256 de cada archivo: `subprojects/syn-2-rs.wrap`).
- **Dekopon no entra en el NRO de mh4n.** El nombre del archivo, `dekopon-game.nro`, es el que lanza la consola desde hace sprints; el código de Dekopon (`runtime/dekopon/`, `upstream/Dekopon`) sólo lo usaba el híbrido de las etapas 2 a 5 (retirado, [dekopon-nxvk.md:9](dekopon-nxvk.md)). De Dekopon sólo queda **el orden de enlace** de NXVK (`0055`). Para esta herramienta no hace falta clonarlo.

## 2. Qué necesita en la SD un jugador nuevo

Valores de `settings.h` en el árbol parcheado (`/mh4n-src/native/include/mh4n/settings.h`):

| Ruta (relativa a la raíz de la SD) | Quién la pone | Líneas |
|---|---|---|
| `switch/mh4g-genesis/mh4g-genesis.nro` (carpeta propia, para no chocar con el `dekopon-game.nro` privado del director; las rutas del NRO son relativas a `sdmc:/` porque el programa hace `chdir("sdmc:/")`, `switch_entry.cpp:537`, así que la carpeta del NRO no cambia nada) | la herramienta | — |
| `switch/mh4g/native/game/` (los 5 archivos de arriba) | la herramienta | `settings.h:289` |
| `switch/mh4g/native/user-play/` | la herramienta crea la carpeta **vacía**; los datos los hace el runtime | `settings.h:40`, `switch_entry.cpp:660-675` |
| `switch/mh4g/native/cache/` (caché de *pipelines*) | el NRO con `mkdir` | `switch_entry.cpp:726-733` |
| `switch/mh4g/native/settings.ini` | el menú de imagen (L3) | `settings.h:35` |
| `switch/mh4g/native/hdpack/` (texturas HD) | **el jugador, si quiere**; si existe, el NRO pone `MH4N_TEXTURE_PACKS` | `settings.h:288-296` |

- **Sin argumentos** (arranque desde hbmenu) el NRO usa `DefaultCommandLine` (`settings.h:288-296`): `switch/mh4g/native/game --code static --user switch/mh4g/native/user-play --audio horizon --input-source horizon --gpu native-display --display --pipeline-dir switch/mh4g/native/cache --layout single --set 0:single_screen=on --frames 4294967295`, más `settings.ini` si existe (2× por defecto, `settings.h:42-52`).
- **`playbase`** es la carpeta de usuario de las corridas de medición (configuración, `gamecoin` y una partida desechable, de S7-05): **nunca se entrega**. Si `user-play` no existe y `playbase` sí, el NRO copia (`switch_entry.cpp:668-673`). Sin ninguna de las dos, la carpeta **no existe** y el runtime no la crea: `cfg` registra «user folder … does not exist: no config is made, console id 0 for this run» (`cfg_service.cpp:506-516`) y `FormatSaveData` falla con «there is no user folder (--user)» (`archive_savedata.cpp:400-402`). Por eso **la herramienta debe crear `user-play/` vacía**. Con la carpeta vacía el runtime hace él mismo la partida de configuración con un identificador de consola al azar (`EnsureConfigFile`, `cfg_service.cpp:506`, `cfg_store.h:10-30`, D37) y `FormatSaveData` rehace la carpeta del guardado del juego (`archive_savedata.cpp:395-420`). **Comprobado en la PC (sección 10):** desde una carpeta totalmente vacía el juego llega a la misma escena que con el `userbase`; no hace falta ningún parche. En la consola no se probó.
- **Cierre:** el combo ZL + ZR + L + R + + + − ([s6-11-audio-entrada.md:13](../testing/s6-11-audio-entrada.md)), o HOME. **Modo aplicación obligatorio:** hbmenu abierto con R mantenido sobre un juego (en modo *applet* hay 394 MiB y el NRO se niega, [s6-09-g1-consola.md:98](../testing/s6-09-g1-consola.md)).

## 3. Diseño de la herramienta

### 3.1 Cara al jugador

`tools/mh4g-build/mh4g-build.sh` (Linux, macOS, Git Bash; en Windows el camino principal es `mh4g-genesis.exe`, [instalador-windows.md](instalador-windows.md); el *script* de PowerShell se retiró en S7-09d): un comando, dos argumentos de entrada y uno de salida. Necesitan **sólo Docker** (Desktop o Engine) y el repositorio clonado.

```
./mh4g-build.sh --base "MH4U.3ds" --update "MH4U-update.cia" --out ./out
  -> out/sd/switch/mh4g-genesis/mh4g-genesis.nro
     out/sd/switch/mh4g/native/game/{exheader,code,icon,romfs,update_romfs}.bin
     out/sd/switch/mh4g/native/user-play/            (vacía)
     out/MANIFEST.txt                                (hashes y tamaños de lo que se escribió)
```

El jugador copia `out/sd/` a la raíz de la SD. Sin red tras la primera construcción (la imagen y los volúmenes se reusan).

### 3.2 Piezas

| Pieza | Qué es |
|---|---|
| `Dockerfile` | una sola imagen. `FROM devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282` y los pasos del Dockerfile de NXVK ([dekopon-nxvk.md:24-28](dekopon-nxvk.md)) con las versiones **fijadas**: `meson==1.12.1 mako==1.4.3 pyyaml==6.0.3`, Rust `nightly-2026-07-02`, `cargo install --locked bindgen-cli@0.73.2 cbindgen@0.29.4` (el Dockerfile de NXVK no las fija; las versiones salen de `docker run mh4g-nxvk:a5841f80 cargo install --list`), y `git`. Lo que sigue **sin** fijar: los paquetes `apt` de Debian (LLVM 15.0.6-4, `spirv-tools` de *trixie*; versiones registradas arriba) |
| Núcleo de Python (`mh4g_build/`) | detección de entradas, comprobación de versión, mensajes de rechazo, `MANIFEST`, orquestación de los pasos de abajo. Pruebas `python -I -m unittest` con ficheros **sintéticos** |
| Pasos dentro del contenedor | reusan `tools/s6_native.sh` (`prepare`, `code-switch g1rt`, `runner-nro view`), que se monta `:ro` del repositorio. Sin cambios de comportamiento: así el NRO sale de la misma receta que el del director |
| Volúmenes propios | `mh4g-build-src` (NXVK, árbol mh4n, fuentes fijadas), `mh4g-build-gen` (C del juego: **privado**), `mh4g-build-code` (`libcode.a`), `mh4g-build-work` (compilaciones). Nunca `mh4g-s609`, `mh4g-s609a` ni los demás `mh4g-*` del proyecto |
| Fuentes fijadas | MH4UltimateDC `68251476c441ef0c716967b8345f1b89988dc3c8` (árbol `9b043a16e055007712cabea6bf4111bc667ac488`) + nuestro `0004`; MH4UltimateDC-native `4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f` (árbol `d69deb202fb3688622e43335a2bf97c9a0f54888`; sólo `tools/native/prepare_game.py` y sus herramientas); 4u-native `cd1b36ed502c4a457497ee457ab64ebeae220bb4` (árbol de `mh4n/`: `d45a9b3d…`); NXVK `a5841f80f80567a15a27653ded53a50d565d28c9`. Se bajan de `github.com` (`git fetch --depth 1 origin <sha>`) y se **comprueba el árbol Git** antes de usarlas |

### 3.3 Orden de los pasos (cada uno con su sello y reanudable)

1. **Entradas y versión.** Detectar formato, cifrado y carpetas; comprobar la integridad con `verify_ncch.py` (**sin bandera**: un volcado dañado se rechaza); extraer la actualización y comprobar el SHA-1 del código y del exheader (sección 6). Si falla, se sale **antes** de compilar nada. El RomFS se comprueba después de `prepare_game.py`.
2. **Imagen** (`docker build`, una vez). Descarga la base y compila nada del juego.
3. **Fuentes y NXVK** (una vez, ~minutos): clonar, comprobar árboles, aplicar `0004` a MH4UltimateDC, `prepare` del árbol mh4n con los 152 parches, `make driver`.
4. **Carpeta del juego** (`prepare_game.py`), con las entradas montadas `:ro`; la salida va directo a `out/sd/.../game/`.
5. **Generador** (`emit_game.py`) → C en `mh4g-build-gen`. Mismos *tools*, misma configuración.
6. **Tabla de PICA y `code-switch g1rt`** → `libcode.a` en `mh4g-build-code`.
7. **`runner-nro view`** → NRO en `out/sd/switch/`.
8. `MANIFEST.txt` (nombres, tamaños y SHA-256 de lo escrito; nunca contenido). Mensaje final con los pasos de la SD.

El jugador puede borrar los volúmenes `mh4g-build-*` con un subcomando `--clean` (muestra la lista antes). Sólo se escribe `out/`; las entradas van `:ro` y **no se modifican**. La herramienta imprime únicamente hashes y tamaños de los archivos del jugador, los créditos de la sección 7 al empezar y, al terminar, un aviso grande de que el NRO lleva el código del juego y no se comparte. **Se niega a escribir** si la carpeta de salida está dentro del repositorio.

### 3.4 Qué se comprueba y qué se rechaza (sin contenido en los mensajes)

- Formatos aceptados: **sección 6**.
- Cada rechazo dice qué se recibió (versión reconocida por nombre, o «desconocida») y qué hace falta, en inglés y español. Sin contenido del juego.
- El código de salida distingue «entrada incorrecta» (2) de «falló la construcción» (1).

## 4. Formatos de volcado (punto 6)

`extract_ncch.py` (`tools/`, MH4UltimateDC) acepta **volcados descifrados** (`:1-12`): NCSD (`.3ds`/`.cci`), CIA (`.cia`) y NCCH (`.cxi`/`.cfa`); **no descifra** («this tool never handles keys») y avisa si la entrada está cifrada. `prepare_game.py` pide la actualización como `.cia` o como el contenido instalado (`.app` de `title/<categoría de actualizaciones>/<id>/content/` de la SD virtual de Azahar, con su `.tmd` al lado; `prepare_game.py:92-170`) y la base como `.3ds`/`.cci`/`.cxi` (`:6-13`).

| Formato del jugador | Primera versión |
|---|---|
| Base `.3ds` / `.cci` / `.cxi` **descifrada** | **sí** (S6-09b lo hizo con una base así) |
| Actualización `.cia` **descifrada** | **sí** (la del director es una así; un `.cia` descifrado en PC suele decir v1.0.0 aunque el código sea de v1.1.0: manda el SHA-1 del código, `prepare_game.py:286-293`, `build_game.py:275-286`) |
| Actualización instalada (`.app` + `.tmd`) | sí, tal como lo admite `prepare_game.py` (**[?]** sin probar aquí) |
| Base `.cia` | **[?]** `extract_ncch` lo detecta; no probado. Documentar como «puede funcionar» |
| Carpetas ExeFS/RomFS extraídas (Azahar, GodMode9) | **no**: el runtime necesita la **imagen** RomFS (IVFC, `romfs_image.py`), no el árbol de archivos. Rechazo con mensaje claro |
| Volcados cifrados | **no** (fuera de alcance); mensaje con la causa y una línea sobre «descifrar con tu propia 3DS» |

Recomendación: **un solo camino de punta a punta garantizado** (base `.3ds`/`.cci` descifrada + actualización `.cia` descifrada); el resto, como extras sin garantía. Comprobación de integridad opcional previa: `verify_ncch.py` (hashes del NCCH y árbol IVFC de tres niveles, `tools/verify_ncch.py:1-12`), que distingue un volcado dañado (como el primero del director, [E17](../EXPERIMENTOS.md)) de uno bueno sin necesitar un hash conocido.

## 5. La partida desde Citra o Azahar (punto 5)

La del director: `artifacts/partida-citra/NOTA.txt`. Se **copian dos carpetas** de la SD virtual del emulador a `user-play/sdmc/Nintendo 3DS/<ceros>/<ceros>/`: la del guardado (`title/<categoría del juego>/<id del juego>/data`) y la de *extdata* del juego (`extdata/00000000/<id>`), con las carpetas de Citra tal cual. En Azahar y en Citra los dos identificadores de usuario son ceros (`artifacts/partida-citra/sd/switch/mh4g/native/user-play/sdmc/Nintendo 3DS/…` lo muestra), así que la ruta destino es **igual** que la de origen. Se copia **sin** `--fresh-user` ni `playbase`. El juego lee su partida por la misma `FormatSaveData`/`extdata` que Azahar (`archive_extsavedata.cpp` y `archive_savedata.cpp` de `services/fs`). Los guardados de una 3DS real (Checkpoint/JKSM) **no** están cubiertos en esta versión: **[?]**.

## 6. Cómo se reconoce EUR v1.1.0 y las demás versiones (punto 7)

Lista de `config/versions.json` (MH4UltimateDC `68251476`, líneas 5-60; público): **SHA-1 del `.code` descomprimido** y **SHA-1 de los primeros 64 bytes del exheader (SCI)**.

| Versión | `code_sha1` | `exheader_sci_sha1` | Tamaño de `code` |
|---|---|---|---|
| **EUR v1.1.0 (actualización)** | `0a927cb1a59d90c8c806fed091b3755cd518b3f8` | `4b616a9ab78781213c1bffa1840d623f7d5cfe7d` | 0xF82000 |
| USA v1.3.0 (actualización) | `c9225f87ca3f65e8537484d029b08b8b04c3717d` | `df862f7556cd8ec22496512a358bd639a98e3cdd` | 0xF82000 |
| USA v0.1.0 (base sin actualizar) | `6fac6b17f64e453a1c70b5727787fd1618119917` | `58a5f5e1f9ff58a4339d0ea74fa9e8838f7720ba` | 0xF82000 |
| EUR v1.0.0 (base sin actualizar) | `af19fba3a7e5150b55edfd2e2675dc24bfcabc06` | `ac9ab031eddf01007f4502fa5bda92caba8fa5c7` | 0xF82000 |

**Comprobado con la entrada del director** (sólo hashes, de `g04:/game/dump` y `s609:/game`): el `.code` de la actualización descomprime a 16 261 120 B con SHA-1 `0a927cb1…` y el SCI del exheader da `4b616a9a…`: **las dos coinciden con EUR v1.1.0**.

Reglas propuestas:
- **Aceptar** sólo si `code_sha1` y `exheader_sci_sha1` son los de EUR v1.1.0, y el `program id` del exheader es el de EUR (el de la base y el de la actualización coinciden en el programa).
- **Diagnósticos** con nombre para las otras tres filas (en especial «base sin actualizar» y «USA v1.3.0: no soportada en esta versión»). Para una versión que **no** está en la lista (otra región, un código con *mods*) basta decir «versión desconocida» y dar los dos SHA-1 que se calcularon; no se afirma qué región es, porque `versions.json` sólo cubre cuatro versiones.
- **RomFS.** `versions.json` no trae hashes de RomFS, y el RomFS del jugador es lo que se copia a la SD. Valores que la herramienta comprueba: son los de un volcado verificado de EUR v1.1.0, el único testigo hasta hoy, y todo volcado correcto debería coincidir: `romfs.bin` 2 718 121 984 B, SHA-256 `67f0bf077301d4445da0a4f805964fdc4c55b485d1414a643eedfc6de21688ef`; `update_romfs.bin` 34 476 032 B, SHA-256 `d6fd78d598e7296e5b2827a2891b092f9d41cbc0a1c1281427c49ef95a289c0b`. **[?]** No hay un segundo volcado bueno para ver que otro jugador obtiene los mismos bytes: un RomFS descifrado debería ser idéntico (la superficie la autentica el hash de su NCCH), pero sólo hay un testigo. **Decisión del orquestador:** `verify_ncch.py` es la puerta de integridad (sin bandera) y un SHA-256 distinto del conocido se **rechaza**; sólo `--allow-unknown-romfs` deja seguir, con un aviso fuerte de que no está probado.

## 7. Disco y tiempo (punto 8; mediciones de nuestras compilaciones, máquina de 32 hilos y 16 GB para Docker)

| Paso | Medido (nuestra máquina) | Fuente |
|---|---|---|
| Imagen de Docker | descarga de la base (2,8 GB descomprimidos) + `apt` 1,18 GB + Rust 725 MB + herramientas: la imagen mide **5,68 GB** | `docker image inspect mh4g-nxvk:a5841f80` |
| NXVK (herramientas nativas + `make driver`) | 1230 pasos en 97 s la parte de la consola; la de las herramientas nativas no se midió **[?]** | `artifacts/G03-20261120/nxvk-driver.log` |
| Árbol mh4n y módulos | 101 pasos en 49 s (parcial, con parte ya hecha) **[?]**; el *renderer* y el NRO 64–80 s con el resto hecho | `artifacts/S7-01-20261129/logs/switch-modules.txt:182`, `artifacts/S7-02-20261129/logs/view-build-ninja.log:205`, `nro-run.log:38` |
| Generador de C | análisis 29 s + emisión 92 s (un hilo) | `g04:/s1/new/report.txt` |
| C del juego con devkitA64 | **347 s** con 14 trabajos (209 objetos) | `native-switch-build-mh4n.md:63` |
| Tabla de PICA | segundos | `pica-g1rt.log` |
| Copia de los volcados a `game/` | `prepare_game.py` 16 s en nuestra máquina | `s6-09-g1-pc.md:41` |

**Estimación para un jugador** (8 núcleos, 16 GB de RAM, SSD): la primera construcción **40–70 min**; las siguientes, con los volúmenes, **~10 min** (sólo el NRO). RAM: ~1 GB por trabajo del compilador del juego; en Docker Desktop con WSL2 la memoria por defecto es la mitad de la del equipo, así que la herramienta elige `JOBS` por la memoria que ve Docker (≥ 8 GB recomendados). **Estas cifras son estimaciones**; la parte 2 mide una corrida limpia con el reloj.

Disco necesario (de los volúmenes y la imagen de hoy): imagen 5,7 GB; NXVK 1,7 GB (con `--depth 1` menos); árbol mh4n 64 MB y sus compilaciones ~3 GB (1,2 + 1,7); C del juego 323 MB; `libcode.a` y objetos 335 MB; salida 2,9 GB. Total **~14–15 GB**; pedir **20 GB libres** (las capas de construcción se duplican mientras dura). El 16,1 GB de `azahar-build-environment` **no hace falta**: el generador y `prepare_game.py` corren con la biblioteca estándar de Python (**[?]** 3.11).

## 8. Riesgos y preguntas abiertas

1. **No reproducibilidad de la imagen.** `apt` (Debian *trixie*), el `curl | sh` de Rust y los *crates* no están congelados por *digest*; sólo lo está la base. Un cambio de `apt` puede cambiar el compilador de Mesa. Mitigación: versiones fijadas donde se pueda, y la parte 2 compara `libnvk.a` con la de `mh4g-g03` y el NRO con el del orquestador. **[?]**
2. **Redes.** Hace falta: Docker Hub (base), `deb.debian.org`, `sh.rustup.rs`, `crates.io`/`static.crates.io`, `github.com`. Si un *commit* o una imagen desaparece, la herramienta no puede construir: aviso en el README.
3. **El NRO contiene el código del juego traducido.** No se comparte, nunca: aviso impreso y en el README. La herramienta no empaqueta zips.
4. **Licencias.** Se distribuyen fuentes (nuestro Dockerfile, *scripts*, parches `0001`…`0176` y `0004`), no binarios. Cualquier binario que algún día se distribuya GPL exige la fuente exacta; eso es la auditoría de PLAN §18, fuera de esta tarea. La herramienta debe imprimir al arrancar los créditos de la sección 7 (el NRO ya los imprime, `0030`).
5. **Arranque desde una carpeta de usuario vacía:** comprobado en la PC (sección 10); falta la consola. Si allí fallara, la salida es un parche nuevo del runtime; nunca un `userbase` ni una partida entregados.
6. **Plataformas.** La imagen es `linux/amd64` (la base `devkitpro/devkita64` es sólo `amd64`): en Apple Silicon o Linux ARM corre emulada y mucho más lenta. Rutas con espacios, Windows con `MSYS_NO_PATHCONV` (Git Bash) y los *scripts* de PowerShell necesitan pruebas; los volúmenes con nombre evitan los montajes lentos de `/work`.
7. **Python 3.11 frente a 3.13** en el generador: resuelto, el C sale idéntico (sección 10).
8. **Dos RomFS en la SD son ~2,77 GB** y el tope de FAT32 por archivo es 4 GiB − 1; una base de otra edición con RomFS mayor no cabría: no es el caso del EUR.
9. **Qué NRO se prueba.** El de la herramienta debe ser igual al `runner-nro view` del orquestador del mismo árbol; si el enlace no es reproducible se comparan secciones y símbolos (parte 2).

## 9. Qué NO hace la primera versión

Descifrar volcados; EUR/USA distintos de EUR v1.1.0; un runtime precompilado; distribuir imagen de Docker, NRO, C o bibliotecas; instalar en la SD (la copia a la tarjeta la hace el jugador); guardados de 3DS reales.

## 10. Verificación en nuestra PC (S7-09b, parte 2, 10-11 de diciembre de 2026)

Con los volcados privados del director, montados sólo lectura, y la carpeta de salida **fuera** del repositorio. Registros en `artifacts/S7-09-20261210/tool/logs/` (privados). Árbol: serie `0001`–`0175` sin `0111` (151 parches, `27bb0fd`).

**Construcción limpia** (volúmenes `mh4g-build-*` vacíos, imagen ya construida; máquina de 32 hilos, 16 GB para Docker, 10 trabajos de compilación): **12 min 21 s** de reloj.

| Paso | Tiempo |
|---|---|
| fuentes (4 árboles comprobados, parche `0004`) | 37 s |
| NXVK (`make driver`) | 103 s |
| entradas, integridad (`verify_ncch.py`) y versión | 66 s |
| carpeta del juego (`prepare_game.py`) | 33 s |
| C del juego (traductor + `0004`) | 91 s |
| árbol del runtime (`prepare`, 151 parches) | 2 s |
| biblioteca de código (209 objetos, `code-switch g1rt`, con la tabla de PICA) | 260 s |
| NRO (`runner-nro view`) | 131 s |
| manifiesto (hashes de 2,8 GB) | 16 s |

Otra corrida limpia anterior (con el revisor de Git y la fecha sin fijar, ver abajo) tardó 12 min 47 s. Con todo en caché y sólo el NRO por rehacer: 2 min 17 s. La imagen (`docker build`) no entra: descargas de ~5,7 GB, media hora larga con nuestra conexión (unos 15 min sólo el *fetch* de NXVK del Dockerfile).

**Disco** (medido al final): imagen 5,7 GB; volúmenes `work` 2,05 GB, `nxvk` 1,17 GB, `gen` 323 MB, `code` 332 MB, `src` 75 MB (3,95 GB; `docker system df` sube de 52,35 a 56,44 GB); salida 2,78 GB (el NRO pesa 142 MB). Total ~**12,5 GB**; el pico de la salida es ~2,8 GB porque `prepare_game.py` extrae el RomFS en su propia carpeta y lo mueve. Se sigue recomendando pedir 20 GB.

**El C del juego es idéntico byte a byte** al del volumen `mh4g-g04` (`/s1/new/src`): `diff -rq` sin diferencias en los **209 archivos** (337 524 378 bytes), con Python 3.11.2 de la imagen de la herramienta (la de S1 usó 3.13.5). Los 209 objetos y `libcode.a` (171 153 262 B, con la tabla de PICA) también salen iguales a los de `mh4g-s609a`. La carpeta `game/` es idéntica a la de S6-09 (los cinco archivos con los mismos hashes).

**NXVK reproducible.** `libnvk.a` da el mismo SHA-256 que el de G03 (`684b8d8d…2e19`; es un archivo delgado). Dos construcciones independientes de NXVK en volúmenes distintos dan **918 `.o`/`.a` idénticos**. Hizo falta fijar `SOURCE_DATE_EPOCH` a la fecha del *commit*: Mesa usa `__DATE__`/`__TIME__`.

**El NRO frente al del orquestador** (`artifacts/S7-09-20261210/view/`, mismo árbol): mismo tamaño (141 916 357 B), `.text`, `.data`, `.got` y la lista de 71 152 símbolos **iguales**; **no son idénticos byte a byte** por dos razones, ambas fuera del código:
1. el *build-id* (20 bytes, dos copias) y 16 bytes de una cadena `__DATE__ __TIME__` de un objeto de NXVK: la nuestra lleva la fecha del *commit* de NXVK (13 de noviembre, 01:06:40 UTC) y la del orquestador la hora a la que se construyó su NXVK (20 de noviembre). Eso son **47 bytes** distintos de 141,9 millones;
2. con la fecha igual, el resto es igual: **la construcción es reproducible entre corridas de la herramienta** (la comprobación de los 918 objetos de NXVK, y el NRO que sale es el mismo mientras no cambien las fuentes). Un hallazgo del camino: sin `GIT_DIR` apuntando a la nada, el programa se construía con la cadena `567bf30e2d-dirty` (el `git describe` de un commit local con fecha y autor) y daba un NRO distinto en cada corrida (46 308 bytes de diferencia); la herramienta lo evita y el programa dice «unknown», como el del orquestador.

**Rechazos** (entradas sintéticas, nunca un volcado de otra región): un archivo de cartucho como actualización, un `.3ds` cifrado, y un `.cia` vacío (la integridad falla, sin bandera): cada uno sale con estado 2 y mensaje en inglés y español, antes de compilar nada. La versión equivocada (USA v1.3.0, base EUR v1.0.0, hashes desconocidos) se prueba con los SHA-1 públicos en las pruebas unitarias y en el subcomando `check-version` dentro de la imagen.

**Arranque desde una carpeta de usuario vacía** (sección 2): en la PC, con el *runner* y la biblioteca de G1 (determinista), el juego de la herramienta y `--user` **vacío**: salida 0, 1700 cuadros, la escena `0x00e64d5c` en los cuadros 1450 y 1700 **igual** que con el `userbase` de S6-09 (mismo tiempo, mismo cuadro). El runtime hizo solo la configuración (`new user folder: config savegame made`), el `extdata` de las monedas y las carpetas del guardado y del *extdata* del juego. Un único error de registro («`gamecoin.dat` already exists») sale igual con el `userbase`. **No hace falta el parche `0176`.** Qué no prueba: nada se ejecutó en la consola (modo tiempo real, el NRO con la carpeta vacía), ni se pasó del título.

**Sin verificar:** Docker Desktop de macOS/Linux, y una máquina de 8 núcleos (nuestras cifras son de 32 hilos).

## 11. El segundo comando: `hdpack` (paquetes de texturas)

En Windows lo hace la ventana de `mh4g-genesis.exe`, sin Docker, desde la 0.2.0 ([instalador-windows.md §10](instalador-windows.md)). Lo que sigue es el camino de Docker.

**Por qué.** La consola no lee bien un paquete de PNG sueltos: el *renderer* lee **un archivo `.hdpk`** hecho en la PC por `mh4n_hdpack` (BC7 con *mipmaps*, índice por hash; parches `0086`, `0087`, `0090` y `0091`, [su fila en el README de los parches](../../runtime/switch_native/patches-mh4n/README.md)). **Los PNG sueltos también se leen** (`gpu/native/hd_textures.cpp:100`, `DecodePng` con lodepng, y el cargador de `:252`, y el archivo se lee antes, `:447-449`), pero se decodifican en la CPU de la consola a RGBA8 sin *mipmaps*; el paquete de la comunidad es casi todo 4× la textura del juego (4,47 Gpx en 31 141 texturas) y a tamaño completo en BC7 con *mips* pasa de 5,6 GB, así que se convierte una vez en la PC (motivo de `0086` y `0087`). **Ningún paquete viene con el proyecto**; cada jugador convierte el suyo.

**El comando.** `mh4g-build.sh hdpack --pack <carpeta> --out <carpeta> [--name N] [--exclude-dir NOMBRE ...]`. Compila `mh4n_hdpack` en la imagen desde el **mismo árbol fijado** (`cd1b36ed` + los 152 parches, en el volumen `mh4g-build-work`, destino `mh4n_hdpack_tool`) y lo corre con el paquete montado **sólo lectura**. Escribe `<salida>/sd/switch/mh4g/native/hdpack/<nombre>.hdpk`. Los ajustes son los del archivo del proyecto (E145, `0086`/`0090`): `--scale half --max-size 2048 --verify`, calidad BC7 `normal` (la de siempre) y los `--exclude-dir` que pida el jugador. Sin ellos la herramienta no excluye nada: la carpeta de iconos de Xbox que quitó el director es una elección suya sobre su paquete. El núcleo (`mh4g_build/hdpack.py`) valida la carpeta (que existe, que tiene PNG/DDS/KTX2), el nombre y las exclusiones; 15 pruebas con paquetes sintéticos, vistas fallar antes (`red-hdpack.txt`). La salida se niega a caer dentro del repositorio como en el otro comando.

**Verificación (PC, 11 de diciembre).** Con el paquete de la comunidad del que salió el archivo del director (31 433 PNG, montado sólo lectura) y `--name mh4u-hd-half-nx --exclude-dir "Xbox buttons upscaled"`: 6 min 52 s en total (75 s de compilar la herramienta; 263 s de codificar BC7 en 32 hilos). El resultado es de **1 507 247 184 bytes, 31 142 entradas** y el mismo desplazamiento del índice que `artifacts/hdpack/mh4u-hd-half-nx.hdpk`; **las 31 142 entradas del índice son iguales** (hash, tamaño, ancho y alto, CRC-32 del blob, formato y niveles de *mip*), es decir, el contenido de cada textura es idéntico. **No es idéntico byte a byte:** los blobs van en el orden en que terminan de convertirse (lo dice `archive.h`: «in the order they were converted»), y con varios hilos ese orden cambia; difieren los desplazamientos de 21 348 entradas y, con ellos, la mayoría de los bytes del archivo.

## 12. S7-09d: GCC 16.1 y el ícono del NRO (11 de diciembre de 2026)

**Un solo compilador.** El director decidió que todo se construya con devkitA64 r30 (GCC 16.1.0, binutils 2.46.0, newlib 4.6.0, libnx 4.12.0), las versiones del instalador de Windows. **No hay imagen de devkitPro con GCC 16.1** (la última de Docker Hub, `20260219`, es r29.2): el `Dockerfile` parte de la misma base fijada por *digest* (`devkitpro/devkita64@sha256:1fc388c3…`) y corre `dkp-pacman -Syu devkitA64 devkita64-gcc devkita64-binutils`, y **comprueba** que quedan `devkitA64 r30-1`, `devkita64-gcc 16.1.0-1`, `devkita64-binutils 2.46.0-1` y `libnx 4.12.0-1` (`/opt/toolchain-versions.txt`); si devkitPro cambia sus paquetes, la construcción falla en vez de cambiar el compilador sin aviso. Imagen `mh4g-build:s7-09d`. El *fetch* de NXVK del `Dockerfile` ahora es dispersa y sin *blobs* (`--filter=blob:none`, sólo `cross-include`): minutos en vez de ~15.

**Resultado con GCC 16.1** (volúmenes vacíos, 10 trabajos, esta PC de 32 hilos): construcción completa **12 min 34 s** (NXVK 100 s, C 91 s, código del juego 273 s, NRO 135 s). **Avisos: 0 en el *runtime* y el NRO** (con GCC 15.2 eran 0) y los mismos **8 de NXVK** que con 15.2 (blake3, `u_debug`, `nir_lower_calls_to_builtins`, `mme_tu104_sim`, `nvk_instance`; ninguno nuevo; `logs/warnings16.txt`). NRO de 142 616 773 bytes. `libnvk.a` (delgada) cambia de SHA-256, como es de esperar.

**El ícono de hbmenu es el del propio juego.** `mh4g_build/icon.py`: del SMDH de `game/icon.bin` se toma el ícono grande (48×48, RGB565, en *tiles* de 8×8 con orden de Morton), se amplía a 256×256 con Lanczos (Pillow 13.0.0, fijado en el `Dockerfile` y en el `.exe`) y se guarda como JPEG de línea base; `elf2nro --icon` lo pone en el NRO y el NACP queda igual. Se hace en la PC del jugador y no se distribuye ni se guarda en el repositorio; sin `icon.bin` o si no es un SMDH, queda el ícono genérico y se avisa. 9 pruebas con un SMDH sintético, vistas fallar antes (`red-icon.txt`). Con la misma entrada el Docker y el `.exe` dan el **mismo JPEG** (el segmento de recursos del NRO es idéntico byte a byte).

