# La base mh4n para Horizon: receta de compilación (S7-01)

Tarea S7-01 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md), opción N2 (el director, 29 de noviembre de 2026): la serie de la etapa 1 ([receta](native-switch-build.md)) rebasada sobre la carpeta `mh4n/` de **4u-native `cd1b36ed`** (khorne-hub, v1.0.2). **Compilación cruzada y pruebas en la PC; no se ejecutó nada en la consola.** Los parches están en [`runtime/switch_native/patches-mh4n/`](../../runtime/switch_native/patches-mh4n/README.md) (con el aviso y la lista de cumplimiento de la sección 7); la serie de la etapa 1 queda intacta en `patches/`.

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
