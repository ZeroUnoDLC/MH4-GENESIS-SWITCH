# S7-05: dónde gasta la CPU el hilo del *renderer* nativo (exploración)

Exploración, sin cambios de código ni de parches. Responde a la tarea S7-05 de [SPRINT-07](../roadmap/SPRINT-07.md): con la aldea a 3× y la pantalla de abajo a 1× (`0071`) la consola rinde ~29,5 cuadros/s, y el hilo `mh4n-render` gasta **31 ms de CPU por cuadro** contra los 33,3 ms de dos VBlanks (E122, E124). La GPU ya tiene margen (18,4 ms). Esta nota dice **qué funciones** gastan esos 31 ms, y propone qué recortar.

Fuentes leídas, sólo lectura:

- `docs/EXPERIMENTOS.md`: E110, E112, E122, E124.
- El árbol parcheado del volumen `mh4g-s7` (`/work/mh4n-src/native/src/gpu/`, parches 0001–0071). Las rutas de abajo son relativas a ese `gpu/`; los nombres de función son de 4u-native (no hay datos del juego en esta nota).
- Datos crudos del perfil (privados, ignorados por Git): `artifacts/S7-05o-20261201/prof/`.

## 1. Resumen

| Qué | Resultado |
|---|---|
| Método | `perf` (software, `cpu-clock`) sobre el hilo `mh4n-render` del *runner* de la PC, en la aldea a 3× con `--gpu-bottom-1x on`, desde el cuadro ~2470, 40 s. Dos perfiles: con puntero de marco (6499 muestras) y con desenrollado DWARF (1585 muestras) |
| Dónde va el tiempo (PC, % de la CPU del hilo) | Dibujos 69 %; lista de comandos GX (fuera de los dibujos) 11 %; transferencias de pantalla, VBlank y envíos 10 %; sin atribuir (pila rota en libc/driver) 10 % |
| Dentro de los dibujos | **Vértices 30 %**, composición 16 %, texturas 7 %, preparación de fragmentos 6 %, «cola del dibujo» (vaciado de CPU retenidos) 5 %, hueco entre secciones 4,5 %, objetivos 2 % |
| Lo que **no** se transfiere | ≥13 % del hilo es *lavapipe* (el *driver* de la PC), más casi todo el `malloc`/`free`. En la consola el *driver* es NXVK |
| Lo que sí se transfiere | El resto del código de 4u-native, a ~8,4× el tiempo de la PC (31 ms contra 3,69 ms por cuadro) |
| Propuestas | 4 recortes de CPU, sin cambiar un solo píxel: (1) búsquedas de texturas en mapas ordenados, (2) pasada única sobre las listas de índices, (3) intérprete de la lista GX, (4) memorizar las claves derivadas del dibujo anterior. Suma estimada **~3 a 4 ms** de 31 (estimación, sección 6) |
| Primero | La 1 y la 3: son las más baratas, de riesgo bajo y se comprueban con los *hashes* de G1 |
| Gratis | Sin `MH4N_GPU_COUNTERS` la consola ahorra ~0,8 ms: las lecturas del reloj son el 2,75 % del hilo en la PC y E110 midió +0,8 ms en la consola. Los 31 ms de E124 ya los incluyen |

## 2. Método

### 2.1 El perfilador

La imagen de la PC (`azahar-build-environment`, fijada por *hash*) no trae `perf`. Se hizo una imagen derivada **temporal** (`FROM` esa imagen, más el paquete `linux-perf` de Debian: `perf` 6.12) con tres cosas:

- `--cap-add SYS_ADMIN --cap-add PERFMON --security-opt seccomp=unconfined`. `perf_event_paranoid` sigue en 2 (el sistema de ficheros de `/proc/sys` es de sólo lectura en el contenedor, así que no se tocó; no se probó si bastaba sin las capacidades).
- **El núcleo de WSL2 6.6 no expone contadores de hardware (PMU).** El único evento que anda es el de *software* `cpu-clock`, por temporizador. Sirve para tiempo de CPU en espacio de usuario; no da ciclos, fallos de caché ni predicción de saltos. Las muestras del núcleo (2 % del hilo) no se resuelven.
- Sólo se muestrea **el hilo `mh4n-render`** (`perf record -t <tid>`, el *tid* se busca por el nombre en `/proc/<pid>/task/*/comm`).

La imagen derivada se borró al final.

### 2.2 El *runner*

El `mh4u_native_runner` de `/w/build` es de Release (`-O3 -DNDEBUG`), **con símbolos** (no está despojado) pero **sin información de depuración y sin punteros de marco**. Se hizo otra compilación, en una carpeta de trabajo aparte (`/w/build-prof`, ya borrada), con las mismas opciones más `-g -fno-omit-frame-pointer`, del mismo árbol del volumen `mh4g-s7`. Es el mismo código que la PC ejecuta en las otras pruebas; sólo cambian esas dos banderas.

### 2.3 La corrida

Un contenedor con los mismos argumentos de `tools/s7_view_pc.sh run` (que **no se editó**): G2 a la aldea, `USER_BASE` y `INPUT_FILE` como en el encargo, `SCALE=3`, `--render-thread on --screens-zero-copy on --gpu-bottom-1x on`, `SHOT_EVERY=f100000`, `DUMP_EVERY=100000`, con `MH4N_GPU_COUNTERS=60` (para tener los cronómetros de sección). La lanza un guion de usar y tirar (`artifacts/S7-05o-20261201/prof/prof_run.sh`) que espera a que la línea `view:` pase del cuadro 2450 y empieza `perf record` 40 s sobre el hilo. Se hicieron dos perfiles de la misma situación:

| Perfil | Llamadas | Muestras | Para qué |
|---|---|---|---|
| `perf-fp.data` | puntero de marco, 1999 Hz | 6499 (3,25 s de CPU) | Tiempo propio de cada función (con más muestras) |
| `perf.data` | DWARF, pila de 16 KB, 499 Hz | 1585 (3,18 s de CPU) | Atribución a secciones y a quién llama (libc y *lavapipe* no tienen puntero de marco, y la cadena del primero se rompe en ellas) |

Con 1585 muestras el error de un 10 % es de ±2,5 puntos; con 6499, ±1,2. Las comparaciones por secciones usan el perfil DWARF, y la lista de funciones, el de puntero de marco. Los dos coinciden en las funciones principales.

Aparte, tres corridas **sin `perf`** con los mismos argumentos y `MH4N_SCREEN_WAIT=1`, para medir un cambio a la vez con los cronómetros del propio *renderer* (sección 7).

### 2.4 Escala a la consola

El hilo gasta en la PC **3,69 ms de CPU por cuadro** de juego (línea `view:`, `render_cpu`, mediana de la ventana, sin `perf`; 4,08 con `perf` encendido), contra los **31 ms** de la consola (E124): ×8,4. Las secciones no escalan igual (cronómetros de la PC contra los de E124):

| Cronómetro | PC (µs/cuadro) | Consola E124 (µs/cuadro) | Razón |
|---|---|---|---|
| `draw_us` | 2887 | 25 950 | 9,0 |
| `vtx_us` (incluye `cpu_us`) | 1023 | 8030 | 7,9 |
| `cpu_us` | 440 | 3540 | 8,0 |
| `compose_us` | 632 | 6600 | 10,4 |
| `prep_us` | 289 | 3040 | 10,5 |
| `tex_us` | 316 | 2300 | 7,3 |
| `tgt_us` | 91 | 1170 | 12,9 |

Los vértices y la CPU de vértices (cálculo y copias en línea) escalan ~8×. La composición, la preparación y los objetivos (búsquedas en tablas, punteros, el *driver*) escalan 10 a 13×. **Regla práctica de esta nota:** 1 % del hilo en la PC ≈ 0,31 ms en la consola (31 ms × 1 %), y un poco más para lo que busca en tablas.

El perfil coincide con los cronómetros del propio *renderer* en la PC: vértices 30,0 % contra 27,7 % (cronómetro), composición más cola 20 % contra 17 %.

### 2.5 La carga de la ventana (PC, mediana por cuadro de juego, cuadros 2470–3250)

| | Por cuadro |
|---|---|
| Dibujos nativos | 628 |
| …por el camino de la CPU (geometría) | 357 (todos con *geometry shader*); retenidos y unidos: 74 y 283 |
| …con la corrección de iluminación en el vértice (*pull*) | 249, con 135 600 esquinas |
| Enlaces de texturas | 383 |
| Envíos | 5 |
| Pasos del intérprete de PICA | 2057 (los programas compilados ya corren aparte) |
| Vértices de la CPU | 549 |

## 3. El perfil por secciones

Cada fila es una de las secciones de los cronómetros de `DrawImpl` (`native_gpu.cpp`, el *lambda* `section()` de ~6712) o de fuera de los dibujos. «Nuestro» y «*lavapipe*» se separan por la biblioteca de cada marco de la pila. Porcentajes del hilo completo (perfil DWARF); la última columna escala a la consola con la regla de 0,31 ms por punto.

| Sección | Total % | de ello *lavapipe* % | Consola, ms (de 4u-native) |
|---|---|---|---|
| **`vtx`** (cargar vértices, configuración del VS, camino de la CPU, *pull*, anillo) | 30,0 | ~0 | 9,3 |
| **`compose`** (`DrawComposer::Draw`, uniformes, grabación) | 15,6 | 4,2 | 3,5 |
| **`prep`** (estado de fragmento, envío en la pasada) | 5,7 | 1,6 | 1,3 |
| **`tex`** | 6,9 | 0,3 | 2,0 |
| **`tgt`** | 1,8 | ~0 | 0,6 |
| Cola de los dibujos retenidos (`FlushHeldCpuDraw`, antes del primer cronómetro) | 4,7 | 1,6 | 1,0 |
| Hueco de `DrawImpl` entre cronómetros (decodificar registros, geometría) | 4,5 | ~0 | 1,4 |
| **Fuera de los dibujos: lista de comandos GX** (`ProcessCmdList` y registros) | 11,1 | ~0 | 3,4 |
| **Fuera: transferencias de pantalla, VBlank, envíos** (`Execute` sin dibujos) | 10,3 | 5,3 | 1,6 |
| Pila rota (hilos de libc y *driver* sin marco) | 9,6 | (mayormente) | n/d |

Los 4,5 % del hueco y los 4,7 % de la cola de los dibujos retenidos están dentro de `draw_us` pero **fuera de los cronómetros de sección**, y explican por qué `vtx+compose+prep+tex+tgt` (21,1 ms en la consola) no suman los 25,95 ms de `draw_us`. Lo mismo en la PC (2,5 de 2,9 ms).

**Todo lo *lavapipe* junto es ≥13 % del hilo** (más buena parte del 9,6 % sin atribuir, que son `malloc`, `free` y `pthread_mutex_lock` bajo el *driver*). **No se transfiere:** en la consola esos marcos son NXVK, con un costo propio y desconocido.

## 4. Las funciones calientes

### 4.1 Por tiempo propio (perfil de puntero de marco, % del hilo)

| # | Función | % | Sección | Qué hace |
|---|---|---|---|---|
| 1 | `vertex::VertexLoader::LoadInto` | 5,45 | vtx | Reconstruye cargadores y atributos desde los registros **en cada dibujo**; lee la lista de índices de la memoria del invitado (u16 byte a byte, a u32) y busca mínimo y máximo (`vertex_loader.cpp:355-359`) |
| 2 | `pica::CommandProcessor::ProcessCmdList` | 4,35 | fuera | El intérprete de la lista GX (`command_processor.cpp:215-262`) |
| 3 | libc `memcpy` (sin símbolo, `0x162e47`) | 3,82 | vtx | `VertexBuffer::CopyTo`: los vértices de la memoria del invitado al anillo (3,85 % inclusive) |
| 4 | `WritePullTrianglesOf<u32>` | 2,63 | vtx | Tabla de triángulos no degenerados del camino *pull* (`native_gpu.cpp:8358`) |
| 5 | `pn_105_0` | 2,55 | cpu | Un programa de PICA compilado (el de los dibujos de geometría) |
| 6 | libc `cfree` | 2,37 | *driver* | Liberar la grabación anterior en `vkBeginCommandBuffer` de *lavapipe* (35 de 40 muestras) |
| 7 | `pthread_mutex_lock` | 2,34 | compose / vtx | Candados de los anillos de vértices, uniformes y VS (`FragmentUniformRing::Write`, `Ring::Map` y `Commit`); varios por dibujo |
| 8 | (núcleo) | 2,20 | n/d | `futex`, fallos de página, etc. |
| 9 | `Impl::DrawImpl` (propio) | 2,03 | hueco | Decodificación de registros (`regs.h:37`, 0,7 %) y lo que queda entre secciones |
| 10 | `shader::MakeVertexShaderConfig` | 2,02 | vtx | Rehace la configuración del VS desde el estado **en cada dibujo** |
| 11 | libc `malloc` | 1,89 | *driver* | Casi todo bajo `plume::VulkanCommandList::begin` y `setGraphicsDescriptorSet` |
| 12 | vdso `clock_gettime` | 1,68 | contadores | Los cronómetros (sólo con `MH4N_GPU_COUNTERS`) |
| 13 | `rhi::Recorder::SetPipeline` | 1,66 | compose | Comparaciones y vaciado de enlaces al cambiar de *pipeline* |
| 14 | `CpuVertexRunner::RunLoadVertices` | 1,55 | cpu | |
| 15 | `texture::SpotHash` | 1,52 | tex | La comprobación puntual de texturas (una vez por textura y cuadro) |
| 16 | `VertexShaderConfig::Hash` | 1,25 | vtx | |
| 17 | `texture::TextureCache::Get` | 1,25 | tex | Búsqueda en `std::map<CacheKey,…>` |
| 18 | `unordered_map<Set1Sig,Kept1>::find` | 1,22 | compose | La firma del conjunto de texturas (seis imágenes, tres muestreadores) |
| 19 | `ShaderSetup::UpdateProgramCodeRange` | 1,11 | fuera | `memcmp` del programa del VS que el juego sube de nuevo cada vez |
| 20 | `GeometryPipeline::SubmitVertex` | 1,05 | cpu | |
| 21 | `Impl::TextureImage` | 1,05 | tex | |
| 22 | `rhi::Recorder::Bind` (dos formas) | 0,98 + 0,91 | compose | |
| 23 | `GuestMemory::PhysicalPointer` | 0,89 | varios | Traducción de dirección física cada vez |
| 24 | `ShaderSetup::WriteUniformFloatRegRange` | 0,82 | fuera | Conversión de uniformes f24 → f32 |
| 25 | `InterpreterEngine::InterpretDecoded` | 0,80 | cpu | |
| 26 | `ShaderSetup::WriteUniformBoolReg` | 0,80 | fuera | Recorre los 16 booleanos con `NextSerial()` atómico |
| 27 | `CpuVertexRunner::SyncGsUniforms` | 0,75 | cpu | |
| 28 | `PipelineKey::Hash` | 0,72 | vtx | |
| 29 | `CachingProvider::Lookup` | 0,66 | compose | |
| 30 | `fragment::TevUsesSource` | 0,65 | prep | |

Las direcciones de libc sin símbolo (`0x9xxxx`–`0xa1xxx`, otro ~5 %) son el interior de `malloc` y `free`, y las de `0x1623xx`–`0x162exx`, `memcpy` y `memset`. Por quién llama (perfil DWARF): de los 4,8 % de `malloc`/`free`, 3,5 puntos están dentro de *lavapipe*; 4u-native casi no llama al asignador por dibujo (aparece `Target::~Target`, `DrawScaledScreen` y `Refresh`, con 0,1 % cada uno). **No hay un punto caliente de asignación de memoria en el código de 4u-native a esta resolución.**

### 4.2 Por tiempo inclusivo (perfil DWARF, % del hilo)

| Función | Incl. % |
|---|---|
| `RendererMain` → `Impl::Execute` | 90,4 → 86,3 |
| `ProcessCmdList` (todo, con dibujos) | 80,0 |
| `DrawArrays` → `Impl::Draw` → `Impl::DrawImpl` | 69,6 → 69,1 → 69,0 |
| `DrawComposer::Draw` | 15,8 |
| `CpuVertexRunner::Run` (→ `RunLoadVertices`, 10,3) | 11,3 |
| `VertexLoader::LoadInto` (la de los dibujos nativos y la del camino de la CPU) | 6,7 |
| `Impl::TextureImage` (de ello `TextureCache::Get` 2,9; el mapa `texture_images_` 1,8) | 5,1 |
| `FlushHeldCpuDraw` | 4,8 |
| `DrawScaledScreen` (incluye `BeginRecording`) | 4,7 |
| `InterpreterEngine::Run` | 4,2 |
| `HandleSpecialRegBatch` (`WriteUniformFloatRegRange` 1,7; `UpdateProgramCodeRange` 1,0; `UpdateSwizzleDataRange` 0,6) | 4,2 |
| `VertexBuffer::CopyTo` | 3,9 |
| `FragmentState::Prepare` (`MakeKey` 1,3; `FillUniforms` 1,0) | 3,0 |
| `PrepareAccelerated` | 2,7 |
| `SubmitAtPassBreak` (`vkQueueSubmit` de *lavapipe*) | 2,7 |
| `BindKept1` | 2,4 |
| `GeometryPipeline::SubmitVertex` | 2,6 |

### 4.3 Dentro de `DrawComposer::Draw` (15,8 % inclusive)

`Recorder::Bind` 3,8 (con *lavapipe*), `BindKept1` 2,4, `SetPipeline` 1,8, `Image::Id` 1,0 (se llama seis veces por dibujo al armar `Set1Sig::ids`), `BeginTargetPass` 0,8, `SetVertexBuffers` 0,8, `PipelineKey::operator==` 0,8, `CachingProvider::Lookup` 0,6, `DrawIndexed` y `Draw` 1,0. Ya hay memoria de «el dibujo anterior» (`last_key`, `sig0`, `sig1`, `sig2`): el costo que queda es el de **armarlas y compararlas**, no el de la búsqueda.

## 5. Por qué es lenta cada cosa (lectura del código)

1. **Las listas de índices se tocan tres veces y se copian una.** `LoadInto` las convierte de u16 a u32 y busca el rango (en el camino de la CPU, `RunLoadVertices` llama a `LoadInto` otra vez); `WritePullTrianglesOf` (`:8358`) las recorre de nuevo para la tabla de triángulos no degenerados, **escribiendo una palabra por triángulo**; `WritePullList` las copia al anillo (`PullRange` reusa el rango del cargador cuando los índices vienen diferidos). Son 135 600 esquinas por cuadro en 249 dibujos. `ReadU16` hace dos cargas de byte, y aunque el comentario dice que el compilador vectoriza el bucle, a ese nivel no está probado (en el perfil, las líneas 355–359 son el 1,9 % del hilo).
2. **Cada dibujo rehace lo que casi nunca cambia.** `LoadInto` reconstruye los atributos y cargadores a partir de los registros (`vertex_loader.cpp:219-258`) y `MakeVertexShaderConfig` + `Hash` recorren las entradas y las salidas del VS (5,4 % entre las dos más `PrepareAccelerated`, 2,7 %), con 249 dibujos de la corrección de iluminación y 357 de geometría que repiten casi siempre el mismo programa, y el mismo cargador entre dibujos vecinos. Ya hay memoria del último *pipeline* listo (`last_ready_key_`), pero se llega a ella **después** de construir y *hashear* la clave.
3. **Los mapas de texturas son árboles.** `texture_images_` es un `std::map<TexImageKey,TexImage>` y su clave es una matriz de **seis** `CacheKey` (cuatro campos cada una): cada comparación del árbol es `operator<=>` sobre hasta 24 enteros, con ~7 niveles (150 imágenes). `TextureCache::Get` hace otra búsqueda en `std::map<CacheKey,…>`. Son 383 enlaces por cuadro. Resultado: 1,8 + ~1,7 % del hilo.
4. **El intérprete de la lista GX.** `ExpandMask` (`regs.h:45-53`) es un bucle de cuatro iteraciones en cada escritura de registro (1 % del hilo); la lista se lee palabra por palabra con comprobación de límites (`ListWord`); los parámetros extra se copian a un `std::array<u32,255>` antes de usarse; `WriteUniformBoolReg` hace un ciclo de 16 con intercambio y, si cambia un bit, un contador atómico (`NextSerial`). Nada de esto es lento por sí solo: son 11 % del hilo por escribirse miles de registros por cuadro.
5. **La comprobación puntual de texturas** (`SpotHash` 1,5 % + `rolling` + la búsqueda previa): una vez por textura y cuadro, 16 trozos de 32 bytes con XXH3 sobre la memoria del invitado. Es una red de seguridad para un juego que escribe una textura sin avisar, y vale ~2 % (sección 7).
6. **Los candados.** Cada dibujo toma varios (`vertex_ring_->Map`, `Commit`, `uniform_ring_->Write`, `vs_ring_->Map`, `Commit`); 2,3 % del hilo sin disputa. Con un solo hilo escritor sería un contador sin candado. Es un trabajo más grande que los otros y no se propone aún.
7. **Lo que parece caliente y no es de 4u-native:** `malloc`/`free` (la grabación de *lavapipe*: `begin()` libera las estructuras de la anterior), `vkQueueSubmit`, `Recorder::Bind` en la parte que llama a `vkCmdBindDescriptorSets`.

## 6. Propuestas (2 a 4, en orden)

Las estimaciones son **de esta nota, no medidas en la consola**: el porcentaje del hilo en la PC, por 31 ms. Aplican 0,31 ms por punto. Las que buscan en tablas pueden rendir algo más en la consola (secciones 2.4 y 8).

| # | Propuesta | Ahorro estimado | Riesgo | Cómo se verifica |
|---|---|---|---|---|
| 1 | **Mapas de texturas sin árbol.** `texture_images_` y `TextureCache::entries_` con tabla de *hash* (clave de seis `CacheKey` con un *hash* barato) o con una memoria de la última clave por unidad. | **~0,8–1,1 ms** (≈3 % del hilo: 1,8 en el mapa de imágenes y ~1,3 en `Get`) | Bajo. No cambia ningún resultado, sólo cómo se busca. Cuidar que el orden de recorrido de `entries_` no lo use nadie (expulsiones, `NextFrame`) | *Hashes* de G1 (deben ser los de E92, `svc 083bb72d`, `ipc 221f8e01`, `state 3263684a`); G2 con `tools/s7_view_pc.sh compare` y `MH4N_SCREEN_WAIT=1` (0 píxeles de diferencia); en la consola, `tex_us` y el CPU del *renderer* |
| 2 | **Intérprete de la lista GX más corto.** `ExpandMask` por tabla de 16 entradas; leer la lista con un puntero (sin `ListWord` por palabra) cuando está toda en memoria; no copiar los parámetros extra a un arreglo; `WriteUniformBoolReg` con una máscara en lugar de 16 intercambios; `UpdateProgramCodeRange` sin repetir el `memcmp` si la fuente y su contenido no cambiaron. | **~0,5–0,8 ms** (≈2 %: `ProcessCmdList` 4,1 en total, `HandleSpecialRegBatch` 4,2, del que se toca una parte) | Bajo. Es el mismo resultado por construcción | G1 (mismos *hashes*), G2 compare. Un `--check`: el intérprete viejo y el nuevo sobre la misma lista, comparando los registros |
| 3 | **Una sola pasada sobre las listas de índices.** Fusionar el rango (mínimo y máximo) con la tabla de triángulos no degenerados, con cargas de 16 bits directas (sin `ReadU16` por bytes) y bucles que el compilador vectorice (NEON en la consola); no convertir a u32 si el camino *pull* los lee en su forma original. | **~0,6–0,8 ms** (≈2–2,5 % de los ~5 % que hoy cuesta: `LoadInto` 1,9 en los índices, `WritePullTrianglesOf` 3,0) | Bajo a medio. Hay que dejar idénticos la tabla, el orden y el recuento (`pull_corners_`) | G1, G2 compare. Un `check` que recalcula la tabla con el código viejo y compara palabra a palabra, en la PC, sobre las dos corridas |
| 4 | **Memorizar lo derivado del dibujo anterior.** Si no cambiaron el programa del VS ni su *swizzle* (los números de serie ya existen: `program_serial`, `swizzle_serial`), el mapa de salidas, los atributos y las opciones, reusar `vs_config` y su `Hash`, y la `PipelineKey` y su *hash* en `PrepareAccelerated`. | **~1,0–1,2 ms** (≈3–4 % de los ~7 % que cuestan: `MakeVertexShaderConfig` 2,0, `Hash` 1,25, `PrepareAccelerated` 2,7, `PipelineKey::operator==` 0,8, `KeyOf`) | **Medio.** Una invalidación omitida deja un *pipeline* equivocado, y el fallo sería visual y esporádico | Un modo `check` como el de `MH4N_PICA_NATIVE=check`: calcula las dos formas y compara, sobre G1 y G2 completos; sólo entonces se apaga. G1 (*hashes*), G2 compare |

**Suma de 1 a 4: ~2,9 a 3,9 ms (≈9–13 % del hilo).** Con eso, de los 31 ms quedarían ~27 a 28, y con la ganancia gratuita de no medir (0,8 ms), el hilo tendría ~5 a 6 ms de margen bajo los 33,3 ms de dos VBlanks (hoy ~2,3 ms con contadores, ~3,1 sin). La que da más por menos trabajo es la 1, seguida de la 2 (la 4 da más, pero cuesta más verificarla).

### 6.1 Lo que se midió y **no** se propone (A/B en la PC, sin `perf`)

Tres corridas con los mismos argumentos (`MH4N_SCREEN_WAIT=1`, cuadros 2470–3250, medianas por cuadro):

| Corrida | `render_cpu` (ms/cuadro) | `vtx_us` | `tex_us` | `draw_us` | Dibujos *pull* |
|---|---|---|---|---|---|
| Base | 3,69 | 1022 | 316 | 2887 | 249 |
| `--lighting-fixup gs` | 3,62 (**−2 %**) | 965 | 306 | 2866 | 0 |
| `MH4N_TEXTURE_SPOT=0` | 3,67 (**−0,5 %**) | 1024 | **235 (−26 %)** | 2830 | 249 |

- **`--lighting-fixup gs`** (la corrección de iluminación en la etapa de geometría, en vez de la del vértice): quita `WritePullTrianglesOf` y compañía, pero el CPU sólo baja 2 % (~0,6 ms en la consola), y el trabajo pasa a la GPU (el *geometry shader* de la corrección, que hoy no corre; no se midió su costo, porque la GPU de la PC es *lavapipe*). **No es una mejora de CPU de peso, y puede cambiar los píxeles** (no se comparó la imagen). No se propone. Es una opción de línea de órdenes, sin recompilar, por si el director quisiera una A/B de la GPU.
- **`MH4N_TEXTURE_SPOT=0`** (sin la comprobación puntual): `tex_us` baja 26 %, el hilo 0,5 %–2 % (≈0,2–0,6 ms en la consola; en el perfil, `SpotHash` es 1,5 % y la comprobación rodante el resto). **En esta ventana la comprobación nunca saltó** (`grep "written with no flush"` en los 3300 cuadros: 0 líneas). Pero es una red de seguridad contra un juego que escribe una textura sin avisar, y G2 es un solo guion. **No se propone apagarla por defecto** sin antes pasar G1 y G2 completos con `MH4N_TEXTURE_SPOT=0` y `MH4N_TEXTURE_VERIFY=1` (que *hashea* cada acierto y registra las texturas viejas): si no sale ni una, entonces sí.

### 6.2 Lo que 4u-native ya ofrece (y no hay que tocar)

El código de 4u-native ya trae memorias y atajos, casi todos **encendidos** por defecto. Conviene saber que están, para no reabrirlos:

| Perilla | Qué hace | Estado |
|---|---|---|
| `MH4N_CPU_JOIN` | Retiene y une los dibujos de la CPU (74 vaciados en vez de 357 envíos por cuadro) | Encendida |
| `MH4N_KEPT_SETS`, `MH4N_BIND_CACHE`, `MH4N_INDEX_AT_FIRST` | Conjuntos de descriptores conservados; enlaces de búferes memorizados; un solo enlace de índices | Encendidas |
| `MH4N_VERTEX_CACHE_TABLE`, `MH4N_GS_BACKEND_REUSE`, `MH4N_PIPELINE_MRU`, `MH4N_PICA_NATIVE` | Tabla de caché de vértices del camino de la CPU; reutilización de la geometría; la última clave de *pipeline* primero; los programas de PICA compilados (0066) | Encendidas |
| `MH4N_OPEN_LATE` | No abre una grabación para un dibujo omitido | Encendida |
| `MH4N_PULL_PREFILL` | Rellena los índices *pull* en la CPU antes de dibujar (Mali) | **Apagada en la consola**: sólo se enciende con proveedor de GPU ARM (`native_gpu.cpp:2084`) |
| `MH4N_TEXTURE_SPOT`, `MH4N_TEXTURE_ROLL`, `MH4N_TEXTURE_VERIFY` | Comprobación puntual, rodante y total de texturas | Puntual y rodante encendidas, total apagada. Ver 6.1 |
| `MH4N_DRAWS_PER_SUBMIT`, `MH4N_SUBMIT_AT_PASS` | Cuándo se envía la grabación (para *tilers*) | Sin efecto sobre el ritmo (E117) |
| `MH4N_GPU_COUNTERS` | Cronómetros (≈1,7 % `clock_gettime` + 0,3 % de `steady_clock::now` en la PC) | **Apagada** si no se pide: la consola ya medía +0,8 ms (E110) |
| `MH4N_AB`, `MH4N_AB_FEATURE` | Alternar variantes fase a fase (`openlate`, `submit`, `tiledraw`, `opt101`, `decoded`, `vtable`, `gsreuse`, `pmru`…) | Sirve para las propuestas 1 a 4 si cada una pasa a ser un nombre de la lista |

**No se encontró** una perilla de «modo teléfono» que, apagada, recorte CPU. Lo ajustado para teléfonos (los envíos que respetan la pasada, el relleno de índices de Mali, la lectura de píxeles) ya está apagado o es irrelevante en NVIDIA.

## 7. Qué hay que repetir en la consola y cómo

Después de cada propuesta: un NRO `view` nuevo con la aldea a 3×, 5400 cuadros, `--env MH4N_GPU_COUNTERS=60`, y la ventana desde el cuadro 2400, como en E124. Se compara por el CPU del *renderer* (p50 y p95) y por las secciones `vtx_us`, `tex_us`, `compose_us`. Las mejoras que no cambian píxeles entran sin A/B visual.

## 8. Lo que la PC no puede decir de la consola

- **El *driver*.** ≥13 % del hilo en la PC es *lavapipe* y la composición de la consola incluye NXVK (`compose_us` 6,6 ms, 10× la PC, contra 8× de lo demás). No se sabe qué parte de esos 6,6 ms es de 4u-native y cuál del *driver*. **Si NXVK es el grueso, las propuestas 1 a 4 casi no tocan la composición**, y la parte de `compose` que se recorta (`Image::Id`, las firmas, las comparaciones de clave) está en 4u-native, no en el *driver*.
- **El procesador.** Un núcleo de escritorio contra un Cortex-A57 a 1020 MHz: 8,4× de media aquí, pero lo que depende de la memoria (lectura de la memoria del invitado en `LoadInto`, `CopyTo`, `SpotHash`; búsquedas en mapas y tablas) tiene más fallos de caché en el A57 (2 MB de L2 compartida, sin L3) y por eso escala más (10–13× en `compose`, `prep` y `tgt`). Un perfil de *software* no mide eso (no hay PMU en WSL2).
- **El compilador y las banderas.** La consola se compila con otra cadena (devkitA64) que esta PC (clang 19 con `-O3`); no se comparó. El alcance de la vectorización de `LoadInto` y de `WritePullTrianglesOf` puede ser distinto.
- **El asignador y los candados.** `malloc` de glibc contra el de newlib, `pthread_mutex` de glibc contra el de libnx. La consola puede pagar más o menos por los ~2,3 % de los candados y por el `malloc` de 4u-native, que es casi nada aquí.
- **La memoria del anillo de vértices.** Si el anillo está en memoria no coherente o de escritura combinada en NXVK, `CopyTo` (3,85 %) puede ser mucho más lento que aquí. No se mide en la PC.
- **La concurrencia.** El hilo del juego, el audio y el *presentador* comparten los cuatro núcleos del A57; la PC tiene 32 hilos. El tiempo de reloj de los cronómetros de la consola incluye tiempo desalojado.
- **Con `perf` encendido el hilo gasta 4,08 ms, no 3,69** (10 % de sobrecarga del muestreo, más los dos `-g`/`-fno-omit-frame-pointer`). Las proporciones son las que importan, no los milisegundos.

**Qué no está verificado:** las estimaciones de la sección 6 (ninguna se implementó); que la lista de libc sin símbolo sea la que se dice (por dirección, sin símbolos de libc); la atribución del 9,6 % «sin atribuir»; que el comportamiento de la consola siga la regla de 0,31 ms por punto; y que la comprobación puntual de texturas sea inútil en el juego (una sola corrida).

## 9. Datos crudos y guiones

En `artifacts/S7-05o-20261201/prof/` (privado): `perf-fp.data`, `perf.data` (DWARF), sus `script-*.txt` (pilas con función y biblioteca), `self.txt`, `incl.txt`, `incl-dwarf.txt`, `dso.txt`, los registros de las corridas (`stdout*.txt`, `stderr*.txt`) y los guiones de usar y tirar (`prof_run.sh`, `ab_run.sh`, `agg*.py`, `ab_an.py`, `libc.py`) con los que se agruparon las pilas y se leyeron los contadores. Se borraron la imagen derivada, `/w/build-prof`, `/w/prof2`, `/w/prof2-user`, `/w/prof3` y `/w/prof3-user`.
