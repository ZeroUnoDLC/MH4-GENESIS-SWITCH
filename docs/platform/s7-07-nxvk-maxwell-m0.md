# S7-07 M0: lo que NXVK hace con la GM20B (FP16, ZCULL, memoria, profundidad temprana)

Estudio de sólo lectura del 9 de diciembre de 2026. NXVK `a5841f80` (Mesa 26.2.2, NVK + NAK, puerto a Switch), leído en `/work/nxvk` del volumen `mh4g-g03`. Contexto: [la palanca Maxwell](../research/s7-07-palanca-maxwell.md) §3, fila M0. No hubo cambios de código, ni compilaciones, ni corridas en la consola.

Marcas: **[V]** verificado contra el código o contra un registro de la consola; **[I]** inferido; **no encontrado** quiere decir que se buscó y no está. Los ficheros de NXVK se citan desde `src/nouveau/`. `switch/` es la capa propia del puerto (`/work/nxvk/switch`).

## Resumen

| Pregunta | Respuesta | Evidencia (fichero:línea) |
|---|---|---|
| (a) ¿NAK genera FP16 empaquetado en SM50/53? | **No.** NAK no tiene codificador de `HADD2`, `HMUL2`, `HFMA2`, `HSET2`, `HSETP2` ni `HMNMX2` para SM50. Toda la aritmética de 16 bits se ensancha a 32 antes de generar código. [V] | `compiler/nak/sm50.rs:3288-3363` (la lista de ops y el `panic!`), `compiler/nak_nir.c:251-330` (el ensanche) |
| (b) ¿Cuándo enciende `shaderFloat16`? | **Sólo con SM >= 70.** En la GM20B (SM53) queda en falso, aunque la extensión se anuncia. 16-bit storage sí está encendido. [V] | `vulkan/nvk_physical_device.c:426`, `:197`, `:407-409` |
| (c) ¿Programa ZCULL? | **Sí, en el camino de la Switch.** Reserva el contexto, lo liga al canal, aloca el plano de ZCULL en la imagen de profundidad y emite los métodos `SET_ZCULL*`. Que en la consola quede activo depende de lo que devuelva el *kernel* (`nvGpuGetZcullCtxSize() > 0`): no verificado. [V] el código, [I] el efecto | `vulkan/nvkmd/nvgpu/nvkmd_nvgpu_pdev.c:69-104`, `.../nvkmd_nvgpu_ctx.c:326-336`, `vulkan/nvk_image.c:1080-1095`, `vulkan/nvk_cmd_draw.c:1499-1596` |
| (d) ¿Qué clases de PTE y qué memoria? | Compresión **sólo** en asignaciones dedicadas y no compartidas; sin ellas, `GENERIC_16BX2` (sin comprimir). Hay **un solo *heap*** de 2304 MiB y **dos tipos**: 0 = `host-cached` (la GPU lo lee con caché), 1 = `host-coherent` (la GPU lo lee **sin** caché). [V] | `nil/image.rs:739-925` (`:828`, `:847`, `:863`, `:908`, `:918`), `vulkan/nvk_device_memory.c:171-211`, `vulkan/nvkmd/nvgpu/nvkmd_nvgpu_va.c:190-192`, `.../nvkmd_nvgpu_mem.c:271-272`, `vulkan/nvk_physical_device.c:1646-1669`, `artifacts/S6-10-20261128/console-1.log:280-282` |
| (e) ¿Qué decide profundidad temprana o tardía? | El *shader* manda bits en el SPH (`KILLS_PIXELS` si hay `discard`/`demote`; `OMAP_DEPTH` si escribe `gl_FragDepth`) y NVK manda `SET_API_MANDATED_EARLY_Z` sólo si el *shader* declara `early_fragment_tests`. La decisión final es del hardware. [V] los bits, [I] la regla | `compiler/nak/sph.rs:225`, `:442-445`, `:547`, `:563-564`, `compiler/nak/from_nir.rs:3004`, `:3033-3046`, `compiler/nak/api.rs:189`, `vulkan/nvk_shader.c:955-956`, `:965-968` |
| (f) ¿Estadísticas de NAK por `VK_KHR_pipeline_executable_properties`? | **Sí.** NVK las expone (instrucciones, ciclos estáticos, warps por SM, *spills*, *fills*, GPRs, tamaño de código), y el volcado de la consola anuncia la extensión. Falta que nuestro código pida la característica y la captura. [V] | `vulkan/nvk_physical_device.c:177`, `:541`, `vulkan/nvk_shader.c:1397-1510`, `artifacts/S6-10-20261128/console-1.log:82` |

## (a) FP16 empaquetado en SM50/53

**Respuesta: no hay FP16 empaquetado en SM53. NAK lo baja a FP32.** [V]

- El IR de NAK sí tiene las ops: `OpHAdd2`, `OpHSet2`, `OpHSetP2`, `OpHMul2`, `OpHFma2`, `OpHMnMx2` (`compiler/nak/ir.rs:3353`, `:3380`, `:3414`, `:3454`, `:3583`, `:3613`). Se codifican para SM70 (`compiler/nak/sm70_encode.rs:1234`, `:1268`).
- Para SM50 **no hay** `impl SM50Op` de ninguna de las seis. La lista de ops de SM50 (`compiler/nak/sm50.rs:3288-3363`) no las nombra, y termina en `_ => panic!("Unhandled instruction {}", $op)` (`sm50.rs:3363`). `rg` de `HAdd2|HMul2|HFma2|HSet2|HMnMx2` en `sm50.rs` sólo da el cuadro de latencias (`sm50.rs:28-33`).
- Lo mismo vale para SM20 y SM32: sin codificador (`sm20.rs`, `sm32.rs` sólo tratan `SrcType::F16` como tipo de fuente, `sm32.rs:2497-2498`, `sm20.rs:2188-2189`).
- **El ensanche.** `nak_nir.c` corre `nir_lower_bit_size` con `lower_bit_size_cb` (`compiler/nak_nir.c:251`, llamada en `:1644`). Las ops float de 16 bits sólo se dejan en 16 si `nak->sm >= 70` (`:299`); `fexp2`, `fsin`, etc. si `sm >= 73` (`:312`); `fmin`/`fmax` si `sm >= 80` (`:318`). Todo lo demás de 8 o 16 bits se sube a 32 (`:329-330`).
- Las conversiones sí existen en SM50: `OpF2F` acepta 16 y 32 bits (`sm50.rs:1756-1798`, el ancho va en los bits 8..12). Por eso leer o escribir `f16` desde memoria funciona: se convierte y se calcula en 32.
- El único sitio que emite `OpHAdd2` fuera del traductor es `legalize.rs:279` (`copy_alu_src_and_lower_fmod`, para fuentes `F16`). Con el ensanche no debería llegar nunca a SM50. [I]
- `from_nir.rs` sí produce `HAdd2/HFma2/HMul2` (`from_nir.rs:982`, `:1150`, `:1255`, `:1361`), pero sólo llegan si el NIR conserva el 16 bits, y en SM53 no lo conserva.
- Las opciones de NIR piden `vectorize_vec2_16bit: true` (`compiler/nak/api.rs:191`) para todos los SM. El `nir_lower_alu_width` y `nir_opt_vectorize` (`nak_nir.c:198-199`) usan un filtro que quiere `f16vec2` en cualquier SM (`:104-140`). Pero el ensanche corre después y deshace el 16 bits en SM53. [I]
- **Lo que no se verificó:** que la GM20B ejecute `HFMA2` y compañía a doble ritmo. El contexto lo da por la especificación pública de la Tegra X1 [I]. Tampoco se verificó la codificación de esas instrucciones en SM50: no hay ningún codificador en el árbol que sirva de guía.

## (b) `shaderFloat16` y el almacenamiento de 16 bits

**Respuesta: `shaderFloat16 = info->sm >= 70`.** [V] `vulkan/nvk_physical_device.c:426`. En la GM20B, `sm = 53` (el valor sale de `chars->sm_arch_sm_version`, `vulkan/nvkmd/nvgpu/nvkmd_nvgpu_pdev.c:30`), así que **da falso**. [I] por el cálculo; el volcado no lo imprime.

- La extensión `VK_KHR_shader_float16_int8` se anuncia **sin condición** (`nvk_physical_device.c:197`). Por eso aparece en la consola (`console-1.log:98`) aunque el bit esté apagado. Anunciar la extensión no quiere decir que el bit esté encendido.
- `shaderInt8 = true` (`:427`) y `shaderInt16 = true` (`:392`), también sin condición.
- 16-bit storage: `storageBuffer16BitAccess`, `uniformAndStorageBuffer16BitAccess` y `storagePushConstant16` en verdadero para todos los SM (`:407-409`). La extensión `VK_KHR_16bit_storage` está en la consola (`console-1.log:39`). Sirve para **guardar** en 16 bits; el cálculo igual se hace en 32 (ver (a)).
- **El volcado de la consola no imprime** `shaderFloat16`: la lista `device[0].feature.*` va de `console-1.log:220` a `:263` y no lo incluye. Ni `storageInputOutput16`. Para que M1 lo vea hay que agregarlo a la línea de arranque.
- **Otros bits de *float controls* en NVK** (`nvk_physical_device.c:1027-1038`): denormales FP16 se preservan (`shaderDenormPreserveFloat16 = true`), FP32 también, y `shaderDenormFlushToZeroFloat32 = true`. Es decir, el *driver* admite ambas variantes en FP32.

## (c) ZCULL

**Respuesta: NXVK programa ZCULL en la Switch.** [V] el código. Qué pasa en la consola: [I].

1. **Información de la GPU.** `nvkmd_nvgpu_get_zcull_info` (`vulkan/nvkmd/nvgpu/nvkmd_nvgpu_pdev.c:69-104`) lee `nvGpuGetZcullInfo()` y `nvGpuGetZcullCtxSize()`. Si falta cualquiera, o algún valor es cero, sale sin ZCULL (`:74-84`). Si todo está bien, `has_zcull_info = true` (`:103`).
2. **Se puede apagar.** `NVK_DEBUG=no_zcull` salta el paso anterior (`pdev.c:165-166`, la bandera en `vulkan/nvk_instance.c:115`).
3. **Contexto del canal.** Al crear el contexto, si el tamaño es mayor que cero, aloca esa memoria y llama `nvGpuChannelZcullBind` (`vulkan/nvkmd/nvgpu/nvkmd_nvgpu_ctx.c:326-336`). Es la llamada que liga la memoria de cambio de contexto del ZCULL al canal. Si falla, el contexto no se crea.
4. **Plano de ZCULL por imagen.** `vulkan/nvk_image.c:1080-1095`: la imagen de profundidad lo recibe si:
   - es de profundidad, con `DEPTH_STENCIL_ATTACHMENT`;
   - su uso es sólo `DEPTH_STENCIL_ATTACHMENT`, `TRANSFER_SRC`, `SAMPLED` o `INPUT_ATTACHMENT` (cualquier otro bit lo anula; **`TRANSFER_DST` anula el ZCULL**);
   - no es *sparse*, ni 3D, y es `OPTIMAL`;
   - hay `has_zcull_info`.
   El plano se aloca a continuación de la imagen (`:1155-1161`) y se liga al enlazar la memoria (`:1650-1656`, `:1710-1711`). Al pasar la imagen a su primer uso se rellena con ceros, "porque el hardware mata el contexto si carga ZCULL de basura" (`vulkan/nvk_cmd_buffer.c:863-867`).
5. **Métodos de la clase 3D.** Al empezar un pase (`vulkan/nvk_cmd_draw.c:1499-1596`) emite `SET_ACTIVE_ZCULL_REGION`, `SET_ZCULL_REGION_LOCATION/ALIQUOTS`, `SET_ZCULL_STORAGE_A..D`, `SET_ZCULL_REGION_FORMAT`, `SET_ZCULL_REGION_SIZE_*`, `SET_ZCULL_CRITERION`, `SET_ZCULL_DIR_FORMAT` (`ZDIR_LESS`), `SET_ZCULL_SUBREGION*` y `SET_ZCULL_SUBREGION_REPORT_TYPE`. Antes ya había fijado `SET_ZCULL_STATS` (`:306`) y `SET_ZCULL` con `z_enable = true` (`:513-516`).
6. **Cuándo se usa en un pase.** `use_zcull` pide `has_zcull_info`, adjunto de profundidad con vista, `loadOp != NONE`, y o bien un plano de ZCULL, o bien `loadOp == CLEAR` (`nvk_cmd_draw.c:1501-1506`). Si no se usa, emite `SET_ACTIVE_ZCULL_REGION = 0x3f` (`:1595`: región inactiva). Hay un `TODO: zcull for depth-stencil` en `:1499`: sólo profundidad pura está contemplada en el comentario.
7. **El puerto lo tiene como prueba.** `switch/smoke/nvk_zcull.c` corre la misma escena con y sin `no_zcull` y compara color y profundidad (`:797-885`). Que exista no dice si pasó: no encontré su registro en este repositorio.

**Lo que falta saber** (para M1): (i) si `nvGpuGetZcullCtxSize()` devuelve algo en la consola; (ii) los bits de uso de **nuestra** imagen de profundidad (si lleva `TRANSFER_DST` o es de sólo color, no tiene plano de ZCULL, aunque `loadOp == CLEAR` igual lo activa sin plano); (iii) el formato (`nvk_vk_format_to_zcull_format`, `nvk_cmd_draw.c:1161-1172`).

## (d) Memoria: PTE y cacheabilidad

### Clases de PTE (Maxwell)

La GM20B reporta clase 3D `MAXWELL_B` (>= `FERMI_A`), así que se usa `nvc0_choose_pte_kind` (`nil/image.rs:739-751` elige la función; `:828-925` la define). [V] para la ruta; [I] que la GM20B caiga ahí (`cls_eng3d` sale de la capa de la Switch, no la leí).

| Formato | Sin comprimir | Comprimible |
|---|---|---|
| Z16 | `Z16` | `Z16_2C + ms` (`:838`) |
| D24S8 (`X8Z24`, `S8_Z24`) | `Z24S8` | `Z24S8_2CZ + ms` (`:847`) |
| D32F | `ZF32` | `ZF32_2CZ + ms` (`:863`) |
| D32F+S8 | `ZF32_X24S8` | `ZF32_X24S8_2CSZV + ms` |
| Color de 32 bits (p. ej. `R8G8B8A8`) | `GENERIC_16BX2` (`:918`) | `C32_2C` con 1 muestra (`:908`), `C32_MS*_2C` si hay MSAA |
| Color de 64 / 128 bits | `GENERIC_16BX2` | `C64_2C` / `C128_2C` |
| Color de 8 / 16 bits | `GENERIC_16BX2` | (sin variante comprimida) |

### Cuándo se piden páginas comprimibles

- `can_compress = big_page_size != 0 && !NVK_DEBUG_NO_COMPRESSION` (`vulkan/nvkmd/nvgpu/nvkmd_nvgpu_pdev.c:168-169`). Se apaga con `NVK_DEBUG=no_compression` (`nvk_instance.c:100`).
- Una imagen puede comprimirse si es `OPTIMAL`, de un plano, no *sparse*, sin `HOST_TRANSFER` y sin modificadores DRM (`vulkan/nvk_image.c:779-826`). Las del WSI de la Switch (`VK_USE_PLATFORM_VI_NN`) **no** se comprimen (`:896-900`).
- **La compresión sólo pasa en una asignación dedicada.** NVK pide que sea "preferida" (`nvk_image.c:1374-1378`) pero no obligatoria. Sólo si la memoria llega como dedicada para esa imagen y no es compartida, usa `compressed_pte_kind`, con páginas grandes y alineación de 64 KiB o 2 MiB (`vulkan/nvk_device_memory.c:171-211`). En cualquier otro caso, la imagen recibe su propia VA con la clase **sin comprimir** (`nvk_image.c:1618-1636`).
- **Lo que no pude verificar:** si el *renderer* de 4u-native asigna sus *targets* como dedicados. Usa VMA (`0105-no-flush-of-coherent-memory.patch` cita `vmaGetAllocationMemoryProperties`), y VMA decide por su cuenta. Si no los pide dedicados, **no hay compresión** en ellos. [I]

### Tipos de memoria en la Switch

[V] `vulkan/nvk_physical_device.c:1646-1669`, y el volcado `console-1.log:280-282`:

| Índice | Banderas | Heap |
|---|---|---|
| 0 | `DEVICE_LOCAL \| HOST_VISIBLE \| HOST_CACHED` | 0 (2304 MiB, `DEVICE_LOCAL`) |
| 1 | `DEVICE_LOCAL \| HOST_VISIBLE \| HOST_COHERENT` | 0 |

El comentario del propio código lo dice: "en Tegra sólo hay sysmem; la única diferencia entre los tipos es entre mapeos con caché y sin caché" (`:1647-1650`).

### Cómo se traduce a caché de la GPU

- El tipo `HOST_COHERENT` se pide como `NVKMD_MEM_COHERENT` (`vulkan/nvk_device_memory.c:61-62`).
- `COHERENT` implica `CPU_UNCACHED | GPU_UNCACHED` (`vulkan/nvkmd/nvgpu/nvkmd_nvgpu_mem.c:271-272`).
- Al mapear en la GPU, `IsCacheable` se pone **sólo si no es** `GPU_UNCACHED` (`vulkan/nvkmd/nvgpu/nvkmd_nvgpu_va.c:190-192`).
- **Conclusión [V]:** la memoria del tipo 1 se lee sin caché por la GPU; la del tipo 0, con caché. Es exactamente lo que vimos en E177 con los anillos.
- Buffers internos del *driver* que van sin caché a propósito: la memoria de la valla (`nvkmd_nvgpu_ctx.c:215`, `:344`, `:382`) y el *pool* de consultas (`vulkan/nvk_query_pool.c:172`). Son chicos.
- `NVK_DEBUG=gpu_uncached` fuerza todo a sin caché (`nvk_instance.c:102`, `nvkmd_nvgpu_mem.c:277-278`). No hace falta usarlo; sólo sirve de contraste.

### Dónde caen nuestros *targets* y texturas hoy

- [V] Los *targets* del pase de enderezar, el del suavizado y la imagen de escena están en el **tipo 0, `host-cached`**: `artifacts/S7-07f-20261206/consola-7/R1.log:169-171`, líneas "memory type 0 (device-local host-visible host-cached)".
- [V] Los anillos, desde E177/E178, están en el tipo 0 (`R1.log:74`).
- [I] Las texturas y los buffers de vértices: no hay línea de registro para ellos. VMA suele elegir el tipo de menor costo; si ningún indicador los empuja al tipo 1, caen en el 0. **Nada sugiere que sean no cacheados**, pero no está medido. Es un dato barato de agregar a M1.

### Qué sugiere "lectura sin caché" en los demás casos

Sólo el tipo 1. Cualquier asignación del *renderer* que pida `HOST_COHERENT` explícito (por ejemplo, un buffer de subida que el código quiera coherente) se lee sin caché. Eso es lo que costaba en E177. Revisar si queda algún buffer del *renderer* en el tipo 1 es una tarea para M1.

## (e) Profundidad temprana o tardía

**Respuesta: el *shader* y NVK mandan unos pocos bits; el hardware decide.** [V] los bits, [I] la regla.

- **`discard` y `demote`.** NAK declara `discard_is_demote: true` (`compiler/nak/api.rs:189`), y `nir_lower_terminate_to_demote` lo lleva a `demote` (`compiler/nak_nir.c:416`). `demote` y `demote_if` generan `OpKill` y ponen `uses_kill = true` (`compiler/nak/from_nir.rs:3033-3046`). Con eso el SPH marca `KILLS_PIXELS` (`compiler/nak/sph.rs:225-227`, `:563-564`). También se marca si hay un bucle de retroalimentación de profundidad (`zs_self_dep`, `vulkan/nvk_shader.c:189-191`).
- **`gl_FragDepth`.** `writes_depth` sale de que haya registro de salida de profundidad (`from_nir.rs:3004-3005`). Va al SPH como `OMAP_DEPTH` (`sph.rs:442-445`, `:547`) y al método `SET_ZCULL_BOUNDS` con `z_min/z_max_unbounded_enable = writes_depth` (`vulkan/nvk_shader.c:964-967`). Escribir profundidad **abre los límites de ZCULL**: el ZCULL deja de poder descartar por bloque.
- **`early_fragment_tests`.** Sólo se traduce en el método `SET_API_MANDATED_EARLY_Z` (`vulkan/nvk_shader.c:955-956`). Es la única forma en que NVK le pide al hardware que fuerce la prueba temprana. Ningún otro método de la clase 3D de NVK cambia "temprano contra tardío". `rg` de `EARLY_Z|FORCE_EARLY` no encuentra más.
- **Otros bits del SPH que importan:** `OMAP_SAMPLE_MASK` (`sph.rs:436-440`), `DOES_GLOBAL_STORE` (`sph.rs:230`, activado por `writes_global_mem`, `sph.rs:514`), `DOES_INTERLOCK` (`sph.rs:448-450`, `:565`), y `post_depth_coverage` (`SET_POST_Z_PS_IMASK`, sólo con clase >= `MAXWELL_B`, `nvk_shader.c:958-963`).
- **La regla del hardware** (cuándo hace la prueba tarde si hay `KILLS_PIXELS` u `OMAP_DEPTH` y no hay `MANDATED_EARLY_Z`) **no está en el código de NVK**: viene de nouveau/NVIDIA. [I]. Es coherente con lo que ya anota el generador (`generator.cpp:460`, `:469`).
- **Lo que NVK no hace:** no emite "late Z" ni "early Z" por pipeline. Lo único que cambia entre pipelines son los bits del SPH y `MANDATED_EARLY_Z`.

## (f) Estadísticas de NAK en la consola

**Respuesta: sí, se pueden leer.** [V]

- NVK anuncia `VK_KHR_pipeline_executable_properties` (`vulkan/nvk_physical_device.c:177`) y el bit `pipelineExecutableInfo = true` (`:541`). **El volcado de la consola trae la extensión** (`artifacts/S6-10-20261128/console-1.log:82`). El volcado **no** imprime el bit de la característica.
- Las estadísticas (`vulkan/nvk_shader.c:1420-1510`): "Instruction count" (`num_instrs`), "Static cycle count", "Max warps/SM", "Spills to memory", "Fills from memory", "Spills to reg", "Fills from reg", "Code size", "Number of GPRs" y "SLM size".
- La representación interna "NAK assembly" y "NIR shader" sólo sale si el *shader* se creó con `VK_SHADER_CREATE_CAPTURE_INTERNAL_REPRESENTATIONS_BIT_MESA` (`nvk_shader.c:553`, texto en `:1534-1566`).
- NAK llena esos números en `compiler/nak/api.rs:275-288` (`num_gprs`, `max_warps_per_sm`, `num_instrs`, `num_spills_*`).
- **Lo que le falta a nuestro código** [I, por la especificación de Vulkan; no leí el RHI]: habilitar `pipelineExecutableInfo` al crear el dispositivo y pedir la captura de estadísticas al crear cada *pipeline*. M1 lo hace en una sonda apagada por defecto.

## Hallazgo extra: la perilla de subtiling de la T210

[V] `vulkan/nvk_shader.c:795-807`: el programa de fragmentos fija `SET_SUBTILING_PERF_KNOB_A` (`:946-952`) y `_B = 0x20` (`:953`). El valor por defecto es `0x20164010` en cualquier GPU, pero **para `sm == 53` es `0x087f6080`** (`:802-806`). Se puede cambiar con `NVK_SUBTILING_KNOB=<n>` (`vulkan/nvk_instance.c:123-125`), o volver al valor general con `NVK_DEBUG=no_t210_subtiling` (`:118`). El puerto tiene una prueba A/B: `switch/smoke/README.md` (`nvk_subtile`: "fragment/compute rates per knob"). Hay cuatro campos de 8 bits (`:948-951`: fracción del archivo de registros, del *buffer* de salida de píxeles, de la RAM de triángulos, máximo de quads por subtile). Para la escena a 3× es una perilla gratis de probar. [I] que haga diferencia.

## Qué cambia para M1–M6

| Paquete | Estado después de M0 | Motivo |
|---|---|---|
| **M2** (TEV en FP16) | **Muerto tal como está escrito.** Sólo vive si M4 parchea NAK | `shaderFloat16` es falso en SM53 (`nvk_physical_device.c:426`). Aunque el GLSL pida `float16_t`, el compilador no lo acepta, y si lo aceptara NAK lo ensancha a 32 (`nak_nir.c:329-330`). Cero ganancia de ALU |
| **M5** (FSR en FP16) | **Muerto** por lo mismo, salvo el ahorro de ancho de banda de guardar en 16 bits (el cálculo igual va en 32) | (a) y (b) |
| **M4** (parchear NXVK y NAK) | **Se achica y cambia de forma.** ZCULL ya está programado: el trabajo es verificar que quede activo, no escribirlo. Lo que queda grande es FP16 para SM53 | ZCULL: (c). FP16 en NAK exigiría codificadores de 6 ops para SM50 (`sm50.rs`), cambiar el ensanche en `nak_nir.c:299` y encender `shaderFloat16`. No hay codificación de referencia en el árbol. Tamaño grande, riesgo alto |
| **M3** (menos píxeles tapados sombreados) | **Viable, sin tocar NXVK** | (e): `discard` y `gl_FragDepth` apagan la profundidad temprana y los límites de ZCULL. El generador ya evita lo obvio; falta el censo de M1 para ver cuánto pesa lo que queda |
| **M1** (medir la escena) | **Viable y más barato de lo previsto.** Las estadísticas de NAK ya están en el *driver* | (f). Sólo hay que habilitar la característica y pedir la captura |
| **M6** (E81 en la consola) | Sin cambios, no tiene que ver con NXVK | M0 no tocó esa pregunta |

### Qué debe medir M1 (propuesta)

1. **Estadísticas de NAK** de los ~10 *pipelines* que cubren más píxeles: instrucciones, GPRs, *warps*/SM, *spills*, ciclos estáticos. Con eso se ve si el TEV está limitado por ALU o por registros. **Sólo si está limitado por ALU** tendría sentido gastar M4 en FP16.
2. **La línea de arranque** con `shaderFloat16`, `shaderInt16`, `storageInputOutput16` y `pipelineExecutableInfo` (el volcado actual no los trae).
3. **ZCULL.** Los bits de uso, el formato y si lleva plano (`vulkan/nvk_image.c:1080-1095`); y un A/B con `NVK_DEBUG=no_zcull`, que se puede fijar con `setenv` antes de crear la instancia, como hace `switch/smoke/nvk_zcull.c:804`.
4. **Compresión.** Si los *targets* llegan como asignaciones dedicadas (si no, no hay compresión), y un A/B con `NVK_DEBUG=no_compression`.
5. **Tipos de memoria** de las texturas y los buffers de vértices, igual que ya se imprime para las imágenes del pase de enderezar (0121).
6. **La perilla de subtiling:** un A/B con `NVK_SUBTILING_KNOB` y `NVK_DEBUG=no_t210_subtiling` en la aldea y el campo a 3×.

### Lo que M0 no pudo verificar

- Si en la consola `nvGpuGetZcullCtxSize()` devuelve algo mayor que cero (y por tanto si el ZCULL queda activo). La definición de `nvGpuGetZcullInfo` y `nvGpuGetZcullCtxSize` no está en `/work/nxvk`: viene de la biblioteca de `nvgpu` del puerto.
- El valor real de `shaderFloat16` en la consola (se infiere por el código; no hay línea de registro).
- Si 4u-native asigna sus *targets* como dedicados (condición de la compresión).
- Si la GM20B ejecuta FP16 empaquetado al doble del ritmo (viene de la especificación pública, [I]).
- Los resultados de las pruebas `nvk_zcull`, `nvk_compress` y `nvk_subtile`: existen en `switch/smoke/`, pero no hay registro de su resultado en este repositorio.
