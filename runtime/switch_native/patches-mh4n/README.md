# patches-mh4n: la serie sobre el `mh4n/` de 4u-native

Tarea S7-01 de [ADR-005](../../../docs/decisions/ADR-005-port-runtime-nativo-horizon.md), opción N2 (revisión del 29 de noviembre de 2026): la serie de la etapa 1 (`../patches/`, sobre MH4UltimateDC `native` `4115c4e`, que se conserva sin tocar como referencia) rebasada sobre la carpeta `mh4n/` de **4u-native `cd1b36ed502c4a457497ee457ab64ebeae220bb4`** (v1.0.2, khorne-hub). Los números se conservan. La receta y lo que cambió en cada parche: [native-switch-build-mh4n](../../../docs/platform/native-switch-build-mh4n.md).

## Aviso (sección 7)

**El árbol que sale de aplicar estos parches es una versión MODIFICADA de material de khorne-hub** ([4u-native](https://github.com/khorne-hub/4u-native), `cd1b36ed`), licenciado bajo la GPL-3.0-o-posterior **con los términos adicionales de su sección 7** ([`ADDITIONAL-TERMS`](ADDITIONAL-TERMS), copiado tal cual en esta carpeta), que se aplican al material de khorne-hub: la app (`app_native/`, `android/`) y los cambios hechos al runtime en `mh4n/` para su port. **No es la versión oficial y no está hecha ni respaldada por khorne-hub.** Nuestra versión se llama **«MH4 Genesis (versión modificada)»**. Lo que no es de khorne-hub (el código que trae de `native` de MH4UltimateDC, de Azahar y de terceros) conserva su licencia ([`THIRD_PARTY_NOTICES`](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/THIRD_PARTY_NOTICES) y `native/THIRD_PARTY.md` de su árbol). Nuestros parches se ofrecen bajo la misma licencia (GPL-3.0-o-posterior).

Cada parche que modifica un fichero que khorne-hub cambió lo dice en su cabecera (línea «Section 7»); los demás dicen que no tocan ninguno, pero que se aplican a una versión modificada de su obra.

## Los parches

Aplican en orden sobre el árbol `mh4n/` exportado de `cd1b36ed` (`git archive … cd1b36ed mh4n`, extraído con `--strip-components=1`: las rutas son `native/`, `port/`, `tools/`, `config/`). Se generaron con `git diff` en el árbol del volumen `mh4g-s7`, parche a parche.

| Parche | En el árbol de khorne-hub | Qué pasó con él |
|---|---|---|
| `0001` cmake-horizon-platform | `native/CMakeLists.txt` cambió (`WHOLE_ARCHIVE` por lenguaje en MinGW, `MH4N_RENDERER_FLAGS`) | Aplica igual (desplazamientos). |
| `0002` cpu-fiber-horizon | `cpu/CMakeLists.txt` ya agrega `fiber_arm64.S` si `ANDROID` | **Se encoge:** el trozo de CMake pasa a ensanchar esa condición (`ANDROID OR MH4N_SWITCH`). `fiber.cpp` es idéntico: el trozo no cambia. |
| `0003` cpu-code-library-no-dlopen | `code_library.cpp` +`ReadGameVersion`, `ReadLibraryIdFile`, `GameAddress`… | **Adaptado:** `ReadLibraryIdFile` llama a `ResolvePath`, que el parche deja fuera en Horizon; allí toma la ruta tal cual. |
| `0004` memory-host-horizon | sin cambios en esos ficheros | Igual. |
| `0005` fs-positioned-io-horizon | `positioned_file.cpp` +ventana (`OpenWindow`, `base_`); `host_files.cpp` cambió | Aplica igual. |
| `0010`–`0012` recomp (contrato 0004, entrada plana, `rc_dll`) | `recomp.h` y `rc_dll.c` **idénticos** a `native` | Igual. |
| `0013` cpu-static-code-library | `code_library.cpp` (ver `0003`) | **Adaptado:** el mismo caso de `ReadLibraryIdFile` con `MH4N_STATIC_CODE`. |
| `0014` scheduler-direct-preempt-word | `scheduler.h` +guardia de bloqueo (`stall_pause_us`, apagada por defecto) | Contexto del segundo trozo desplazado; el flag sigue siendo `rc_preempt_word`. |
| `0015` cmake-static-code-library | sin cambios relevantes | Igual. |
| `0020`–`0023` volk, vkprobe | sin cambios en esos ficheros | Aplican; **no se compilaron aquí** (la sonda necesita NXVK; el *renderer* es S7-02). |
| `0030` runner-horizon-entry-nro | `runner/main.cpp` +`--from-dump` | **Ampliado:** `switch_entry.cpp` imprime los **créditos** de la sección 7 al arrancar (stdout y `run.txt`); el NACP se llama «MH4 Genesis (modified)», versión `S7-01`; el *runner* enlaza además los módulos nuevos (`net`, `mods`, `cheats`, `gpu_queue`, `gpu_backend_core`, `rhi_plume`, `gpu_backend_plume`) y las bibliotecas `enet` y `hdpack_lodepng`. |
| `0031` memory-arena-commit-decommit | sin cambios | Igual. |
| `0032` memory-horizon-exception-hook | sin cambios | Igual. |
| `0033` fs-per-thread-descriptors | `positioned_file.cpp` suma `base_` al desplazamiento | **Adaptado:** el camino de Horizon conserva esa línea antes del `lseek` del descriptor del hilo. |
| `0034` threads-off-the-scheduler-core | `preemption_timer.cpp` e `io.cpp` nombran sus hilos | Contexto desplazado; `horizon_affinity.h` se incluye antes de `mh4n/scheduler.h`. |
| `0035` gcc15-warnings-in-mh4n-code | `code_host.cpp`, `net/room_server.cpp`, `swkbd_bridge.cpp` | **Nuevo:** tres avisos de GCC 15.2 en código de khorne-hub (un destructor de `thread_local` que devkitA64 no registra; dos falsos positivos de `-Wmaybe-uninitialized`). Sin cambio de comportamiento. |
| `0036` scheduler-counter-cntpct-on-horizon | `kernel/scheduler.cpp` (`AccountNowNs`, de khorne-hub) | **Nuevo (S7-04, consola):** los contadores del planificador leían `CNTVCT_EL0`, y Horizon atrapa esa lectura (EC 0x18). Ahora se lee `CNTPCT_EL0`, con la misma frecuencia. Sólo en tiempo real (E96). |
| `0040`–`0043` audio y entrada de la consola | `runner/CMakeLists.txt` sin cambios en ese punto | Aplican igual. |
| `0050` renderer-horizon-memory-and-cores | `gpu/native/process_memory.cpp`, los *pools* de *pipelines*, texturas y decodificación | **Nuevo (S7-02):** Horizon en vez de `sysconf`; los *pools* dimensionados para 3 núcleos y fuera del núcleo 2; `DecodePool` no se destruye (sus hilos esperaban una variable de condición ya destruida). |
| `0051` renderer-gcc15-warnings | `swapchain/presenter.cpp`, `shader/vertex_shader.cpp`, `fragment/state.cpp`, `native/native_gpu.cpp` | **Nuevo (S7-02):** los 9 avisos de GCC 15.2, corregidos en el código, sin *pragmas*. |
| `0052` renderer-takes-the-host-device | `EnsureRenderer`, `pipeline_progress` | **Nuevo (S7-02):** el *renderer* toma el dispositivo del anfitrión (`present::SharedBackend()`), el mismo que usa el presentador. |
| `0053` screen-layout-large-mode | `screen_layout` (de `native`) | **Nuevo (S7-02):** `Mode::Large`, la disposición «Large top» de Azahar: arriba a 2,67× y abajo a 0,67× en 1280×720. |
| `0054` horizon-display-module | ninguno: módulo nuevo | **Nuevo (S7-02):** `horizon_display`, que crea la superficie VI, el dispositivo y el presentador de `native`, y muestra una línea por segundo. |
| `0055` runner-renderer-nxvk-link-and-entry | `runner/CMakeLists.txt` y la entrada | **Nuevo (S7-02):** enlaza NXVK; agrega `--view` y las carpetas de capturas y de la caché de *pipelines* en la SD. |
| `0056` presenter-no-present-wait-on-vi | ninguno: el módulo de `0054` | **Nuevo (S7-04, consola):** el `wsi_switch.c` de NXVK no define `wait_for_present`, pero NVK anuncia `KHR_present_wait`, y `vkWaitForPresentKHR` saltaba a 0. En Horizon el presentador se crea con `disable_present_wait` (E97). |
| `0057` runner-thread-stacks-on-horizon | `runner/CMakeLists.txt` (el bloque de Horizon) | **Nuevo (S7-04, consola):** `-Wl,--wrap=pthread_create`. Todo hilo creado sin tamaño de pila, como los de `std::thread` y los de Mesa, recibe 2 MiB en vez de los 128 KiB de libnx. Fue una hipótesis equivocada para la falla de E97, pero se conserva. |
| `0058` runner-thread-detach-on-horizon | ninguno: `switch_entry.cpp` | **Nuevo (S7-04, consola):** libnx 4.12 no define `__syscall_thread_detach`, y `std::thread::detach` lanzaba una excepción que terminaba en `std::terminate` y en la salida a hbloader. Ahora un hilo recolector une los hilos soltados cuando terminan. Cubre los 8 `detach()` de khorne-hub (E97). |
| `0059` pipeline-list-ends-after-a-key-taken-ahead | `gpu/pipeline/caching_provider.cpp`, `tests/gpu_pipeline_test.cpp` | **Nuevo (S7-04, PC):** cuando un dibujo pedía un *pipeline* de la lista antes que el *worker*, la copia que quedaba en la cola se saltaba sin actualizar la cuenta. La lista nunca terminaba: «pending 4, compiling» toda la corrida con `--render-thread on` (E98), y `WaitIdle` podía dormir. El salto hace ahora lo mismo que el fin de una compilación. Lleva una prueba que falla antes del cambio y pasa después (E99). |
| `0060` audio-latency-80-on-horizon | `audio_out/audio_out.h` | **Nuevo (S7-05, consola):** `kDefaultLatencyMs` vale 80 bajo `__SWITCH__` (40 en el resto). Con 40 ms, G1 hasta el título dio 12 *underruns*; con 80, ninguno en una corrida de 2,5 minutos (E101). En la aldea a 3×, 80 ms no mejoró (E104). `--audio-latency` sigue mandando. |
| `0061` screens-zero-copy | `display_mem/display_mem.h` y `.cpp`, `gpu/native/scaled_screens.h`, `gpu/native/native_gpu.cpp` | **Nuevo (S7-05, PC):** `--screens-zero-copy on\|off`, apagada por defecto. Las pantallas que dibuja el *renderer* llegan al compositor como su imagen de la GPU: la primera forma de `present::ScreenImage`, que `compositor.cpp` ya sabía dibujar, con el valor del *timeline* que su envío espera. Se acaban la copia al anfitrión, la espera de la CPU y la subida («compositor screen upload»). La estimación anterior de su costo, unos 12 ms, se retiró (E104). El *renderer* nunca dibuja en una imagen que alguien todavía tiene (usa una de reserva) y las capturas la leen con una copia en GENERAL. Los rellenos y lo que dibuja la CPU siguen como píxeles. `MH4N_SCREEN_WAIT=1` es una ayuda de medida: la ruta de la CPU espera la imagen nueva. Con ella, en la PC, apagada y encendida dan las mismas capturas y composiciones, salvo el bloque N×N de la esquina del píxel extra (6 píxeles por pantalla a 3×). |

## Lista de cumplimiento (`ADDITIONAL-TERMS`, texto en inglés de `cd1b36ed`)

| Cláusula | Qué pide | Hecho | Pendiente |
|---|---|---|---|
| **a)** Atribución (§7 b) | Conservar tal cual: los créditos que la app muestra al abrirse y su página «Credits & Licenses», con el nombre «khorne-hub» y la página oficial `https://github.com/khorne-hub/4u-native`. | **Al abrirse:** el NRO imprime (`PrintCredits`, parche `0030`) el nombre khorne-hub, la página oficial y que es una versión modificada, por stdout y a `run.txt`, antes de cualquier otra línea. | La **página «Créditos y licencias»**: el NRO no tiene interfaz. Se hace con la primera interfaz (S7-03) o con la pantalla de ajustes que haya. |
| **a)** | Conservar `ADDITIONAL-TERMS`. | Copiado tal cual en esta carpeta (SHA-256 `5dddee87…`, el blob de `cd1b36ed`). | Ponerlo también en la raíz de todo paquete o fuente que se entregue. |
| **a)** | Conservar las secciones «Credits» y «License» de `README.md` y `README.es.md`. | Se citan y enlazan aquí (`README.md` de 4u-native, líneas «Credits» y «License»). | Copiarlas tal cual en el README del paquete que se entregue (hoy no se entrega nada). |
| **b)** Origen (§7 c) | Marcar la versión modificada en su nombre, en sus créditos y donde se ofrezca; no presentarla como oficial ni como hecha o respaldada por khorne-hub. | Nombre «MH4 Genesis (versión modificada)» (este README) y «MH4 Genesis (modified)» (NACP y créditos del NRO); los créditos dicen que no es oficial ni respaldada. | Cuando se ofrezca (nota de versión, página, paquete), repetir el nombre y el aviso. |
| **c)** Nombres (§7 e) | No usar «4u-native» ni el nombre del autor para nombrar o promocionar la versión modificada, salvo para indicar su origen. | Ningún nombre nuestro (NRO, NACP, créditos) usa «4u-native» ni «MH4U for Android»; sólo se cita como origen, con el nombre del autor, en los créditos y en estos documentos. | Revisar cada texto nuevo (notas de versión, interfaz). |
| **GPL** (cierre) | Dar la licencia, estos términos y el **código fuente completo correspondiente**, o una oferta escrita (§6). | Hoy no se distribuye ningún binario. La fuente completa es: `cd1b36ed` de 4u-native + esta carpeta (`tools/s6_native.sh`, `BASE=mh4n`) + el código del juego generado, que **no** se entrega (PLAN §18). Los créditos del NRO ya ofrecen la fuente. | Al entregar un NRO a un tercero: incluir la fuente (el árbol `mh4n/` exportado, esta carpeta y el script) y la licencia; un NRO sin la fuente termina los derechos (§8). |
| **GPL §5** | Avisar de los cambios y su fecha. | Cada parche lleva su cabecera; el commit y el CHANGELOG dan la fecha. | — |

Sin revisión legal: es nuestra lectura del texto, igual que la de la [auditoría](../../../docs/research/4u-native-fuente.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. `port/src/onescreen_table.h` es un fichero generado a partir de los *layouts* del juego del jugador que 4u-native versiona; **no se regenera ni se commitea uno nuestro**: el que trae el árbol es el de `cd1b36ed` (de khorne-hub, con la disposición de Heavenfall).
