# `native` para Horizon: receta de compilación

Tarea S6-07 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md): los módulos sin imagen de MH4UltimateDC `native` (`4115c4e`) compilados como bibliotecas estáticas con devkitA64. **Compilación cruzada en la PC: no se ejecutó nada en la consola.** Todo lo hace `tools/s6_native.sh`; los cambios a upstream son los parches de `runtime/switch_native/patches/` (ver su [README](../../runtime/switch_native/README.md)). Las rutas `native/…` y `port/…` son del árbol de upstream.

## Comandos

Los de [`runtime/switch_native/README.md`](../../runtime/switch_native/README.md): `prepare` (el árbol y los parches en el volumen `mh4g-s6`), `switch-modules` (CMake con `Switch.cmake`, Release, `MH4N_APP=OFF`, sin pruebas ni `-Werror`, y `ninja` sobre los módulos) y `link-check`. La imagen es `mh4g-nxvk:a5841f80`: devkitA64 r29.2, GCC 15.2.0, libnx 4.12.0, CMake 3.31.6, sin red.

## Qué se compila

52 bibliotecas: `fmt`, `common`, `memory`, `cpu`, `loader`, `kernel`, `ipc`, `runtime`, `platform`, `perf`, `layeredfs`, `code_patch`, `audio`, `dsp_hle`, `audio_out`, `input_live`, `input_script`, `applets`, `gpu_gx`, `gpu_null`, `ir_device` y los 22 `services_*` (los que registra el runtime), más como extra `cpu_interp`, `dsp_replay`, `ipc_replay`, `shots`, `screen_layout`, `display_mem`, `gpu_capture` y `gpu_pica`.

No se compilan: `native/app` (SDL3, ImGui), el *renderer* (`gpu/backend/*`, `fragment`, `shader`, `texture`, `queue`, `native`, `present`, `swapchain`: necesitan plume y glslang), `vkprobe` (S6-10), las pruebas y los programas de `native/runner` y `native/tools` (se configuran, no se construyen). `runtime` no depende de ningún módulo de GPU: `gpu_null` sólo necesita `gpu_gx`.

`link-check` enlaza las 52 con todos los objetos (`--whole-archive`) y las especificaciones del NRO (`switch.specs`): sin símbolos sin definir. Los tamaños de los `.a` incluyen información de depuración (`-g` lo pone el toolchain): 219 MB en total, no es lo que pesará el NRO.

## Los parches

| Parche | Qué hace |
|---|---|
| `0001-cmake-horizon-platform` | Rama `NintendoSwitch` de `native/CMakeLists.txt`: define `MH4N_SWITCH`, `_GNU_SOURCE` y la función de enlace `WHOLE_ARCHIVE`. |
| `0002-cpu-fiber-horizon` | `port/src/fiber.cpp` con la rutina AArch64 de Android y pilas de `aligned_alloc` con página de guarda (portado de `0002-mh4u-port-switch` del híbrido); `cpu/CMakeLists.txt` compila `fiber_arm64.S`. |
| `0003-cpu-code-library-no-dlopen` | `code_library.cpp` compila sin `dlfcn.h`: `OpenLibrary` se niega con un error. El enlace estático del código es S6-08. |
| `0004-memory-host-horizon` | `memory/host_horizon.cpp`, la capa del anfitrión de `host.h` para Horizon (ver abajo). |
| `0005-fs-positioned-io-horizon` | `services/fs/positioned_io.h`: `pread`/`pwrite` emulados con `lseek` bajo un cerrojo, porque libnx no los define. |

**Memoria (`0004`), qué es real y qué no.** `PageSize` (4 KiB) y `Reserve`/`Release` son reales: `virtmemFindAslr` + `virtmemAddReservation` (y `virtmemRemoveReservation` al soltar), con un rango de 4 GiB + 64 KiB que libnx no usará; no hay nada mapeado dentro. **`Commit` y `Decommit` no están implementados: devuelven `false`** (`GuestMemory` informa del fallo). Necesitan la arena `AliasCodeData` de [native en Horizon](../research/native-en-horizon.md) (S6-06 la mide, S6-09 la escribe). No se usa `svcMapPhysicalMemory` (falla en modo aplicación, E15). `InstallFaultHandler` e `InstallThreadFaultStack` no hacen nada; el gancho de excepciones de Horizon es de S6-09. `fault.cpp` se queda en el módulo (sólo usa `write`, `_exit` y atómicos, y guarda la tabla de reservas).

## Hallazgos

| Hallazgo | Consecuencia y manejo |
|---|---|
| `upstream/MH4UltimateDC-native` es un *worktree*: su `.git` apunta a una ruta de Windows. | El contenedor no puede `git clone` del montaje. El anfitrión exporta el commit con `git archive` y `prepare` lo lee por la entrada estándar; comprueba el id del commit del tar (`git get-tar-commit-id`) y hace un commit base `s6-base` para que los parches se generen con `git diff`. |
| `git archive` de Git para Windows aplica `core.autocrlf=true`: el tar sale con CRLF. | Con CRLF, cualquier edición reescribe el fichero entero y los parches no son revisables. Se exporta con `-c core.autocrlf=false -c core.eol=lf`; `prepare` es el único camino al árbol. |
| `native/CMakeLists.txt:16-17` define la función de enlace `WHOLE_ARCHIVE` sólo para MinGW; `:115` la usa en cada módulo. CMake no la conoce para la plataforma `NintendoSwitch`. | Falla la generación ("Feature 'WHOLE_ARCHIVE' … is not supported for the 'CXX' link language") en cada módulo y cada programa. `0001` la define con `--push-state,--whole-archive … --pop-state` (el `ld` de GNU, como en Linux). |
| `strnlen` (`loader/exheader.cpp:95`, `services/err/err_f.cpp:220`, `services/soc/soc_u.cpp:417`) y `putc_unlocked` (`third_party/fmt/include/fmt/format-inl.h:1576`) no están declarados. El proyecto compila con `-std=c++20` (sin extensiones). | Newlib los esconde sin `_GNU_SOURCE`; g++ lo define por sí solo en Linux y macOS, no con el newlib de bare-metal. `0001` añade `-D_GNU_SOURCE` en la rama de la Switch. Con eso también compilan `pread`, `pwrite`, `O_DIRECTORY` y `fsync`. |
| `native/CMakeLists.txt:26` pide `-fPIC` (CMake lo traduce bien), pero el `ld` de `switch.specs` usa `-pie -z text`. | Sin `-fPIE` también en el **enlace**, GCC elige el multilib no-PIC de libstdc++ y newlib, y `ld` se detiene con "read-only segment has dynamic relocations". `link-check` enlaza con `-fPIE`; el anfitrión de S6-09 debe hacer lo mismo. No hace falta tocar el CMake de upstream. |
| `port/src/fiber.cpp:18` y `native/src/memory/host_posix.cpp:6` incluyen `<sys/mman.h>`, que Horizon no tiene. | Las fibras: `0002`. La memoria: `host_posix.cpp` se sustituye por `host_horizon.cpp` (`0004`). |
| `native/src/cpu/CMakeLists.txt:3-10` compila `port/src/fiber.cpp` pero no `port/src/fiber_arm64.S`, que la rama de Android necesita (`fiber.cpp:74`). Sin él, `mh4u_fiber_switch` queda sin definir. | `0002` hace `enable_language(ASM)` y lo añade en `MH4N_SWITCH`. El `.S` es el mismo que ya usa el híbrido. |
| El hunk de `fiber.cpp` de nuestro `0002-mh4u-port-switch` (híbrido, base `68251476`) no aplica sobre este `fiber.cpp` (`git apply --check`). | Se reescribió a mano con las mismas decisiones (página de guarda con `svcSetMemoryPermission`, E15; `aligned_alloc`; se devuelve a `Perm_Rw` antes de `free`). Se quitó el `printf` de diagnóstico del híbrido: sólo avisa si la guarda falla. |
| `native/src/cpu/code_library.cpp:16` incluye `<dlfcn.h>`; el cargador del código del juego es `dlopen` (`:82-96`). | `0003` compila sin él: `OpenLibrary` devuelve el error "no dlopen on Horizon" y `ResolvePath` (sólo la usa `dlopen`) se omite para no dar `-Wunused-function`. El código se enlazará estático (S6-08), como hace el híbrido con `InitStaticCode`. Hasta entonces `CodeLibrary::Load` falla en la consola. |
| **`pread` y `pwrite` compilan pero no enlazan.** Newlib los declara con `_GNU_SOURCE`; libnx no los define. `host_files.cpp:672,697` y `positioned_file.cpp:140`. | Sólo lo mostró `link-check`: "undefined reference to `pread'" y `pwrite'. `0005` los envuelve en `PosixPread`/`PosixPwrite`: en Horizon, `lseek` + `read`/`write` bajo **un único cerrojo del proceso**. Es correcto para estos llamadores (nunca usan el desplazamiento compartido del descriptor) pero serializa toda la E/S posicionada, incluidos los 2 hilos de `services/fs/io.cpp:23`. La emulación de Dekopon (`common/file_util.cpp:1482-1523`) no tiene cerrojo y no es segura entre hilos. `TODO(S6-09)`: un descriptor por hilo o por petición. |
| `SyncDirectory` (`host_files.cpp:443`) abre la carpeta con `O_DIRECTORY` y hace `fsync`. | Compila y enlaza. Si `open` falla en `sdmc:/` simplemente no sincroniza (el código ignora `fd < 0`). Qué hace de verdad con FAT queda por probar en S6-09; igual `std::filesystem` (compila con libstdc++ 15) y el límite de 4 GiB de FAT32. |
| `getenv` (`kernel/scheduler.cpp:40`), `std::filesystem`, `std::thread`, `thread_local` y `clock_gettime` no necesitaron cambios. `runtime/timer_resolution.cpp` (`timeBeginPeriod`, `:45`) es sólo de Windows. | Nada que parchear para compilar. **Pendiente en la consola:** pila por defecto de `std::thread`, granularidad de `svcSleepThread`, y qué `clock_gettime` da libnx. |
| `cpu`, `cpu_interp` y `kernel` configuran pasos de prueba que necesitan `clang`, `ld.lld` y Unicorn (no hay en la imagen). | CMake los omite con un mensaje y no importa: se construyen los módulos por nombre, no `ALL`. `cpu_interp` genera sus manejadores en C con `python3` de la imagen (de ahí la salida `arm_dp_imm … verified=2000` del build); es el módulo más lento. |
| Los dos rangos de parches tocan los mismos ficheros de `cpu`. | `0013` y `0015` de S6-08 están rebasados sobre `0003` y `0002` (`code_library.cpp:12`, `cpu/CMakeLists.txt:30`). La serie entera aplica en orden, y `prepare` la aplica completa por defecto. Con ella, los 52 módulos compilan sin avisos y `link-check` pasa (revisión del 28 de noviembre). |

## Resultado

Con `prepare` y `switch-modules` desde cero (volumen nuevo): 52 bibliotecas, 0 avisos del compilador con `-Wall -Wextra`, y `link-check` sin referencias sin definir. La segunda ejecución de `prepare` no hace nada y la de `switch-modules` tarda unos 4 s. **Pendiente:** que esos módulos corran (la memoria sin `Commit`, el código sin `dlopen` y el anfitrión son S6-06, S6-08 y S6-09).
