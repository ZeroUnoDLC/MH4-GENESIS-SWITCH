# La base mh4n para Horizon: receta de compilación (S7-01)

Tarea S7-01 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md), opción N2 (el director, 29 de noviembre de 2026): la serie de la etapa 1 ([receta](native-switch-build.md)) rebasada sobre la carpeta `mh4n/` de **4u-native `cd1b36ed`** (khorne-hub, v1.0.2). **Compilación cruzada y pruebas en la PC; no se ejecutó nada en la consola.** Los parches están en [`runtime/switch_native/patches-mh4n/`](../../runtime/switch_native/patches-mh4n/README.md) (con el aviso y la lista de cumplimiento de la sección 7); la serie de la etapa 1 queda intacta en `patches/`.

**S7-09d (11 de diciembre de 2026): el compilador pasa a GCC 16.1.0.** Todo lo de abajo que dice `mh4g-nxvk:a5841f80` se hizo con devkitA64 r29.2 (GCC 15.2.0). Desde S7-09d las construcciones usan la imagen `mh4g-build:s7-09d` (devkitA64 r30, GCC 16.1.0, libnx 4.12.0; ver [dekopon-nxvk.md](dekopon-nxvk.md)) con el mismo `tools/s6_native.sh`, con los volúmenes de la herramienta (`mh4g-build-*`) para el árbol (`/work`), el código (`/code`) y NXVK (`/nxvk`), y `GIT_DIR=/nonexistent` para que la revisión salga «unknown». Script: `artifacts/S7-09-20261210/scripts/nro16.sh`. El NRO privado de la próxima sesión de consola está en `artifacts/S7-09-20261210/view16/`.

## Comandos

`tools/s6_native.sh` con `BASE=mh4n` (por defecto `BASE=native`: la etapa 1, sin cambios, volumen `mh4g-s6`). Se eligió un selector y no un script nuevo porque las etapas (`prepare`, `code-switch`, `runner-nro`, `vkprobe`...) son las mismas; sólo cambian el commit esperado, la carpeta de parches, la etiqueta base y el volumen (`mh4g-s7`: árbol `/work/mh4n-src`, builds `/work/build-mh4n-*`). Desde la raíz, en Git Bash (`W=$(pwd -W)`, `IMG=mh4g-nxvk:a5841f80`):

```bash
docker volume create mh4g-s7
git -C upstream/4u-native -c core.autocrlf=false -c core.eol=lf archive --format=tar cd1b36ed mh4n |
  MSYS_NO_PATHCONV=1 docker run --rm -i -e BASE=mh4n -v mh4g-s7:/work -v "$W/tools:/tools:ro" \
    -v "$W/runtime:/runtime:ro" $IMG bash /tools/s6_native.sh prepare          # el tar de mh4n/ sin el prefijo; comprueba el commit
MSYS_NO_PATHCONV=1 docker run --rm -e BASE=mh4n -e JOBS=14 -v mh4g-s7:/work -v "$W/tools:/tools:ro" -v "$W/runtime:/runtime:ro" \
    $IMG bash /tools/s6_native.sh switch-modules      # también: link-check, renderer-try
# los NRO (el código del juego, del volumen de la etapa 1, de sólo lectura; ver "Código del juego")
A=artifacts/S7-01-20261129/g1; mkdir -p "$A"
MSYS_NO_PATHCONV=1 docker run --rm -e BASE=mh4n -e JOBS=14 -v mh4g-s7:/work -v mh4g-s609a:/code:ro -v "$W/tools:/tools:ro" \
    -v "$W/runtime:/runtime:ro" -v "$W/$A:/out" $IMG bash /tools/s6_native.sh runner-nro g1    # g1 y g1rt
# G1 en la PC (la imagen de azahar-build-environment fijada por hash; el volumen mh4g-s7pc es propio)
PC_STDLIB=libc++ JOBS=14 tools/s7_g1_pc.sh build ; JOBS=14 tools/s7_g1_pc.sh lib ; tools/s7_g1_pc.sh run ; tools/s7_g1_pc.sh compare
```

`prepare` es idempotente (huella de los parches) y vuelve a la base `s7-base` si un parche cambió. Se probó desde cero con `FORCE=1`: el árbol queda igual, fichero a fichero, que la serie aplicada parche a parche en el árbol de trabajo.

## Qué es la base nueva

`mh4n/` de `cd1b36ed` es `native` `4115c4e` más los cambios de khorne-hub ([auditoría](../research/4u-native-fuente.md)). El conjunto sin imagen (los 52 de la etapa 1) sube a **61 módulos + `fmt`**: el árbol de khorne-hub añade `net` (salas y centros; lo pide `platform`) con `enet` (de terceros), `mods`, `cheats` y, por `display_mem`, `gpu_queue`, `gpu_backend_core`, `rhi_plume` y `gpu_backend_plume`. `link-check` los encontró uno a uno (símbolos sin definir de `rooms::`, `hubs::`, `mods::`, `QueueGpu`, `lodepng`). `hdpack_lodepng` (el inflate de `monster_names.cpp`) y `enet` no son módulos de mh4n: el NRO los enlaza enteros junto a los demás.

**Resultado:** `prepare`, `switch-modules` y `link-check`: 62 bibliotecas (`fmt` y 61 módulos), **0 avisos** con `-Wall -Wextra`, enlace sin símbolos sin definir (120 MB de ELF de prueba). La ruta de la etapa 1 sigue igual: `BASE=native` con `prepare` (la huella ya aplicada, sin trabajo), `switch-modules` (0 avisos) y `link-check` (52 módulos) pasan en `mh4g-s6`.

## Los parches rebasados

De los 24 parches, 7 cambiaron de texto (`0002`, `0003`, `0013`, `0030`, `0033` por conflicto o ampliación; `0014` y `0034` sólo de contexto); los 17 restantes aplican tal cual (desplazamientos). Más uno nuevo (`0035`). Detalle y números: tabla del [README de la carpeta](../../runtime/switch_native/patches-mh4n/README.md).

| Parche | Resultado |
|---|---|
| `0002` | **Se encoge.** `cpu/CMakeLists.txt` ya agrega `fiber_arm64.S` para Android: el parche sólo ensancha esa condición (`ANDROID OR MH4N_SWITCH`). `fiber.cpp` es idéntico: sus trozos no cambian. |
| `0003`, `0013` | **Adaptados.** `ReadLibraryIdFile` (nueva de khorne-hub, lee el `.id` junto a la biblioteca) llama a `ResolvePath`, que el parche compila fuera en Horizon y con el código enlazado: allí toma la ruta tal cual. Sin esto no compila ("`ResolvePath` was not declared"). |
| `0014` | Contexto desplazado: khorne-hub añadió la guardia de bloqueo (`stall_pause_us`, apagada por defecto) a `scheduler.h`. |
| `0030` | **Ampliado.** Imprime los créditos de la sección 7 al arrancar (`PrintCredits`, por stdout y `run.txt`); el NACP pasa a «MH4 Genesis (modified)», versión `S7-01`; el *runner* enlaza los módulos nuevos y `enet`/`hdpack_lodepng`. |
| `0033`, `0034` | `0033`: el camino de Horizon de `ReadAt` conserva la línea nueva de khorne-hub (`offset += base_`, ventanas del volcado). `0034`: sus hilos con nombre (`SetHostThreadName`) mueven el contexto. |
| `0035` (nuevo) | Tres avisos de GCC 15.2 en código de khorne-hub: el destructor de `HostThreadState` (devkitA64 no registra destructores de `thread_local`: nunca se llama; se marca `[[maybe_unused]]`) y dos falsos positivos de `-Wmaybe-uninitialized` (`room_server.cpp`, `swkbd_bridge.cpp`) con `#pragma` local. Sin cambio de comportamiento. |
| los demás (`0001`, `0004`, `0005`, `0010`–`0012`, `0015`, `0020`–`0023`, `0031`, `0032`, `0040`–`0043`) | Aplican igual. `0020`–`0023` (vkprobe) se aplican pero no se compilan aquí: necesitan NXVK. |

Cada cabecera de parche nombra su procedencia, la adaptación y, si toca ficheros que khorne-hub cambió, el aviso de la sección 7.

## Código del juego

`tools/recomp/runtime/recomp.h` y `rc_dll.c` de `mh4n/` son **idénticos** (`cmp`) a los de `native` `4115c4e`, y con la serie aplicada también lo son los dos árboles parcheados (SHA-256 `cc4fe3c5…` y `db543770…`). El diseño del `RCtx` no cambió. Por eso **se reutilizaron los archivos de código de `mh4g-s609a`** (sólo lectura) para `g1` y `g1rt`. Confirmación independiente: la biblioteca dinámica que `python3 -m recomp.build` produce desde el árbol parcheado de mh4n tiene el mismo tamaño y el mismo SHA-256 que la de S6-09b (`b9e3a245…`, 144 364 576 bytes).

`code-switch` no se ejecutó en mh4n (el volumen es de sólo lectura y no hace falta). Cuidado: el sello de `code-switch` incluye `recomp.h` y `rc_dll.c` del árbol; si algún día difieren, el código de `mh4g-s609a` ya no vale.

**`mh4g-s609` y `mh4g-s609a` son dependencias de la compilación, no restos.** No se borran:
- **`mh4g-s609`** tiene:
  - `/s609/game`: `code.bin`, `exheader.bin`, `icon.bin`, `romfs.bin` y `update_romfs.bin`. De `romfs.bin` sale la tabla de PICA;
  - `/s609/g1-inputs`: `G1.txt` y `observable.txt`;
  - `/s609/userbase`.
- **`mh4g-s609a`** tiene en `/code/<variante>/libcode.a` el código del juego que se enlaza en cada NRO, con `pica_native.o`.

El 5 de diciembre se borraron por error en una limpieza, y se rehicieron así:
- **`mh4g-s609`:** `game/` y `userbase/` se copiaron de `artifacts/S6-09-20261128/sd/switch/mh4g/native/`, y su `g1/` pasó a `g1-inputs/`. Son 2,6 GB, y G1 da con él los *hashes* de E92.
- **`mh4g-s609a`:** `code-switch g1rt` con `PICA_ROMFS`, con el comando de la sección «S7-05» de abajo: 209 objetos en 347 s. Sólo existe `g1rt`, la de los NRO `view`; `g1` habría que rehacerla con `code-switch g1`.

`artifacts/S6-09-20261128/` es la fuente para rehacerlos: tampoco se borra.

**Ganchos (`port/src`).** `hooks.cpp` de khorne-hub crece en 2705 líneas (Cazador, mapa, tablas de una pantalla, `hunt_aids`...) y `options_template.cpp` añade una opción (`fov = 1`). Todos son por opciones del `mh4u.ini` y no hacen falta puntos nuevos en el C emitido: el código del juego de G1 enlaza sin símbolos nuevos (`rc_code_init`, `rc_build_mode`, y `rc_preempt_word` en `g1rt`). Los símbolos opcionales que el cargador busca (`rc_game_version`, `rc_library_id`, `rc_port_addr_*`, `rc_ext_*`) son opcionales: sin ellos el código carga como antes. `GameAddress` devuelve la misma dirección si la tabla de direcciones está vacía. Con `--deterministic` ninguno actúa: G1 da los mismos hashes (abajo). `config/port_addresses.txt` y `shifts/` son direcciones, no código del juego. Falta la prueba en consola.

## Los NRO

`artifacts/S7-01-20261129/{g1,g1rt}/` (privado, ignorado por Git): 0 avisos, `g1` 121 673 925 bytes (SHA-256 `d724cb73…`), `g1rt` 121 227 461 bytes (`b6b61767…`). Sin `dlopen`; `rc_code_init` presente (y `rc_preempt_word` en `g1rt`). Mismo nombre de envío (`send/dekopon-game.nro`). Al arrancar imprimen los créditos de la sección 7. **No se enviaron a la consola.**

## G1 determinista en la PC con la base mh4n

`tools/s7_g1_pc.sh` (imagen `azahar-build-environment` fijada por hash; volumen propio `mh4g-s7pc`; juego, entradas y `userbase` de S6-09b de `mh4g-s609`, sólo lectura): el *runner* de mh4n compilado con clang (Release), la biblioteca del juego en modo determinista (modo 2, `--opt O1`, la misma que S6-09b), las opciones de G1 de `docs/testing/s6-09-g1-pc.md`, `--gpu null`, 1700 fotogramas, dos corridas desde copias nuevas de la carpeta de usuario.

| | SVC | hilos | IPC | líneas de estado | hash svc / ipc / estado (sin cabecera) |
|---|---|---|---|---|---|
| E92 (PC y consola, base `native`) | 1 082 146 | 21 | 18 933 | 1701 | `083bb72d` / `221f8e01` / `3263684a` |
| mh4n, corrida 1 | 1 082 146 | 21 | 18 933 | 1701 | `083bb72d` / `221f8e01` / `3263684a` |
| mh4n, corrida 2 | 1 082 146 | 21 | 18 933 | 1701 | `083bb72d` / `221f8e01` / `3263684a` |

**Iguales a E92** y byte a byte (salvo la cabecera con la fecha) a la corrida `b-det-1` de S6-09b, en las tres trazas. No hay diferencia que atribuir a un cambio de khorne-hub en lo que G1 recorre (servicios HLE, planificador, hilos, FS). Dos hallazgos del método:

- **El PC build de mh4n no compila con clang 19 y `libstdc++` 14:** `net/lobby.cpp` (khorne-hub) instancia `std::pair<std::string, Json>` con `Json` incompleto, y `libstdc++` 14 lo rechaza con `static_assert(is_complete_or_unbounded)` (devkitA64 con `libstdc++` 15 y el NDK con `libc++` sí lo aceptan). Solución sin tocar el árbol: `PC_STDLIB=libc++` (clang con `-stdlib=libc++`, que la imagen trae). El *runner* sale con 1 aviso, 14 MB.
- G1 con `--deterministic` no ejercita lo nuevo de khorne-hub (salas, trucos, módulos de una pantalla, `hooks.cpp` con sus opciones en valores por defecto): la igualdad dice que **no rompió** el camino determinista, no que lo nuevo funcione. El tiempo real (`g1rt`) no se comparó.

## El *renderer* para Horizon (para S7-02)

`renderer-try` (`ninja -k 0` sobre las 20 bibliotecas del árbol que no están en el conjunto sin imagen) en el mismo directorio de `switch-modules`:

**Las 20 compilan. 0 errores.** `basisu`, `glslang`, `gpu_backend_{readback,shared,state,sync,targets}` (con los ya del conjunto: `core`, `plume`, `queue`), `gpu_cpuvertex`, `gpu_fbops`, `gpu_fragment`, `gpu_native`, `gpu_pipeline`, `gpu_shader`, `gpu_texture`, `gpu_vertex`, `hdpack`, `hdpack_bc7enc`, `present`, `swapchain` y `vkprobe`. Compilan con la plataforma de la etapa 1 sin parche nuevo: `host_posix` no se usa, `shared_images.cpp` (AHardwareBuffer / memoria NT) queda en un `#if` y la caché de *pipelines* usa `/proc` sólo si existe.

Enlazar **todas las 82 bibliotecas enteras** en un ELF de prueba (`artifacts/.../logs/link-all-libs.txt`) deja sólo dos cosas sin definir:

| Símbolo | Quién | Qué hacer (S7-02) |
|---|---|---|
| `vk_icdGetInstanceProcAddr` | `third_party/rhi/volk/volk.c:85` (nuestro `0020`) | Lo da NXVK (`libnvk.a`), como en `vkprobe` (S6-10); el NRO del *renderer* lo enlaza. Esperado. |
| `sysconf` | `gpu/native/process_memory.cpp:91` (`_SC_PHYS_PAGES`, `_SC_PAGE_SIZE`; la lectura de memoria del dispositivo para los presupuestos) | newlib de devkitA64 no lo define. Reescribirlo con `svcGetInfo(TotalMemorySize/UsedMemorySize)` (la auditoría lo preveía: talla S). |

9 avisos del compilador (con `-Wall -Wextra`), todos de GCC 15.2 y en código de khorne-hub o heredado: `swapchain/presenter.cpp:323` (`-Wmaybe-uninitialized`, 7), `shader/vertex_shader.cpp:146` (`-Wclass-memaccess`), `fragment/state.cpp:27` (`-Wclass-memaccess`), `native/native_gpu.cpp:5318` (`-Wmissing-field-initializers`). Para el criterio de S7-02 de "sin avisos" hay que corregirlos como `0035`. Lista: `artifacts/S7-01-20261129/logs/renderer-warnings.txt`.

**Lo que compilar no dice** (sigue sin probarse): que el *renderer* corra sobre NXVK (los 12 parches de plume de `native` y los 13–24 de khorne-hub), los hilos (1–4 de *pipelines*, uno de guardado, decodificación asíncrona contra 3 núcleos A57), la caché de *pipelines* y de SPIR-V en la SD, el tiempo de glslang en la X1, la sombra sin *interlock* y que ningún camino de `/proc` o `AHardwareBuffer` (auditoría: 19 condicionales en `shared_images.cpp`) se alcance en tiempo de ejecución.

## Pendiente

- Probar `g1` y `g1rt` en la consola (no se envió nada). G1 en la consola con esta base es la prueba que falta; el criterio de S7-01 sólo pide la PC.
- La página «Créditos y licencias» de la sección 7 (no hay interfaz todavía): README de los parches.
- S7-02: `process_memory.cpp` y los avisos de arriba; el enlace con NXVK.

## S7-02: la primera imagen (compilación cruzada y pruebas en la PC; no se ejecutó nada en la consola)

Tarea S7-02 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) (rama `sp7/s7-01-renderer`). El *renderer* de 4u-native (`gpu/`, `display_mem`) enlazado en el NRO y mostrado en el panel por el `swapchain/` y el `present/` de `native` sobre una superficie de VI con NXVK, **sin OpenGL**. Los parches son `0050`–`0055` de [`runtime/switch_native/patches-mh4n/`](../../runtime/switch_native/patches-mh4n/README.md) (cada cabecera dice qué ficheros de khorne-hub toca, línea «Section 7»). El guion de la consola es [s7-04-consola](../testing/s7-04-consola.md).

### Comandos

```bash
# prepare / switch-modules / link-check / renderer-try: como arriba (BASE=mh4n); las dos últimas dan ahora 0 avisos y 0 errores
# el NRO de la imagen: el código de g1rt, NXVK (el mismo volumen que vkprobe) y el renderer
A=artifacts/S7-02-20261129/view; mkdir -p "$A"
MSYS_NO_PATHCONV=1 docker run --rm -e BASE=mh4n -e JOBS=14 -v mh4g-s7:/work -v mh4g-s609a:/code:ro -v "$W/tools:/tools:ro" \
    -v "$W/runtime:/runtime:ro" --mount type=volume,src=mh4g-g03,dst=/nxvk,volume-subpath=nxvk,readonly \
    -v "$W/$A:/out" $IMG bash /tools/s6_native.sh runner-nro view          # y runner-nro g1 / g1rt como en S7-01
# G1 determinista en la PC (hashes de E92), y el renderer en la PC con Vulkan por software
JOBS=14 PC_STDLIB=libc++ tools/s7_g1_pc.sh build ; tools/s7_g1_pc.sh run ; tools/s7_g1_pc.sh compare
tools/s7_view_pc.sh run 1750 ; tools/s7_view_pc.sh png                       # artifacts/S7-02-20261129/pc-view/ (privado)
```

`tools/s6_native.sh` gana la variante `view` de `runner-nro` (BASE=mh4n, necesita `/nxvk`): el mismo código de `g1rt`, `-DMH4N_NXVK_ROOT=/nxvk`, y comprueba que quedaron en el programa `vk_icdGetInstanceProcAddr`, el presentador y el *renderer*. Las demás etapas siguen igual para los dos `BASE` (`BASE=native`: `prepare`, `switch-modules` (0 avisos), `link-check` y `runner-nro g1rt` reproducen el NRO de S6-11, SHA-256 `57fc3d4a…`).

### Los parches

| Parche | Qué hace |
|---|---|
| `0050` renderer-horizon-memory-and-cores | `process_memory.cpp` en Horizon: lo único que quedaba sin definir (`sysconf`). `DeviceMemoryMb` es `svcGetInfo(TotalMemorySize)` (3189 MiB); lo disponible es el *heap* de newlib (`fake_heap_end - fake_heap_start`, que libnx dimensiona con todo el *pool*) menos lo que `mallinfo` da por asignado, **no** `svcGetInfo(UsedMemorySize)`: el kernel cuenta todo el *heap* como usado desde el arranque. `common/host_cores.h`: `HostCoreCount()` es 3 en Horizon (newlib da 0) y dimensiona los hilos de *pipelines* (1), de carga de texturas (1) y el pozo de decodificación (1); los dos hilos de nombres de `platform` se nombran para salir del núcleo 2. `DecodePool` nunca se destruye (ver «Hallazgos»). |
| `0051` renderer-gcc15-warnings | Los 9 avisos de S7-01, corregidos en el código, sin `#pragma`: dos `memcpy`/`memset` como `void*`, un inicializador `{}` y el `Take()` del presentador sin copiar el temporal. 0 avisos en el renderer y en los tres NRO. |
| `0052` renderer-takes-the-host-device | `Impl::EnsureRenderer` usa `present::SharedBackend()` cuando hay uno (la ranura de la regla 4 de N2b: el árbol de 4u-native la tiene y nadie la lee; su app muestra por OpenGL). `pipeline_progress::State::pending`. |
| `0053` screen-layout-large-mode | `Mode::Large` + `Inputs::large_ratio` en `screen_layout`: `LargeFrameLayout` (la de `side` y `stacked`) con la proporción 4 de Azahar. |
| `0054` horizon-display-module | El módulo nuevo `native/src/horizon_display/`: la superficie de VI y el dispositivo, el presentador, el diseño, la línea por segundo y el desmontaje. En la PC compila sin la superficie y muestra a un destino fuera de pantalla (`--display-dump`). |
| `0055` runner-renderer-nxvk-link-and-entry | El *runner* con `-DMH4N_NXVK_ROOT`: enlaza el *renderer*, `present`, `swapchain`, `horizon_display`, plume, glslang, basisu y bc7enc enteros, y NXVK (el orden de Dekopon, como `vkprobe`). La entrada: `__nx_applet_type`, la variable de NVK, `--view`, las carpetas de `--shots`/`--pipeline-dir` con `mkdir`, y que todo hilo que se nombra salga del núcleo 2 (`g_host_thread_namer`). |

### Cómo el *renderer* llega al presentador

En 4u-native el *renderer* se registra como la GPU `native-display` (`display_mem`: la GPU `native` con sus pantallas publicadas al final de cada VBlank como `present::ScreenImage`, en píxeles de CPU a la escala de `--scale`, o como «imágenes compartidas» si el receptor las pide) y su app las muestra por OpenGL. Aquí es el camino de `native` (`docs/native/presentation.md`):

1. Paso de arranque `horizon_display.backend` (fase `Devices`, antes de `runtime.devices`, que hace la GPU): `NVK_I_WANT_A_BROKEN_VULKAN_DRIVER=1`, la instancia con `VK_KHR_surface` y `VK_NN_vi_surface`, `vkCreateViSurfaceNN(nwindowGetDefault())` y **un solo** dispositivo sobre esa superficie (el que midió S6-10), puesto en `present::SetSharedBackend`. El *renderer*, al dibujar su primer cuadro, lo toma (`0052`).
2. Paso `horizon_display.present` (fase `Tracing`): `swapchain::Presenter::Create(backend, Target::Window(surface, 1280, 720), layout)` y `display->AddScreenSink(presenter)`. El presentador guarda el cuadro más nuevo en un buzón de un lugar y, en un hilo propio (fuera del núcleo 2), lo compone con el `Compositor` en la imagen del *swapchain* y lo presenta en FIFO. El *renderer* y el presentador comparten cola con `rhi::QueueLock`. Como el receptor no pide imágenes compartidas, las pantallas llegan como píxeles de CPU (400×240 y 320×240 a 1×: la lectura que `display_mem` ya hace).
3. Un hilo imprime cada segundo `view: ...` (cuadros del juego, `presented`/`published`/`dropped`, tamaño y modo del *swapchain*, ms de GPU por cuadro si hay *timestamps*, *pipelines* pendientes, memoria libre y entradas de mapeo) a stdout y a `logs/view.txt`.
4. En `Runtime::OnFinish` (antes de destruir la GPU): se quita el receptor, se imprime el resumen, se destruye el presentador (espera al dispositivo), la superficie, y se vacía la ranura.

Las capturas de respaldo son las del *runner* (`--shots DIR --shot-every fN`): salen del mismo `Display`, a la escala del *renderer*. Se comprobó con el *renderer* real en la PC: 17 capturas de cada pantalla en 1750 cuadros (`f0000100_top.ppm`, ...).

### El diseño

`--layout large` (por defecto): la proporción 4 de Azahar con la de abajo a la derecha. En 1280×720, emulación de (400 + 320/4) × 240 = 480×240 a 2,667×: la de arriba **1066×640 (2,67×)** y la de abajo **213×160 (0,67×)**, 40 píxeles de negro arriba y abajo. Es el «Large top» del director. `overlay` (arriba 1200×720 y abajo sobre su esquina, que tapa «ver 1.1» del título), `stacked`, `side` y `single` siguen disponibles. Resolución interna 1× (`--scale`), FIFO (`--vsync off` da MAILBOX o IMMEDIATE). La pantalla táctil sigue tomando todo el panel (S6-11): no sigue el diseño todavía.

### Resultados en la PC (no son la consola)

| Qué | Resultado |
|---|---|
| `switch-modules`, `link-check`, `renderer-try` (BASE=mh4n) | 62 bibliotecas, **0 avisos**; los 61 módulos enteros enlazan; las 21 bibliotecas del *renderer* (con `horizon_display`) compilan, **0 avisos, 0 errores** |
| NRO `view` | **0 avisos**; 140 306 629 B; `vk_icdGetInstanceProcAddr`, `Presenter::Create` y `MakeNativeGpu` presentes; sin `dlopen` |
| NRO `g1` y `g1rt` | 0 avisos; 121 673 925 B y 121 227 461 B (los mismos tamaños de S7-01 con otro contenido: la versión «S7-02», los hilos, el módulo `screen_layout`) |
| G1 determinista en la PC | los de E92 en las dos corridas: `083bb72d` / `221f8e01` / `3263684a`, 1 082 146 SVC, 18 933 IPC, 1701 líneas de estado; iguales byte a byte a `b-det-1` de S6-09b |
| *Renderer* en la PC con Vulkan por software | la imagen de la PC trae **lavapipe** (`/usr/share/vulkan/icd.d/lvp_icd.json`, llvmpipe, LLVM 19.1.7). G1 hasta 1750 cuadros con `--deterministic --gpu native-display --display --display-dump --shots`: 80 s, salida 0, **el título «Monster Hunter 4 Ultimate» dibujado** (capturas de las dos pantallas cada 100 cuadros y la composición de 1280×720 con el diseño de arriba, en `artifacts/S7-02-20261129/pc-view/`, privadas), 27 *pipelines* (12 en hilos de fondo, 15 en el del *renderer*, 0 fallos), el dispositivo compartido usado por el *renderer* («the host's Vulkan device is used») y `GPU 10 ms/frame` con *timestamps* |

### Hallazgos

- **`sysconf` no era el único problema de memoria:** el «disponible» de `svcGetInfo` no sirve (libnx toma todo el *pool* como *heap*); por eso se mide el *heap*.
- **`std::thread::hardware_concurrency()` da 0 en devkitA64:** los pozos de hilos del *renderer* lo leían como un núcleo, y el de decodificación como ninguno. Ahora son 1 hilo de *pipelines* (de 1 a 4 en teléfonos), 1 de carga de texturas y 1 de decodificación, todos fuera del núcleo 2 (`SetHostThreadName` ya tomaba el nombre de cada hilo del *renderer*: ahora también lo saca del núcleo).
- **Un cuelgue al salir en la PC, propio de 4u-native y no de nuestros parches:** con `--gpu native-display` el proceso no volvía de `main` (glibc: `pthread_cond_destroy` espera a los hilos de `DecodePool`, que viven para siempre). Se vio con y sin `--display`; con `MH4N_DECODE_THREADS=0` sale en 15 s. `0050` no destruye el pozo.
- **El límite de mapeos de memoria** (`caching_provider`, `MapEntries`) sólo sirve para parar la compilación de la lista al llegar al 60 % de `vm.max_map_count`; en Horizon no hay qué contar y queda apagado. La línea por segundo muestra las entradas del proceso (`svcQueryMemory`) para saber si hace falta un límite propio.
- Todos los accesos a `/proc`, `AHardwareBuffer` y memoria compartida de Windows están bajo `__linux__`/`__ANDROID__`/`_WIN32`: ninguno se compila para Horizon (se comprobó con `rg`).

### Lo que sigue sin saberse (sólo la consola lo dirá)

Que NXVK sostenga los parches 13–24 de plume y las capacidades que el *renderer* pide; el tiempo de glslang y de la compilación de *pipelines* con un hilo en el A57; que el *swapchain* sobre VI funcione con el presentador de `native` (NXVK lo hizo en sus programas de prueba con un bucle propio, desde el hilo principal; aquí el presente va desde un hilo); la corrección de la sombra sin *interlock*; el costo del camino de CPU de vértices; si 192 MB de texturas (el escalón de un dispositivo de 3189 MiB) alcanzan; el toque sobre el diseño nuevo.

### NRO (privados)

`artifacts/S7-02-20261129/{g1,g1rt,view}/send/dekopon-game.nro` y `SHA256SUMS`: `g1` 121 673 925 B `e7ebf890…`, `g1rt` 121 227 461 B `a662f9b3…`, `view` 140 306 629 B `f79136ab…` (los hashes completos, en la carpeta y en [el guion](../testing/s7-04-consola.md)). **No se enviaron a la consola.**

## S7-04: lo que dijo la consola

La sesión de S7-04 ([guion y resultados](../testing/s7-04-consola.md), E95–E98) contestó lo que la sección anterior dejaba abierto:
- **NXVK con plume:** sostiene el *renderer* hasta el título. El dispositivo sale en 45 ms y el *swapchain* sobre VI, en 562 ms. La presentación desde un hilo que no es el principal anda.
- **Los *pipelines* en frío:** con un hilo en el A57, 27 *pipelines* hasta el título. El más lento tardó 28,6 s, detrás del *ubershader*, sin frenar el juego. Con la caché, 43 ms.
- **Las texturas:** 192 MB alcanzan para el título de sobra (11 MB usados).
- **Lo que no se probó:** la sombra sin *interlock*, el toque sobre el diseño y todo lo que viene después del título.

Hicieron falta cuatro parches nuevos, por fallas que sólo da la consola ([troubleshooting](../troubleshooting/horizon-cierre-sin-volcado-2168-0001.md)):

| Parche | Qué |
|---|---|
| `0036` | `CNTPCT_EL0` en vez de `CNTVCT_EL0` en los contadores del planificador, porque Horizon atrapa la lectura del contador virtual |
| `0056` | Sin `present_wait` en VI: el `wsi_switch.c` de NXVK no tiene `wait_for_present` |
| `0057` | Pilas de 2 MiB para los hilos sin tamaño, con `-Wl,--wrap=pthread_create`, en vez de los 128 KiB de libnx |
| `0058` | `__syscall_thread_detach`, que libnx 4.12 no define: sin él, `std::thread::detach` termina el programa |

**La serie completa** (35 parches) aplica en orden sobre un `cd1b36ed` limpio, y el árbol que sale es idéntico al del volumen `mh4g-s7`, con el que se compilaron los NRO. Se comprobó con `git apply` y `diff -r`.

**`tools/s6_native.sh runner-nro`** borra ahora el ELF y el NRO antes de ninja. El ELF toma los módulos con banderas de enlace, sin arista en ninja, así que una biblioteca recompilada dejaba el NRO viejo con el mismo hash.

**NRO (privados), en `artifacts/S7-04-20261129/`:**
- `g1rt/send/dekopon-game.nro`: `fbc06705…`, con `0036`;
- `view/send/dekopon-game.nro`: `9637cffb…`, con `0036` y `0056`–`0058`.

`g1` sigue siendo el de S7-02. Los tres hay que recompilarlos con la serie completa (pendiente de S7-04).

**Después de la sesión (E99):** `0059` arregla la cuenta de la lista de *pipelines*, con su prueba en `tests/gpu_pipeline_test.cpp`. Esa prueba se compila y corre en la imagen de la PC con `MH4N_TESTS=ON`, clang 19 y libc++, en `mh4g-s7pc:/w/build-tests` (objetivo `gpu_pipeline_test`; `VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json` para los casos con Vulkan). El caso `a_forced_miss…` falla con lavapipe aun sin la serie nueva: la caché del *driver* no deja archivo.

Los NRO con la serie completa (`0001`–`0059`, 36 parches) están en `artifacts/S7-04b-20261129/`: `g1` es `ce13a324…`, `g1rt` es `a5ea1c54…` y `view` es `6f196995…`, todos con 0 avisos.

## S7-05: los programas de PICA compilados en la biblioteca de código (`0066`)

**Qué es.** El camino de la CPU del *renderer* (vértices con *geometry shader*) interpretaba los programas de PICA: en la aldea de la consola, 74 198 pasos por cuadro (E110). 4u-native trae `tools/pica_native.py`, que lee `system/ltshader/LtShaderPackage.lfx` del RomFS del juego y escribe `pica_native.c`: una función en C por cada punto de entrada de *geometry shader* que sabe seguir (45) y una tabla `pica_native_table` (`tools/recomp/runtime/pica_native.h`, `PICA_NATIVE_VERSION` 1). Deja 47 puntos de entrada al intérprete (bucles, saltos, código fuera del binario). El *renderer* pide la tabla con `host_.CodeSymbol("pica_native_table")` y, si el hash de cada programa coincide, corre la función en vez de interpretar. `MH4N_PICA_NATIVE=off` apaga el uso, `=check` corre las dos y compara (cuenta `pica_native_checked` y `pica_native_differences`). El *log* dice «the code library has N PICA programs compiled».

**Es privado.** `pica_native.c` sale del código del propio juego: **nunca** se commitea ni se copia a ficheros versionados. Los scripts lo generan en el momento de compilar, dentro de un volumen de Docker, desde el RomFS que ya está ahí (`mh4g-s609:/game/romfs.bin`). El NRO que lo enlaza también es privado (`artifacts/`).

**PC.** `tools/s7_g1_pc.sh lib` (la biblioteca dinámica `/w/lib/g1-det/g1-det.so` que usa `tools/s7_view_pc.sh`) escribe `pica_native.c` en `/w/lib/g1-det/src/` antes de compilar; `python3 -m recomp.build` compila todos los `.c` de esa carpeta y la tabla sale exportada (`PN_EXPORT`), así que `dlsym` la encuentra sin tocar el cargador. `PICA=0` la deja fuera; `PICA_ROMFS` cambia el RomFS (por defecto `/s609/game/romfs.bin`). `tools/s7_view_pc.sh` pasa `MH4N_PICA_NATIVE` al contenedor.

**Consola.** El código enlazado (`--code static`, `MH4N_STATIC_CODE`) no usa `dlopen`: `CodeLibrary::Symbol` sólo conocía `rc_code_init` y `rc_build_mode`. El parche `0066` agrega `pica_native_table` con una referencia **débil**, para que `g1` y `svc`, que no traen tabla, sigan enlazando. Una referencia débil no saca un objeto de un archivo `.a`, así que dos cambios en `tools/s6_native.sh`:
- `code-switch V` con `PICA_ROMFS=/s609/game/romfs.bin` (y `-v mh4g-s609:/s609:ro`) genera `pica_native.c` en `/code/pica-V/` (el volumen `mh4g-s609a`), lo compila con las banderas del código y lo agrega a `libcode.a` como el miembro `pica_native.o`, con su propio sello. Sin `PICA_ROMFS` el miembro se quita. No recompila el resto del archivo si éste está al día;
- `runner-nro V` mira con `nm` si el archivo define `pica_native_table` y, si es así, enlaza con `-Wl,-u,pica_native_table` (en `CMAKE_EXE_LINKER_FLAGS_RELEASE`; la variable sin sufijo guarda `-specs` y `-L` de libnx y un `-D` la reemplaza: falla con «cannot find -lnx»). Comprueba que el ELF define el símbolo.

```
W=$(pwd -W); IMG=mh4g-nxvk:a5841f80
MSYS_NO_PATHCONV=1 docker run --rm -e BASE=mh4n -e JOBS=14 -e PICA_ROMFS=/s609/game/romfs.bin -v mh4g-s7:/work -v mh4g-s609a:/code \
  -v mh4g-s609:/s609:ro -v "$W/tools:/tools:ro" -v mh4g-s608:/s608:ro -v mh4g-g04:/g04:ro $IMG bash /tools/s6_native.sh code-switch g1rt
# después, runner-nro view como en S7-02 (la biblioteca es la de g1rt)
```

**Pruebas.** `tools/s7_static_symbol_test.sh` compila `code_library.cpp` con `-DMH4N_STATIC_CODE` contra una tabla sintética y contra ninguna: antes del cambio «con tabla» fallaba (`Symbol` daba nulo), ahora pasan las dos. En la PC: G2 en la aldea a 3× con `MH4N_PICA_NATIVE=check`, y G1 determinista (`083bb72d`, `221f8e01`, `3263684a`). Las cifras van en el registro de experimentos. **No probado en la consola.**
