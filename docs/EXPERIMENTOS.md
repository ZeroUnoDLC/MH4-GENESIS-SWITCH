# Registro de experimentos

## Línea base entregada al sprint 1

| ID | Entrada y entorno | Resultado observado | Qué queda por validar |
|---|---|---|---|
| E01 | Sonda propia de C11 en Windows x64, CMake 3.31.6, Ninja 1.11.1 y Zig 0.14.1. Build Release. | CTest 1/1. La sonda informó 14 comprobaciones y cero fallos. SHA-256 del ejecutable local: `6068a95c68e5aa600e140d015fe81e7cd8ca9f48cc28c87e512a0dc2a6d432d4`. | Repetición en NRO portátil y dock. |
| E02 | Dos funciones originales de suma ARM y Thumb, emisor MH4UltimateDC `68251476`, RHost/RCtx y tabla de upstream, compilador host Zig. | `recomp_probe PASS arm=42 thumb=45 fallback=0`. El C generado enlazó con el despacho real y ambas funciones retornaron al PC esperado. | Código AArch64 en Horizon, SVC, fibras y juego completo. |
| E03 | pytest sobre `test_build_function_table.py`, `test_codebin2elf.py` y `test_compare_svc_traces.py` del mismo upstream. Python 3.13.9. | 10 pruebas aprobadas. La ejecución usó un directorio temporal propio para pytest. | Runner diferencial de Azahar y programa multihilo de G04. |
| E04 | Intervalos sintéticos 20, 40 y 60 ms en `tools/frame_times.py`. | Media 25 FPS, p95 60 ms y un intervalo mayor de 50 ms. | Captura de una escena real en Switch 1. |

Los [comandos reproducibles](integration/arranque.md) usan un checkout dentro de `upstream/`. La investigación anterior utilizó copias temporales fuera del proyecto. La revisión automática interrumpió un intento adicional de clonación en la carpeta por límite de uso. El checkout temporal permitió completar E02 y E03. El toolchain host de E01 (CMake, Ninja y Zig instalados como paquetes pip) estaba en `%TEMP%\mh4genesis-probe-tools`. El 20 de noviembre se copió sin cambios a `.local/tools/` y se comprobaron sus versiones. El motor Docker y el empaquetado del NRO se verificaron en E05. La prueba física sigue pendiente.

## Sprint 1

| ID | Entrada y entorno | Resultado observado | Qué queda por validar |
|---|---|---|---|
| E05 · G02a | 2026-11-20, agente de build. Fuentes `21e5e28cb34e131234af04c99e7cb5b5e62a7f64`. Compilación cruzada en el contenedor `devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282` (imagen del 2026-02-19) sobre Docker Desktop 29.8.2 en Windows. devkitA64 r29.2 con GCC 15.2.0, binutils 2.45.1 y newlib 4.6.0.20260123. libnx 4.12.0, switch-tools 1.13.1, switch-cmake 1.5.2, CMake 3.31.6 y Ninja 1.11.1. Release. | Enlace limpio sin avisos con `-Wall -Wextra -Wpedantic`. `build/switch/abi_probe.nro` mide 215 237 bytes, con SHA-256 `bfccc8917495f343e6306dff6d99eca15fc01621fab4ff2c052f6052660d7bf9` y magic `NRO0`. ELF64 AArch64 PIE: text 166 415, data 14 952, bss 19 424. Un build limpio en la misma ruta da bytes idénticos. En otra ruta difieren 40 bytes, que corresponden al build-id GNU (cabecera NRO `0x40–0x53` y `.note.gnu.build-id`), porque DWARF incluye el directorio de build. | G02b: ejecución física en portátil y dock con este hash. Opcional: `-ffile-prefix-map` para que el hash no dependa de la ruta. |
| E06 · G02b portátil | 2026-11-20, director y agente. **Hardware.** NRO de E05, SHA-256 `bfccc891…0d7bf9`, comprobado antes del envío. Switch 1 OLED en modo portátil, firmware 20.5.0, Atmosphère 1.9.5 y bloqueo de servidores de Nintendo en la consola. hbmenu 3.6.0 con nx-hbloader 2.4.4, abierto desde el Álbum (applet). Lanzado desde hbmenu (netloader, tecla Y) con `nxlink` de switch-tools 1.13.1 (devkitPro nativo en Windows). La conexión pasó por el hotspot móvil de Windows, porque el router doméstico aísla los clientes Wi-Fi ([diagnóstico](troubleshooting/nxlink-aislamiento-wifi.md)). | nxlink envió los 215 237 bytes (85 962 comprimidos) y terminó con código 0. En pantalla apareció `{"probe":"guest-abi-v1","checks":14,"failures":0}`, la misma línea que en Windows (E01). **+** volvió a hbmenu. Después hbmenu muestra la lista normal: el netloader no se reactiva solo y hay que pulsar Y antes de cada lanzamiento. | Dock diferido por decisión del director hasta la primera prueba gráfica o de rendimiento. La sonda sólo ejercita CPU y memoria, y el perfil de CPU documentado es el mismo en ambos modos. El modo aplicación (título abierto con R) queda para G07 y la prueba de Dekopon. |
| E07 · G02c | 2026-11-20, agente y director. **Hardware**: la misma consola de E06, en portátil, conectada por el hotspot. Fuentes del commit de esta entrada; `app/main.c` no cambió después del build. Contenedor de E05. Primer intento, NRO `6eb38620…8a13`: modo nxlink con `fflush`, `close(sock)` y `socketExit()`. Arreglo, NRO `5c3a3d83…714b`: 223 429 bytes, sin avisos. | **Primer intento.** El JSON 14/0 llegó al PC, pero al salir Atmosphère mostró el fatal 2168-0002 (DataAbort). Se reprodujo dos veces. El crash report tiene como Module Id el mismo build-id del ELF (`2ace3842…`). El PC quedó en `_close_r` (`ldr x3, [x2, #24]` con x2 = 0), al que se llega desde `exit()` → `_fwalk_sglue` → `_fclose_r`. `socketExit()` llama a `RemoveDevice`. Stdout y stderr seguían duplicados sobre el socket, y su último cierre buscó un devoptab nulo ([incidencia](troubleshooting/nxlink-stdio-fatal-2168-0002.md)). **Arreglo.** Se duplican stdout y stderr antes de `nxlinkStdio()` y se restauran antes de cerrar el socket. Resultado: JSON 14/0 en el PC y vuelta automática a hbmenu sin error. El lanzamiento manual sigue mostrando la pantalla y esperando +. | El CTest de host no se repitió después del cambio, porque el código nuevo está bajo `__SWITCH__`. Queda pendiente junto con la repetición de G01 con `.local/tools`. |
| E08 · G01 repetida | 2026-11-20, agente. **PC** Windows. Fuentes `9cc36c7` más `.gitattributes`. Toolchain de `.local/tools`: CMake 3.31.6, Ninja 1.11.1 y Zig 0.14.1 (Clang 19.1.7), con `-DCMAKE_C_COMPILER="<zig.exe>;cc"`. Checkout `upstream/MH4UltimateDC` en `68251476c441ef0c716967b8345f1b89988dc3c8` (clon superficial de v0.1.7). `.venv` con Python 3.13.9, pyelftools 0.32, pytest 8.4.2, unicorn 2.1.4 y capstone 5.0.6. | E01: build limpio sin avisos, CTest 1/1 y `{"probe":"guest-abi-v1","checks":14,"failures":0}`. El hash del `.exe` (`aa3cd5d7…9f64`) difiere del de E01; `main.c` cambió en G02c y no se investigó más, porque la salida es idéntica. Esta ejecución cubre el CTest pendiente de E07. E02: `recomp_probe PASS arm=42 thumb=45 fallback=0`. E03: 10 pruebas aprobadas. | Ninguno para G01. La copia de `%TEMP%` ya no es necesaria. |
| E09 · G05 | 2026-11-20, agente y director. **PC y hardware.** Fuentes del commit de esta entrada, sin cambios después de los builds. El código lo emitió `tools/recomp_probe.py --emit-only --out build/recomp/fixture` con MH4UltimateDC `68251476`: 2 funciones, 4 instrucciones y 0 trampas. El target `recomp_fixture` enlaza estáticamente el C emitido con `rc_dll.c` de upstream, usando `RC_PAGED` y `RC_CALL_COUNTS`, gnu11 y los flags de upstream ([detalle](recompilation/fixture-estatico.md)). PC con el toolchain de E08. Switch con el contenedor de E05: NRO `f2d9f12f…fbc7` (227 525 bytes), en la consola de E06 conectada por el hotspot. | Ningún build dio avisos. La salida es idéntica en PC (CTest 2/2) y en Switch con `nxlink -s`: entradas `0x00100000` (arm) y `0x00100008` (thumb), y `{"probe":"recomp-fixture-v1","functions":2,"arm":42,"thumb":45,"dispatched":{"arm":1,"thumb":1},"fallback":0,"deliberate_miss":1,"checks":10,"failures":0}`. Un host con versión de ABI 5 es rechazado. En el ELF, `f_00100000` contiene `add w2, w2, #0x7`: la instrucción ARM original como AArch64 nativo. La consola vuelve sola a hbmenu. Lanzado a mano, muestra la misma salida y sale con +. **Regresión:** la sonda ABI, ahora con el runner compartido `app/platform.c` (NRO `ebcceaf8…dca6`), da 14/0 en Switch y vuelve sola sin error. | G06: SVC, dos fibras y memoria paginada; el fixture no ejercita ninguno de los tres. La tabla de despacho de `rc_dll.c` reserva 2 MiB de BSS fijos, que entran en el presupuesto de G07. |
| E10 · G04 | 2026-11-20, agente. **PC**, en un contenedor Linux con la imagen que usa el CI de upstream: `opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd` (Debian 13, clang, lld y LLVM 19.1.7, CMake 3.31.6, Ninja 1.12.1, Python 3.13.5). MH4UltimateDC `68251476`, Azahar `5f3306d1` con `port/azahar/azahar.patch`. Los submódulos están en `artifacts/G04-20261120/sources.txt`. Es el build sin interfaz de arranque.md §3, hecho en un volumen Docker con `tools/g04_runner.sh`. Las herramientas LLVM de `/usr/lib/llvm-19/bin` se añadieron al PATH y se instaló `python3-venv` 3.13.5-1. | `mh4u_runner` compiló sin avisos en 148 s (1503 pasos, 8 procesos), con SHA-256 `c80ef911…378c`. `test_port.py`: 74 aprobadas y 1 omitida en 28 s. Entre las aprobadas están `test_recompiled_backend_matches_jit`, `test_interpreter_fallback_matches_jit` (las funciones retiradas se interpretan y la salida no cambia), `test_svc_traces_match_jit_per_thread`, `test_call_counts` y `test_runners_in_lockstep`. En una ejecución manual, `svc_test` dio 15 líneas idénticas con `--cpu jit` y `--cpu recomp` (SHA-256 `e8b7c47b…d7f5`): de `svc_test: start` a `svc_test: done`, con CRC32, mezcla Thumb, despacho indirecto, VFP (`dot4` y `vec_madd`), tres hilos `worker`, `counter 00000078` (LDREX/STREX) y `locked_sum 00049f36` (mutex del kernel). | `test_game_boot_matches_jit` queda omitida porque necesita el volcado privado del director (`MH4U_GAME`, `MH4U_GAME_CODE`). G06 espera a G03. |
| E11 · G03 compilación | 2026-11-20, agente. **Compilación cruzada.** Dekopon `dfba28f5`, con 53 submódulos listados en `artifacts/G03-20261120/sources.txt`. `git ls-tree` confirma que no tiene gitlink para `externals/nxvk`. NXVK rama `switch` en `a5841f80`, como checkout independiente. La imagen de NXVK se construyó desde su `switch/docker` con el `FROM` fijado al digest de E05 (`mh4g-nxvk:a5841f80`, id `8ab68317…`): Rust nightly 1.98 (2026-07-01), meson 1.12.1, bindgen 0.73.2, cbindgen 0.29.4, devkitA64 r29.2 y libnx 4.12.0. Dekopon se compiló en el contenedor de E05 con `-DENABLE_LSFG=OFF`, sobre Vulkan/NXVK, usando `tools/g03_dekopon.sh` ([receta](platform/dekopon-nxvk.md)). | Driver NXVK: 1230 pasos en 97 s. `libnvk.a` da `684b8d8d…2e19` y están las 18 bibliotecas que exige Dekopon. Dekopon: 1783 pasos en 376 s, sin avisos del compilador. El mapa de enlace (`citra_switch.map.gz`) contiene las bibliotecas de NXVK. El NRO incrusta la hora del build (`scm_rev`). Con `SOURCE_DATE_EPOCH` igual a la fecha del commit, dos configuraciones producen el mismo `dekopon.nro`: 37 046 316 bytes, `3ae817b78535bbe12c29f31ba09cb9e183385b22ea354ff068445d427e77d442` (ELF `3671a6e0…8e69`). El primer intento del driver falló porque los scripts de NXVK fijan `/work` como raíz. | Falta la prueba física con la copia del director ([ficha](testing/g03-control-dekopon.md)). |
| E12 · G03 física (bloqueada) | 2026-11-20, director y agente. **Hardware**: la consola de E06 con el NRO `3ae817b7…`. Volcado propio del director en `.3ds`; ni su nombre ni su hash se registran en Git. Cabecera leída con `tools/rom_info.py`, cubierto por 5 pruebas sintéticas en `tests/test_rom_info.py`. | Dekopon arranca y muestra la biblioteca, pero el juego no aparece. El aviso «USB storage disconnected» lo emite `HandleUsbStorageChange` cuando no hay volúmenes USB, y no tiene relación con el fallo. Cabecera: NCSD, Title ID `0004000000126100` (EUR), `CTR-P-BFGP`, 2 766 950 400 bytes, completo y **cifrado**. Dekopon descarta en silencio los NCCH cifrados: `TryLoad` → `IsExecutable` → `NCCHContainer::Load` → `ErrorEncrypted`. | Descifrar el volcado en la consola de origen, o aplazar la parte física. La referencia de upstream para EUR es v1.1.0, que se instala como actualización aparte. |

Comando de E05, desde la raíz en Git Bash. `MSYS_NO_PATHCONV` evita que Git Bash reescriba `/src`. En la imagen, el gestor de paquetes se llama `dkp-pacman`. Artefactos y manifiesto (`dkp-pacman -Q`, log y hashes) en `artifacts/G02a-20261120/`.

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src" -w /src \
  devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282 \
  bash -lc 'cmake -S . -B build/switch -G Ninja -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release && cmake --build build/switch --target abi_probe_nro'
sha256sum build/switch/abi_probe.nro
```

Comandos de E08, desde la raíz en Git Bash:

```bash
W=$(pwd -W); T="$W/.local/tools"; export ZIG_GLOBAL_CACHE_DIR="$W/.local/zig-cache"
"$T/cmake/data/bin/cmake.exe" -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_MAKE_PROGRAM="$T/bin/ninja.exe" "-DCMAKE_C_COMPILER=$T/ziglang/zig.exe;cc"
"$T/cmake/data/bin/cmake.exe" --build build/host
"$T/cmake/data/bin/ctest.exe" --test-dir build/host --output-on-failure
.venv/Scripts/python.exe tools/recomp_probe.py upstream/MH4UltimateDC --cc "$T/ziglang/zig.exe"
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=build/pytest-tmp \
  upstream/MH4UltimateDC/tests/test_build_function_table.py \
  upstream/MH4UltimateDC/tests/test_codebin2elf.py \
  upstream/MH4UltimateDC/tests/test_compare_svc_traces.py
```

Comandos de E09, desde la raíz. Usan el entorno de E08 y la imagen de E05:

```bash
.venv/Scripts/python.exe tools/recomp_probe.py upstream/MH4UltimateDC --emit-only --out build/recomp/fixture
# PC: los comandos de E08, añadiendo -DMH4G_RECOMP_OUT=build/recomp/fixture al configurar.
# CTest ejecuta synthetic_guest_abi y recomp_fixture.
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src" -w /src \
  devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282 \
  bash -lc 'cmake -S . -B build/switch -G Ninja -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release -DMH4G_RECOMP_OUT=build/recomp/fixture && cmake --build build/switch --target abi_probe_nro recomp_fixture_nro'
nxlink -a <IP> -s build/switch/recomp_fixture.nro
```

Comandos de E10, desde la raíz en Git Bash. Las fuentes y el build quedan en el volumen `mh4g-g04`, y los registros en `artifacts/G04-20261120/`:

```bash
IMG=opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd
W=$(pwd -W); docker volume create mh4g-g04
for stage in fetch build test; do
  MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-g04:/work -v "$W/tools:/tools:ro" \
    -v "$W/artifacts/G04-20261120:/out" "$IMG" bash /tools/g04_runner.sh "$stage"
done
```

## Formato de la próxima entrada

Indicar tarea, fecha, responsable, SHA de las fuentes, build/configuración, aparato o entorno, comando exacto, entrada, salida esperada, salida observada, ubicación de los artefactos privados y siguiente decisión. Para un fallo de hardware registrar también el último evento, la posibilidad de repetirlo y el hash del NRO que recibió el operador.
