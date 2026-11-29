# 4u-native, auditoría de la fuente para la etapa 2 de ADR-005

Auditoría del 29 de noviembre de 2026 (S6-04), con el OK del director para clonar. Sucede a la [primera auditoría](4u-native.md), que miró *hooks* y límites, no el *renderer*. Cada hallazgo indica su tipo:
- **Código:** lectura de fuentes de la revisión citada (`fichero:línea @cd1b36ed` para 4u-native, `@4115c4e` para `native`).
- **Documentación:** lo que declaran los mantenedores.
- **Inferencia:** consecuencias para este proyecto.
- **Pendiente:** pruebas o consultas que todavía tiene que hacer este proyecto.

Nada se ejecutó, compiló ni instaló de 4u-native. Se leyó como datos no confiables. No se copió código al repositorio.

## Revisiones y método

| Referencia | Revisión | Uso |
|---|---|---|
| `khorne-hub/4u-native`, v1.0.2 | `cd1b36ed502c4a457497ee457ab64ebeae220bb4` (20 de noviembre), clonado en `upstream/4u-native` (ignorado por Git), cabeza suelta | Fuente auditada. Se pudo alcanzar el commit exacto. Después se completó el historial sin descargar contenido (`--filter=blob:none --unshallow`): 16 commits, **todos de un solo autor, khorne-hub**, del 8 al 20 de noviembre. |
| MH4UltimateDC `native` | `4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f` (6 de noviembre), `upstream/MH4UltimateDC-native` | Referencia. Es la punta de la rama `native` en GitHub el 29 de noviembre. |

**Método.** Para cada fichero de `mh4n/` de 4u-native se buscó su ruta en `native` a `4115c4e` (`mh4n/native/` ↔ `native/`, `mh4n/port/` ↔ `port/`, `mh4n/tools/` ↔ `tools/`, `mh4n/config/` ↔ `config/`), se comparó con `cmp` y, si difiere, con `git diff --no-index --numstat` (+ es lo que 4u-native agrega, − lo que quita). Las líneas son de `wc -l`. Los números son de esta lectura, no de una herramienta de autoría.

## Procedencia por módulo

`I` idéntico, `M` modificado (+/− líneas de 4u-native contra `native`), `A` agregado (líneas del fichero nuevo). Los ficheros que sólo existen en `native` (95: `tools/native/`, `native/tools/spike_1b/`, `port/azahar/azahar.patch`, README de `port/`, `tools/ghidra/` y otros) no están en `mh4n/`.

| Módulo (`mh4n/…`) | I | M | A | Lectura |
|---|---|---|---|---|
| `tools/` (recompilador, `build_game.py`) | 34 | 7 (+936/−85) | 13 (2756) | **Código:** `recomp/arm.py`, `thumb.py`, `emit.py`, `insn.py` idénticos (ver [auditoría previa](4u-native.md)). Agregados: `tools/android/` (constructor para el teléfono), `onescreen_table.py`, `pc_build.py`, `pica_native.py`, `romfs_image.py`, `game_version.py`. |
| `config/` | 14 | 4 (+29/−8) | 3 (3693) | Agregados `onescreen.json` (3369), `port_addresses.txt`, `shifts/usa_v010.txt`. Direcciones, no código del juego. |
| `native/src/gpu/` (el *renderer*) | 69 | 84 (**+14 976/−3506**) | 33 (**5677**) | **Código:** 27 973 → 44 002 líneas de `.cpp/.h` (+16 029). Detalle en la sección siguiente. |
| `native/src/` otros (núcleo, servicios, DSP, red) | 254 | 83 (+5150/−520) | 38 (9257) | Agregados: `net/` (salas, ENet, 4441), `cheats/` (Gateway, 1278), `mods/`, `applets/applet_frontend`, `services/nwm/uds_*`, `services/fs/dlc_titles`, `platform/` (nombres de monstruos y armas, *netsync*). `display_mem.cpp` 204 → 747. |
| `native/include/mh4n/` | 11 | 11 (+368/−33) | 9 (1045) | `present.h` +141 (imágenes compartidas), `gpu.h` +28. |
| `native/tests/` | 95 | 33 (+3827/−6298) | 14 (4845) | **Código:** los tests del *renderer* se **recortan** (p. ej. `gpu_shadow_test.cpp` +683/−1875, `gpu_lighting_test.cpp` +555/−1693). **Inferencia:** menos cobertura que `native` en el *renderer* que se tomaría. |
| `native/third_party/` | 187 | 6 (+214/−11) | 64 (98 006) | Agregados: Basis Universal (transcodificador y Zstandard), ENet y 12 parches de plume (`13`–`24`, 567 líneas de `.diff`). |
| `native/app/`, `native/runner/` | 32 | 4 (+384/−56) | 0 | Casi idénticos. |
| `port/src/` (*hooks* del juego) | 14 | 6 (+2837/−160, `hooks.cpp` +2705) | 16 (4991) | Agregados: `onescreen.cpp`, `onescreen_table.h`, `hunt_aids`, `weapon_tree*`, `gather`, `presence`, `swkbd_bridge`, `game_addr.h`, `game_shifts.h`. |
| `port/app/`, `port/tests/` | 157 | 6 (+32/−12) | 0 | Casi idénticos. |

**Código.** `mh4n/README.md` dice que viene de `native` `4115c4ec`. `native` no tiene nada más reciente: ninguna de sus ramas públicas (`native`, `main`, las `claude/*` y `batch/*` revisadas) tiene `native/src/gpu/pipeline/`.

**Inferencia (la que importa para ADR-005).** El primer commit de 4u-native (0.1.0, 8 de noviembre) ya trae `native_gpu.cpp` con 7008 líneas contra 1496 de `native`, y `gpu/pipeline/` completo. No hay historial anterior. Todo lo que `native` no tiene es, por git, de khorne-hub; ninguna rama pública de upstream lo contiene. Esto responde la condición 3 de ADR-005 (¿el *renderer* viene de upstream y no lleva §7?): **no viene de upstream publicado, y sí cae bajo los cambios "hechos al runtime en `mh4n/`"** de la sección 7. **Pendiente:** si khorne-hub lo derivó de trabajo no publicado de upstream, el repositorio no lo muestra.

### Atribución y licencias por fichero

- **Código** (`mh4n/native/src/gpu/**`): ningún fichero lleva el nombre khorne-hub. Los 71 ficheros del *renderer* que derivan de Azahar llevan la cabecera de `native` (`Derived from Azahar … @5f3306d`, *Copyright Citra Emulator Project / Azahar Emulator Project*, GPL-2.0-or-later, algunos GPL-3.0-or-later, usados bajo GPL-3.0-or-later). Los ficheros nuevos siguen esa convención: `scaled_screens.h:1` "Written for this package: nothing is copied from Azahar here", `caching_provider.h:3` "Written for N2-16 from the design: nothing is copied from Azahar here", `shared_images.h:1` "written for this repository". **Inferencia:** la autoría de khorne-hub en `mh4n/` sólo se prueba por la diferencia con `native` y por git, no por cabeceras.
- **Código:** el nombre khorne-hub aparece en `ADDITIONAL-TERMS`, `app_native/settings_panel.cpp` (10), `settings_locale.h` (6), `pc/pc_launcher.cpp` (2), `pc/pc_updates.cpp` (2), `android/.../Notices.java` (8), `pc/MH4U.rc`, `pc/README.txt`. Es decir, en la interfaz de créditos y no en el runtime.
- **Código** (`mh4n/native/THIRD_PARTY.md`): +40/−18 líneas respecto de `native`. Registra las piezas agregadas (Basis Universal, ENet, parches de plume, ficheros derivados de Azahar nuevos como `ir_device.cpp`, `net/*`, `cheats/*`, `applet_frontend.h`). No registra el *renderer* agregado como obra de khorne-hub.

**Términos de la sección 7, `ADDITIONAL-TERMS` @cd1b36ed (cita corta).**
- Alcance: "That material is the app (app_native/ and android/) and the changes made to the runtime in mh4n/ for this port. The terms don't apply to code by others".
- a) Atribución (§7 b): quien distribuya la obra "or a work based on it, in source or binary form, modified or not, must keep these notices as they are": los créditos que la app muestra al abrirse, su página "Credits & Licenses" con el nombre "khorne-hub" y la página oficial `github.com/khorne-hub/4u-native`; el fichero `ADDITIONAL-TERMS`; y las secciones "Credits" y "License" de `README.md` y `README.es.md`.
- b) Origen (§7 c): "A modified version must be marked as changed: in its name, in its credits and wherever it is offered. It must not be presented as the official version, or as made or endorsed by khorne-hub."
- c) Nombres (§7 e): no da derecho al nombre "4u-native" ni al del autor para nombrar o promocionar una versión modificada, salvo para indicar el origen.
- Cierre: dar la licencia, los términos y "the complete corresponding source code, or a written offer of it (section 6)".

**Otras licencias** (`THIRD_PARTY_NOTICES`, `mh4n/native/third_party/`): plume, volk, VMA, {fmt}, ENet, SDL3 y Dear ImGui (MIT); xxHash (BSD-2); inih y glslang (BSD-3 y otras); Vulkan-Headers (Apache-2.0 o MIT); Basis Universal (Apache-2.0 con `NOTICE`; Zstandard BSD-3); AMD FSR 1 (MIT, `app_native/fsr1.cpp`); libadrenotools (BSD-2, `app_native/third_party/`); libsecp256k1 (MIT); archivos de sistema abiertos (GPL-2.0-or-later, fuentes Montserrat OFL-1.1 y Unifont GPL con excepción). Single-screen: la disposición es de Heavenfall (popzol y BlitzWOLF, GPL-3.0, `config/onescreen.json`, `onescreen_table.h:1-3`); el mod de jM5557 no es parte del proyecto.

## Qué dibuja el juego en 4u-native

| Pieza | Dónde y tamaño | Autoría | Supuestos de plataforma |
|---|---|---|---|
| **Escalado de resolución** (equivalente parcial a N2-15) | `gpu/native/native_gpu.cpp` 8488 líneas (+7714/−722 contra `native`, 7008 en el primer commit), `native_gpu.h:37-70`, `scaled_screens.h` (107), `display_mem.cpp` (747). | Agregado por khorne-hub. | Genérico. Un solo factor `--scale N` (`kMaxScale = 10`, `native_gpu.h:114`) para todos los destinos de dibujo, salvo mapas de sombra a 1 (`native_gpu.cpp:2149`). |
| **Caché de superficies** (N2-15) | **No existe.** `native_gpu.h:37` sigue diciendo "RENDER TARGETS (replaced by N2-15's surface cache)" y `:80` "WHAT IS NOT HERE: … N2-15's surface cache". | — | **Código:** el modelo es otro. La memoria del invitado sigue siendo la verdad a 1×; cada destino se carga desde ella y se escribe de vuelta con *readback*, por filas de tiles; sólo una textura que es exactamente un destino lo muestra directamente (`--target-textures`). Una textura que cubre sólo parte de un destino se decodifica a 1× (`scaled_screens.h:7-16`). Sólo el nivel 0 de cada textura (`native_gpu.h:61-64`, contador `texture_levels_missing`). |
| **Caché de *pipelines*, *ubershader*, compilación en segundo plano** (N2-16) | `gpu/pipeline/` 1838 líneas (`caching_provider.cpp` 1274, `key_codec.cpp` 207, `files.cpp` 172), `provider_select.*`, `pipeline_builder.cpp` 468 (+368/−19 contra 119). | Agregado por khorne-hub. | Lista de claves, copia del binario del controlador y almacén de SPIR-V por *hash* del GLSL (`caching_provider.h:20-45`); *workers* = la mitad de los núcleos (de 2 a 5) menos uno, o sea de 1 a 4 (`caching_provider.cpp:356-358`); un solo *ubershader* a la vez (un Exynos tardó más de 20 s y 1 GB por cada uno). Lectura de `/proc` para el límite de mapeos de memoria, sólo en Linux (`caching_provider.cpp`, 12 condicionales de plataforma). |
| **Integración del fragmento** (N2-20) | `gpu/fragment/` 5966 → 6087 líneas (+1732/−1610 en 23 ficheros); `generator.cpp` +132/−104, `shadow.cpp`, `proctex.cpp`, `lighting.cpp` 904 → 595 (la parte del GS pasa a `lighting/fixup.cpp`, 202, agregado). `native/compose.cpp` 432 → 650. | Agregado y modificado por khorne-hub. | Sin supuestos de plataforma. `--lighting-fixup vs` hace la corrección del cuaternión en el vértice, sin GS (`fixup.h:15-19`: por defecto en Mali, "17 ms of a Moto g06's frame"). |
| **El *renderer* como GPU del runtime** (N2b-12/13) | `native_gpu.cpp` se registra por `mh4n/registry.h` (idéntico) como `--gpu native`; `display_mem.cpp` +545 (pantallas escaladas y compartidas); `present.h` +141 (`SharedPicture`, `TargetLayout`, `Win32SharedMemory`); `runtime.cpp` +90. | Agregado por khorne-hub. | `shared_images.cpp` (598) usa AHardwareBuffer (Android) o memoria compartida NT (Windows): 19 condicionales. |
| **Presentación** | **Documentación y código:** no es la de `native`. El *renderer* dibuja en imágenes compartidas y la app las muestra con **OpenGL**: EGLImage sobre SDL3 en Android (`shared_screens.h:1-8`), `GL_EXT_memory_object_win32` en PC (`pc_screens.cpp:1-12`; README: "The window itself is drawn with OpenGL"). Esto confirma la nota de S4-07. `swapchain/` y `present/compositor` (Vulkan, de `native`) están en el árbol, idénticos, y la app no los usa. | `shared_screens.cpp` 2044, `pc_screens.cpp` 826: khorne-hub. | OpenGL ES 3.x o GL de escritorio, SDL3, EGL, `nativewindow`: sólo Android/Windows. |
| **Escalado rápido** ("Fast scaling") | Una opción de la app (`FastTopScreen`, `settings_panel.cpp:3646`): el filtro de escalado del GL para la pantalla de arriba. Ni una línea del *renderer*. | khorne-hub. | GL ES. |
| **FSR 1** | `app_native/fsr1.cpp` 319, GLSL ES 3.00 (EASU y RCAS), copiado de AMD FidelityFX con las constantes de la versión de MHGU (`fsr1.cpp:13`). | AMD (MIT) + khorne-hub. | GL ES (`texelFetch` en vez de `textureGather`). Se reescribiría para Vulkan. |
| **Generación de cuadros** | `app_native/frame_gen.cpp` 806, GL ES 3.1: pirámide de luma, búsqueda de movimiento, fusión; no deforma el HUD (`frame_gen.cpp:1-32`). "the project's own design and code, the same as MHGU's runtime/nvn/vulkan/framegen.c". | khorne-hub. | GL ES 3.1. **Inferencia:** el proyecto hermano MHGU (`khorne-hub/gu-native`) tiene un camino `nvn/vulkan`; no se auditó (**Pendiente**, otro repositorio). |
| **Anti-aliasing** | `port/src/hooks.cpp:102,173,840,4091`: la opción `antialiasing` activa o desactiva la bandera del propio juego (`mFSAA_2D`). No hay MSAA ni FXAA en el *renderer*. | khorne-hub. | Ninguno. |
| **Pantalla única** | Lado del juego: `port/src/onescreen.cpp` 667, `onescreen_table.h` 1261 (generado por `tools/onescreen_table.py` a partir de `config/onescreen.json`, 3369 líneas, y de los *layouts* del juego del jugador) y `second_screen.cpp` 398 (pantalla secundaria del dispositivo). Mueve grupos de la GUI del juego a la pantalla de arriba por un campo del grupo (`onescreen.cpp:1-17`); "Nothing is read from or written to the game's files". El compositor y `Overlay` son los de `native` (`screen_layout/`, `present/`, idénticos). | khorne-hub, con la disposición de Heavenfall (GPL-3.0). | Ninguno en el *renderer*. |
| **Pantalla ancha** | Ya está en `native` (`port/src/hooks.cpp`, 83 menciones) y 4u-native sólo la amplía (114). | Upstream. | Ninguno. |
| **Texturas HD** | `hd_textures.cpp` 514, `ktx2.cpp` 221, Basis Universal (Apache-2.0). | khorne-hub. | `std::thread`, `/proc`, memoria del sistema. |
| **Lo propio de Android** | `gpu_driver.cpp` (libadrenotools), `perf_hint.c` (ADPF), `thread_place.c`, `display_vsync.cpp` (Choreographer), `android_main.cpp` 1691. | khorne-hub. | Sólo Android. No se necesita: la capa de plataforma de Horizon (etapa 1) ya existe. |

**Inferencia.** Lo que 4u-native tiene y `native` no es el cuerpo del *renderer* integrado (~16 000 líneas netas en `gpu/`), pero **no tiene una caché de superficies al estilo de Azahar**: la ahorra con *readback* y recarga por filas. Esto vale en N1 y N2 por igual: si ADR-005 espera una caché de superficies, ninguna de las dos se la da ya hecha.

## Encaje con NXVK y la X1

Contra las medidas de E91 ([s6-10-vkprobe.md](../testing/s6-10-vkprobe.md): D24S8 y D32S8, todas las características de `native`, `nullDescriptor`, `present_wait`, sin `fragment_shader_interlock`, la cola 0 presenta).

| Requisito del *renderer* | **Código** | Lo que ofrece NXVK | Lectura |
|---|---|---|---|
| Interlock de fragmento | Opcional: el `Cap::Interlock` apagado usa el camino atómico (`device.cpp:139`, `policy.cpp:14`) | Ausente | Igual que `native`: la sombra sin *interlock*. **Pendiente:** que `shadow.cpp` (+283/−244) conserve ese camino; un cambio ahí no se ve sin ejecutarlo. |
| D24S8 | `ChooseFormat` cae a D32S8 | Ambos | Sin cambio. |
| BC7, `logicOp`, GS, índice `uint8`, borde personalizado | Todos opcionales por máscara de capacidades (`rhi.h:156-176`) | Todas las de `native` | Sin cambio. |
| Semáforos de línea de tiempo | Sólo con Vulkan 1.2 (`device.cpp:574-576`); si no, camino alterno | **Resuelto** (E91): NXVK da Vulkan 1.4.354 y `timeline_semaphore`; plume lo activa (`rhi timeline: true`) | Sin cambio contra `native`. |
| Imágenes compartidas con otra API | Opcional (`device.cpp:553-562`, `MH4N_NO_SHARED_IMAGES`); si falta, el *renderer* sigue con la copia "upright" | No hace falta en Horizon: se presenta con `swapchain/` de `native` | Se descarta `shared_images.cpp` y la app GL. |
| Prioridad global de cola, `load_store_op_none`, `present_id` | Opcionales (parches 17, 19) | Sin la primera | Sin cambio. |
| Parches de plume 13–24 | UBO dinámicos, área de render, claro como *load op*, cola de transferencia implícita (parche 21) | — | **Pendiente:** aplicar y probar sobre NXVK; son cambios locales de plume, con la misma carga que los 12 de `native`. |
| Compilación de *shaders* | glslang en ejecución con almacén de SPIR-V (`--no-spirv-cache`: "glslang for every shader") | glslang compila en la X1 | Con 3 núcleos A57, el primer arranque con la lista de claves vacía compila todo en 1 *worker* (3 núcleos: clamp(1, 2, 5) − 1 = 1). **Inferencia.** El almacén en la SD evita repetirlo. |
| Memoria | Presupuestos por memoria del dispositivo (`memory_budget.cpp`, `process_memory.cpp` por `/proc` o Win32) | Un presupuesto de 3189 MiB | Hay que reescribir la lectura de memoria para Horizon (S). |
| Hilos | Hilo del *renderer*, 1–4 de *pipelines*, uno de guardado, 1–2 de decodificación asíncrona, decodificación de texturas por filas (`decode.cpp:73`), HD | 3 núcleos A57 | **Inferencia:** compiten por 3 núcleos; hay que fijar los topes (M). |
| Camino de CPU | Vértices con GS o aún sin *pipeline* se sombrean en la CPU (`cpuvertex/` 4727 líneas) mientras se compila | A57 a ~1 GHz | **Inferencia:** caro en la X1; el modo `--lighting-fixup vs` lo evita para la iluminación. |

**Mejoras del híbrido, cuáles tiene.**

| Mejora | En 4u-native | Evidencia |
|---|---|---|
| `fmulz` (E56) | **No.** Conserva `sanitize_mul` con pruebas de NaN | `glsl_decompiler.cpp:664` |
| Normal y tangente por vectores, sin GS (E59) | **Parcial, otro mecanismo:** corrección del cuaternión en el vértice (`pull_fixup`), sin GS; sigue normalizando el cuaternión | `fixup.h:15-19`, `lighting.cpp` |
| Quitar el redondeo del TEV por etapa (E85) | **No.** Conserva `byteround` en cada etapa. Agrega una optimización exacta: no redondea de nuevo un valor ya redondeado | `generator.cpp:233,547-552` |
| Bucle de retroalimentación (E81) | **No.** Conserva `FeedbackCopy` y la copia gemela | `rhi.h:1002`, `native_gpu.h:58` |
| Pantalla de abajo a escala 1 (E73–E75) | **No.** Una sola escala para todos los destinos | `native_gpu.cpp:2149,6303` |
| Pantalla ancha, cámara, HUD | Sí (upstream y ampliado) | `hooks.cpp` |

**Inferencia.** Las cinco mejoras que la etapa 2 necesita portar son las mismas en N1 y en N2.

## Esfuerzo y riesgo, N1 contra N2

Tallas S/M/L/XL como las de `native` (`docs/native/STATUS.md`: N2-15 L, N2-16 L, N2-20 M, N2b-09/12/13 M cada una).

| | N1: escribirlo sobre `native` | N2: tomar el *renderer* de 4u-native |
|---|---|---|
| Qué es | ~16 000 líneas netas de *renderer* integrado (`native_gpu`, caché, proveedor, `display_mem`, `present.h`), más sus pruebas; reescribir lo que 4u-native ya hizo, o apoyarse en sus ideas. | Traer `gpu/` y los cambios de `display_mem`, `present.h`, `runtime.cpp`; adaptar. |
| Evidencia del tamaño | Las seis tareas de `native` suman 2 L + 4 M según su STATUS. 4u-native las trae (sin N2-15) en su primer commit, 2 días después de la punta de `native`, pero **sin historial** que muestre el costo (**Inferencia**: no se sabe de dónde salió). | Los cambios de plataforma de `gpu/` son pocos: 71 condicionales, `shared_images`, `process_memory`, `caching_provider` y `hd_textures`. |
| Talla | **XL** (meses). Más el costo de mantenerlo solos. | **L** (semanas): adaptar a NXVK y al A57 (M), reemplazar memoria y hilos (S–M), probar los parches 13–24 (S), cumplimiento (S). |
| Lo que hay que hacer igual | Portar E56, E59, E81, E85 y la escala 1 de abajo (S/M cada uno); la caché de superficies de verdad si ADR-005 la quiere (L). | Lo mismo. |
| Riesgos | Divergir si upstream publica; todo lo que 4u-native ya resolvió en campo (PowerVR, Mali, Adreno con Vulkan 1.1, `device.cpp:439-461`; el tope de mapeos de memoria de `caching_provider.h:33-38`) se reaprende. | **Probado sólo en teléfonos y PC**, nunca en la X1. Menos pruebas que `native` (−2,5 k líneas netas). Un solo mantenedor, sin historial previo al 8 de noviembre. Cobertura de la sombra sin *interlock* sin verificar. |

**Obligaciones concretas de la sección 7 para N2** (**Inferencia**, sin revisión legal):
1. **Atribución.** Conservar `ADDITIONAL-TERMS` en el árbol y en la fuente que se entregue. Mostrar al abrir (o en una página de créditos y licencias del NRO) el nombre khorne-hub y `github.com/khorne-hub/4u-native`. Copiar las secciones "Credits" y "License" de su README tal cual en el nuestro. **Aviso:** el texto habla de los créditos "que la app muestra"; un NRO sin interfaz tendría que agregar esa página.
2. **Marcado.** Nuestra versión sale marcada como modificada en su nombre, créditos y donde se ofrezca, y no como oficial ni respaldada por khorne-hub. La GPL (§5) pide además avisar de los cambios y su fecha.
3. **Nombre.** No usar "4u-native" ni "MH4U for Android"; sólo nombrar el origen en los créditos. "MH4 Genesis" no choca.
4. **Fuente.** Entregar o prometer por escrito la fuente completa de lo que se distribuya (GPL §6), bajo GPL-3.0-or-later. Compatible con `native`, cuyo alcance ya es GPL-3.0 o posterior (PLAN §18).
5. **Privacidad (PLAN §18).** No hay conflicto: 4u-native también deja el código del juego fuera ("it must not be shared") y las cachés de *pipelines* y de SPIR-V viven en la carpeta del jugador, no en el repositorio. Dos cuidados: `onescreen_table.h` (1261 líneas) se genera de los *layouts* del juego de quien lo corre y se versiona en 4u-native; aquí debería generarse en local y no entrar al repositorio. `config/port_addresses.txt` y `shifts/` son direcciones, no código. **Pendiente:** pasar `tools/check_no_game_data.py` (idéntico en ambos árboles) sobre lo que se traiga.

## Para S6-12

Hechos para la decisión; no la toman.

1. **El *renderer* de 4u-native no viene de upstream publicado.** Es lo que `native` no tiene (`gpu/` pasa de 27 973 a 44 002 líneas: +16 029 netas), todo por git de khorne-hub desde el primer commit, sin cabecera de autor. Cae bajo los términos de la sección 7 del `ADDITIONAL-TERMS`, que enumera "los cambios hechos al runtime en `mh4n/`". La condición 3 de ADR-005 (N1 y N2 se vuelven lo mismo) **no se cumple**.
2. **No da la caché de superficies ni los niveles de mip.** Da escalado por destinos con *readback*, sólo el nivel 0 de las texturas y un solo factor para todas las pantallas. Si el objetivo es "como Azahar", ni N1 ni N2 lo traen hecho.
3. **No trae ninguna de las mejoras del híbrido.** E56, E81, E85 y la escala 1 de abajo faltan; E59 tiene un equivalente parcial (`--lighting-fixup vs`). El trabajo de portarlas es el mismo en N1 y N2.
4. **Sí trae lo que `native` dejó en `todo`:** caché y lista de *pipelines*, *ubershader* y compilación en segundo plano, las pantallas escaladas, el registro como GPU del runtime. Eso es lo que separa **L** (N2) de **XL** (N1).
5. **Lo propio de teléfono y PC se descarta limpiamente:** la presentación por OpenGL, FSR 1, la generación de cuadros, el escalado rápido, el controlador propio y toda la app (`app_native/`, `android/`). La presentación en Horizon sale de `swapchain/` y `present/` de `native`, idénticos en ambos árboles.
6. **Lo que no se sabe y sólo la consola dirá:** si NXVK sostiene los parches 13–24 de plume; el costo del camino de CPU y de glslang en los 3 núcleos A57; si la sombra sin *interlock* sigue entera en el *renderer* modificado; los tiempos por cuadro, que 4u-native sólo da en teléfonos (S25 Ultra 120 FPS; Moto g06 ~30 FPS).
7. **Obligaciones de la sección 7:** atribución, marcado, nombre, fuente (5 puntos de arriba). Ninguna choca con la privacidad de PLAN §18.
8. **No se contactó a khorne-hub** ni a upstream. Si la decisión toma N2 y el director quiere confirmar el alcance de la sección 7 con el autor, es una decisión del director.
