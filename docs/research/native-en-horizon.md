# El runtime de `native` frente a Horizon, libnx y NXVK

Exploración de sólo lectura del 28 de noviembre de 2026, para [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md). Cada hallazgo indica su tipo:
- **Código:** lectura de fuentes, con fichero y línea.
- **Documentación:** lo que declaran los mantenedores.
- **Inferencia:** consecuencias para este proyecto.
- **Pendiente:** lo que falta probar.

Cada pieza queda marcada como **resuelta** (Dekopon o el híbrido ya la tienen en la Switch), **adaptable** (el código de `native` sirve con un cambio acotado) o **nueva** (hay que escribirla).

## Revisiones

| Referencia | Revisión | Nota |
|---|---|---|
| MH4UltimateDC, rama `native` | `4115c4ec`, 6 de noviembre | `git fetch` del 28 de noviembre: 0 commits nuevos. Ninguna otra rama de upstream es posterior: las `wp/*`, `fix/*`, `claude/*` y `docs/*` llegan hasta el 1 de noviembre, y las `batch/*` llevan en el nombre fechas hasta el 5. |
| MH4UltimateDC, `main` | `68251476` (v0.1.7) | La base del híbrido. |
| Dekopon | `dfba28f5`, y el árbol con nuestros parches del volumen `mh4g-g03` | — |
| NXVK, rama `switch` | la de la imagen `mh4g-nxvk:a5841f80` | `src/nouveau/vulkan/nvk_physical_device.c` |
| devkitA64 de esa imagen | GCC 15.2.0 (r29.2), libnx 4.12.0, CMake 3.31.6 | Las portlibs traen SDL2 2.28.5, ni SDL3 ni glslang. |

Las rutas de `native/` y `tools/` son de `upstream/MH4UltimateDC-native`.

## Lo que cambia el planteamiento

1. **`native` todavía no dibuja el juego.** **Documentación** (`docs/native/STATUS.md`): siguen en `todo` N2b-09 (`NativeRuntime`: cargar, correr y presentar), N2-15 (caché de superficies y escalado), N2-16 (caché de *pipelines*), N2b-12 (el *renderer* como GPU del runtime) y N2b-13 (pantallas desde el *renderer*). N2-20 (integración de fragmentos) está en `ready`. **Código:** `native/app/program/main.cpp` tiene 37 líneas (`--help` y `--version`), y el *runner* usa por defecto la GPU `null`. Hoy `native` corre el juego sin imagen: CPU, kernel, servicios, DSP y las sesiones doradas, como G1 (del encendido al título). **Inferencia:** el *renderer* jugable, el escalado, FSR 1, el antialiasing y la pantalla única de 4u-native no vienen de la rama `native` a `4115c4e`. Hay que escribirlos, o tomarlos de 4u-native cumpliendo su sección 7.
2. **La memoria plana sí entra en Horizon**, con la técnica de la arena de Dekopon. E15 sólo probó el compromiso bajo demanda (`svcMapPhysicalMemory`, que falla). La arena duplica memoria `AliasCodeData` en una ventana de 4 GiB con `svcMapProcessMemory`, y funciona en modo aplicación desde E46. Con ella, el contrato `Reserve`/`Commit`/`Decommit` de `native` se cumple con la ventana entera, sin comprobar límites en cada acceso ([memoria en Horizon](../platform/memoria-horizon.md) queda acotada por esto).
3. **Las fibras ya están resueltas.** `native/src/cpu/CMakeLists.txt:3-10` compila `port/src/fiber.cpp`, el mismo fichero que nuestro `0002` ya adapta a Horizon con la rutina AArch64 de Android.
4. **El recompilador es el mismo.** `analysis.py`, `emit.py`, `arm.py`, `thumb.py` e `insn.py` son idénticos byte a byte en `main` y `native`. Cambian `build.py`, `runtime/recomp.h` (+39/−7) y `runtime/rc_dll.c` (+30/−3). El `recompile.py` de `main` es el más nuevo: trae los corrimientos de EUR v1.1.0, así que para nuestra copia se usa el de `main`. *Corrección a [4u-native.md](4u-native.md):* el +9/−2 de `analysis.py` que vio esa auditoría es de khorne-hub, no de `native`.

## Pieza por pieza

| Pieza | Lo que pide `native` | En Horizon | Estado y esfuerzo |
|---|---|---|---|
| **Memoria** | **Código:** reserva 4 GiB + 64 KiB (`include/mh4n/memory.h:50-51`, `src/memory/guest_memory.cpp:77-99`); `Commit` con `mprotect` y `Decommit` que vuelve a leer cero (`src/memory/host_posix.cpp:96-117`). El código traducido accede a `ctx->mem + (u32)a` (`tools/recomp/runtime/recomp.h:212-213`). Lo gestionado es `[0, 0x40000000)` (`kManagedEnd`). Un acceso sin mapear termina el proceso (`src/memory/fault.cpp:130-149`); la GPU y el DSP leen por punteros directos (`guest_memory.cpp:436-475`). | **Código** (Dekopon): `horizon_arena.cpp:44-104` crea el segmento `AliasCodeData`, `:199-211` reserva la ventana y `:222-247` mapea y desmapea; `core/memory.cpp:268-345` junta rangos para no agotar los bloques del kernel. **Inferencia:** un respaldo `AliasCodeData` por región del invitado, con desplazamiento fijo; `Decommit` = desmapear + `memset`. Memoria del invitado: ~130–200 MiB. | **Adaptable**, M. **Pendiente:** el número de llamadas y de bloques con el patrón de `native`, y el costo por llamada. |
| **Manejador de fallos** | `sigaction`/`sigaltstack`, sólo informa y termina | `citra_switch/horizon_exception.cpp` de Dekopon (`crash.txt`) | **Adaptable**, S |
| **Fibras del invitado** | Una por hilo, pilas de 8 MiB (`src/cpu/code_host.cpp:21-24`) | `0002` sobre el mismo `fiber.cpp`; guarda con `svcSetMemoryPermission` (E15) | **Resuelta**, S. ~30 hilos = 240 MiB de pilas. |
| **Hilos del anfitrión** | ~8: planificador, temporizador de preempción (`src/kernel/preemption_timer.cpp:24`), *renderer* (`src/gpu/queue/queue_gpu.cpp:133`), presentación (`src/swapchain/presenter.cpp:725`), 2 de E/S (`src/services/fs/io.cpp:23`), audio, principal. `std::thread` y C++ estándar. | `std::thread` funciona en devkitA64; Dekopon ancla núcleos con `common/horizon_thread` (`svcSetThreadCoreMask`) | **Adaptable**, S–M. 8 hilos sobre 3 núcleos. **Pendiente:** la pila por defecto de `std::thread` y la granularidad de `svcSleepThread` para el temporizador. |
| **Preempción** | `RC_TICK` mira una bandera (`recomp.h:679-680`) que sube el temporizador; el planificador cambia de fibra (`scheduler.h:217-226`). El reloj del juego es el del anfitrión. | Un hilo temporizador de libnx; `armGetSystemTick` (19,2 MHz) escalado al reloj de la 3DS | **Adaptable**, M |
| **Código del juego** | **Código:** se carga con `dlopen` sólo en `CodeLibrary::Load` (`src/cpu/code_library.cpp:116-179`); comprueba modo, versión 6, tamaño de `RCtx` (`rc_dll.c:128-131`) y el CRC del `.text` (`code_library.cpp:208-221`). | El híbrido ya enlaza la tabla estática (`InitStaticCode` → `rc_code_init`, G06). **Inferencia:** el C emitido en E26 se reutiliza con `-DRC_NATIVE` sin volver a emitirlo, como hizo `0008`; hace falta un `recomp.h` que funda el de `native` con nuestro `0004` (base local en `RC_ENTRY`, un `RC_TICKF` por bandera). | **Resuelta** (enlace) + **adaptable** (cabecera), S/M |
| **Tamaño** | — | **Medido en E88** (corrige la estimación de ~180–195 MB que había acá): con `RC_NATIVE` y la base local, el `.text` de los objetos del juego baja de 196,6 a 113,0 MB (−42,5 %). Un acceso pasa a ser una sola instrucción. **Inferencia:** el `.text` del ELF quedaría en ~133 MB. El ahorro de CPU sigue sin medir; según E48 serían ~4 ms por cuadro o más. | **Resuelta** en la PC (S6-08) |
| **Vulkan** | **Código:** plume + volk + VMA, instancia 1.2 (`plume_vulkan.cpp:4917`), superficie a cargo del anfitrión (`PLUME_EXTERNAL_SURFACE_ONLY`, `src/gpu/backend/plume/CMakeLists.txt:21`). Requiere `fragmentStoresAndAtomics` y `vertexPipelineStoresAndAtomics` (`src/gpu/backend/core/device.cpp:374-375`), y una cola gráfica + cómputo + transferencia que presente (`:205-220`). Los *shaders* se generan como GLSL y se compilan con glslang en ejecución. | NXVK declara todo lo que usa, salvo `VK_EXT_fragment_shader_interlock`; `native` tiene la alternativa con `imageAtomicCompSwap` para la sombra. La superficie es `vkCreateViSurfaceNN` sobre `nwindow`, como en Dekopon (`vk_platform.cpp:212-216`). volk pasa a `volkInitializeCustom(vk_icdGetInstanceProcAddr)`, sin `dlopen`. | **Resuelta en la consola** (E91, el 29 de noviembre):<br>• D24S8 y D32S8, como destino y para muestrear;<br>• todas las *features* que pide `native`, y `nullDescriptor`;<br>• la familia de cola 0, que dibuja, calcula, transfiere y presenta en VI;<br>• `present_wait`/`present_id`, que miden la pantalla real;<br>• FIFO, MAILBOX e IMMEDIATE.<br>Falta `fragment_shader_interlock`, como se esperaba. plume crea su dispositivo sin apagar nada (`masked: none`). |
| **Swapchain** | FIFO, MAILBOX o IMMEDIATE; `minImageCount + 1` (`src/swapchain/policy.cpp:29-94`) | El WSI de NXVK tiene 3 imágenes fijas (`wsi_switch.c:53,83-84`) | **Resuelta**, S |
| **Audio** | El DSP da 32 728 Hz; `StreamSink` y `DriftController` no dependen de SDL (`src/audio_out/audio_out.h:44-130`) | `audio_core/horizon_audio_out.cpp` de Dekopon (`audout` a 48 kHz, hilo en el núcleo 1) | **Adaptable**, S. Remuestrear 32 728 → 48 000. |
| **Entrada** | `LiveInput` (`src/input_live`) y el mapeo táctil de `src/screen_layout` no dependen de SDL | `citra_switch/input.cpp` de Dekopon (`PadState`, `hidGetTouchScreenStates`, giroscopio) | **Adaptable**, S |
| **Archivos** | Una carpeta preparada por `tools/native/prepare_game.py`: `exheader.bin`, `code.bin`, `romfs.bin`, `update_romfs.bin`, `icon.bin` (`src/loader/loader.cpp:96-97`, `src/services/fs/fs_state.cpp:131-133`), más `--user` para partidas y ajustes. No lee el `.3ds` ni el `.cia`. Usa `pread` desde 2 hilos, `std::filesystem` y `fsync`. | `sdmc:/`. Dekopon emula `pread` con `lseek` + `read` (`common/file_util.cpp:1482-1523`), que no es seguro entre hilos. | **Adaptable**, S–M. **Pendiente:** `fsync` de carpetas, `std::filesystem` sobre newlib y el límite de 4 GiB de FAT32. |
| **Red** | Ninguna: `soc:U` modela una máquina sin red (`src/services/soc/soc_u.cpp`); las salas son la fase N4 | — | No aplica |
| **Anfitrión** | La app de SDL3 es interfaz; el runtime pide `InputSource`, `AudioSink`, `gpu::Gpu` y `Runtime::Boot` (`include/mh4n/host.h:62-90`, `runtime.h:104`) | No hay SDL3 para la Switch. **Inferencia:** un anfitrión propio sobre libnx con las piezas de Dekopon, fuera de `native/`. | **Nueva**, M (~800–1500 líneas) |
| **Cadena de herramientas** | CMake 3.25, C11/C++20, bibliotecas con `WHOLE_ARCHIVE`, clang en upstream; terceros vendidos (`native/THIRD_PARTY.md`: plume, volk, VMA, glslang 16.6.0, fmt, xxHash…) | GCC 15.2 cubre C++20; Dekopon ya compila glslang para la Switch | **Adaptable**, M. **Pendiente:** diferencias de GCC frente a clang. |

## El *renderer*

| Rasgo | `native` (`4115c4e`) | Dekopon con nuestros parches |
|---|---|---|
| Origen | `src/gpu/fragment/generator.cpp:1` y `lighting/lighting.cpp:1`: *Derived from Azahar glsl_fs_shader_gen.cpp* @ `5f3306d`. GLSL → glslang, con *ubershader* y modo especializado; agrega el gas. | SPIR-V directo (`spv_fs_shader_gen.cpp`) |
| Redondeo del TEV | `byteround` de color y alfa en cada etapa (`generator.cpp:250-264`) | Sin el de color por etapa, con el de alfa (E85: ~−4 ms a 3×, 461 MHz) |
| Multiplicación del VS | `sanitize_mul` con 3 pruebas de NaN (`src/gpu/shader/glsl_decompiler.cpp:1044-1054`) | `fmulz` (E56, E57) |
| Iluminación | *Geometry shader* fijo de Azahar y `normalize` del cuaternión (`lighting.cpp:297-301`, `:700-800`) | Normal y tangente por vectores, sin GS (E59) |
| Lectura del destino | `FeedbackCopy`, una copia por dibujo que lo lee | `VK_EXT_attachment_feedback_loop_layout` (E81: −2,4 ms) |
| Caché de superficies, escalado | No existen (N2-15) | La de Azahar; la pantalla de abajo a escala 1 desde 3× (E73–E75) |
| Disposición de pantallas | `src/screen_layout`: `Overlay` (táctil en un rectángulo con recorte, más vistas de partes de la de abajo encima), `Stacked`, `Single` y `Side`, con su compositor (`src/present/compositor.cpp`) | Los layouts de Azahar |

**Inferencia.** Sin nuestros cambios, el *renderer* de `native` cuesta por píxel lo mismo que el de Azahar o más. Lo único que puede ahorrar frente al híbrido es el sobrecosto de emulación fuera de los dibujos, ~3–4 ms a 3× y 307 MHz según ADR-004. Para llegar a la par hay que portar E56, E59, E81 y E85 a su generador (S/M cada uno). La pantalla única dibujada por el juego (Heavenfall) no está en `native`. Lo que `native` sí aporta a la interfaz de una pantalla es `Overlay` con sus recortes y el compositor.

## Para la prueba B

- **En la PC, el único runtime nativo que dibuja el juego es 4u-native 1.0.2**, el de E66/E67. La rama `native` sólo corre sin imagen.
- **La captura MGPU** de `native` (`docs/native/mgpu-format.md`) reproduce el mismo flujo de comandos y mide `gpu_ms` por cuadro con `mh4n_capture_player`. Pero no hay una GPU de Azahar en el reproductor, y el *renderer* de `native` no tiene caché de superficies. Adaptarlo es L: no es el primer paso.
- **En la consola**, el NRO del perfilador ya separa la GPU por pasada (`mh4g-gpu-rt`), y `--ab-states` reproduce los *shaders* de `native`: GS de cuaterniones, la regla de la PICA, el redondeo por etapa (corte 4096) y la copia de retroalimentación. Ver el [protocolo](../testing/s6-prueba-b-reloj-fijo.md).

## Riesgos principales

1. **Upstream incompleto y quieto.** Lo que falta para jugar (N2b-09, N2-15, N2-16, N2-20, N2b-12/13) es lo más caro, y upstream no publica nada desde el 6 de noviembre. Escribirlo aquí arriesga divergir si upstream lo publica después.
2. **La X1 no es un Ryzen.** Los presupuestos de upstream (D15, D19: 120 FPS) son de PC. glslang en ejecución, el *ubershader*, la sombra sin *interlock* y ~8 hilos compiten por 3 núcleos A57 a ~1 GHz.
3. **Un solo presupuesto de 3189 MiB** para la memoria del invitado, el respaldo de la ventana, 240 MiB de pilas, el NRO, VMA y los *pipelines*. Exige el modo aplicación, como el híbrido.
4. **La ventana plana no perdona:** una página que el juego toque sin estar mapeada termina el proceso, igual que en upstream.
5. **Parches permanentes sobre upstream** (`fiber.cpp`, volk, plume, el anfitrión de memoria) que hay que rebasar con cada avance de `native`.
