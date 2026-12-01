# S7-05: las mejoras de GPU del híbrido, en el *renderer* nativo (exploración)

Exploración, sin cambios de código. Responde a la tarea S7-05 de [SPRINT-07](../roadmap/SPRINT-07.md): portar de a una, con una bandera de ejecución cada una, las cinco mejoras de GPU del híbrido (Dekopon) al *renderer* de 4u-native, para que un solo NRO pueda comparar (A/B) la misma imagen con menos GPU por cuadro.

Fuentes leídas, sólo lectura:

- Híbrido: `docs/EXPERIMENTOS.md` (E56, E59, E73–E75, E81, E82, E85, E86), `runtime/dekopon/patches/0005` y `0006`, `runtime/dekopon/mh4g_runtime.h`.
- Nativo: el árbol parcheado del volumen `mh4g-s7` (`/work/mh4n-src/native/`). Las rutas de abajo son relativas a ese `native/`; los números de línea son de ese árbol (parches 0001–0059).
- Código de khorne-hub citado: sólo nombres de función y alguna línea corta, siempre con su fichero (sección 7 de `ADDITIONAL-TERMS`).

## 1. Resumen

| # | Mejora | Ganancia en el híbrido | ¿4u-native ya la tiene? | Bandera propuesta | Tamaño | Riesgo |
|---|---|---|---|---|---|---|
| 1 | Color del TEV sin redondeo por etapa (E85) | −4 ms/cuadro en el campo a 3×, 461 MHz (−6 a 307 MHz) | **No.** Sólo evita redondeos redundantes que son idénticos bit a bit. | `--gpu-tev-round on\|off` | ~30 líneas, 3 ficheros | Bajo |
| 2 | `fmulz` en los *shaders* de vértices (E56) | −39 % GPU en la aldea a 1× (30,19 → 18,44 ms) | **Sí, por defecto**, en su forma «simple» (`lhs * rhs`), que en E56 rinde igual que `zero`. | `--gpu-vs-mul plain\|zero\|rule` | ~40 líneas | Bajo; casi seguro 0 ms de ganancia nueva |
| 3 | Pantalla de abajo a escala 1 (E73–E75) | −8,3 ms/cuadro a 3× (−15 %); en la aldea quieta | **No.** `--scale N` es una sola escala para todo. | `--gpu-bottom-1x on\|off` (+ `--gpu-bottom-1x-from N`) | 250–400 líneas, 4–5 ficheros, con una prueba de campo previa | Alto |
| 4 | Normales por vectores, sin GS (E59) | −5 a −12 % GPU (−2,7 a −5,5 ms a 3×) | **Parcial.** Sin GS por defecto (`--lighting-fixup vs`), pero con dos pasadas de cómputo y rotación por cuaternión en cada fragmento. | `--gpu-lighting-normals quat\|vectors` | 150–250 líneas, 6 ficheros | Medio |
| 5 | Lectura en el lugar de la retroalimentación (E81) | −2,4 ms/cuadro en la aldea a 3× (48,35 → 45,99) | **Parcial y por otro camino.** *Ping-pong*, copia incremental de filas, sin copias redundantes. Falta la extensión de Vulkan. | `--gpu-feedback-loop on\|off` | 300+ líneas, toca la capa `rhi` (Plume) | Alto; la ganancia restante es incierta |

**Orden recomendado** (el más barato y probable primero):

1. **E85, color del TEV.** Es una línea de lógica en el generador, ya existe el mecanismo de «clave de usuario» para encender y apagar variantes en un mismo NRO (`kUserShadersAsBefore`).
2. **E56, multiplicación.** Ya está. Se convierte en bandera sólo para que la A/B lo demuestre y para dejar la forma `zero` correcta a mano.
3. **E73–E75, pantalla de abajo a 1×.** Es la mayor ganancia conocida a 3×, pero la más difícil. Antes de codificar, una prueba corta de campo (sección 3.3).
4. **E59, vectores.** Primero medir sin código con `--lighting-fixup vs` contra `off` (el techo de lo que puede dar). Si no hay diferencia, no se hace.
5. **E81, lectura en el lugar.** Último. Primero contar `dst_copies` y `pingpongs` en la aldea. Si las copias ya son pocas, se descarta.

Antes de cualquier cosa hay un requisito común (sección 2.3): en la consola un NRO no recibe variables de entorno, sólo opciones. Las perillas `MH4N_*` del *renderer* no se pueden usar allí. Cada bandera nueva tiene que ser una opción del *runner* (`MH4N_OPTION`) y la A/B de un NRO tiene que alimentarse de una opción.

## 2. El *renderer* nativo: lo que hay que saber

### 2.1 Escala interna (`--scale N`)

| Qué | Dónde |
|---|---|
| Opción `--scale N`, 1 a `kMaxScale` = 10 | `src/gpu/native/native_gpu.cpp:8406` (registro), `:8481-8491` (lectura y *clamp*); `NativeOptions::scale` en `native_gpu.h:98`; `kMaxScale` en `native_gpu.h:114` |
| Una sola constante `scale_` por GPU, para todos los *targets* | `native_gpu.cpp:8026` (`const u32 scale_`), `:851` (constructor) |
| Un *target* guarda su escala (`Target::scale`, `:407`) y su imagen mide `width*scale × height*scale` | `GetTarget`, `:2148-2218` |
| Excepción: un mapa de sombras es siempre 1× (se le da `scale = 1`; un *target* ordinario que pasa a ser mapa de sombras se rehace a 1× con un `Blit`) | `:2157`, `:2192`; el dibujo usa `draw_scale = into_shadow_map ? 1 : scale_` en `:6311` |
| La memoria del invitado sigue a 1×. Cada *write-back* reduce (vecino más cercano), cada carga amplía | `src/gpu/native/scaled_screens.h` (cabecera) |
| La interfaz que ve la pantalla: `ScreenScale()` (`:1170`) y `ReadScaledScreen` | `display_mem/display_mem.cpp:98` fija `scale_` una vez para las dos pantallas; `:528-543` lee cada imagen como `rows*scale` |

Consecuencia: **las dos pantallas del juego se dibujan en un mismo *target* por turnos** (lo dice el comentario de `Ps1Draw3d`, `native_gpu.cpp:5883`: «MH4U draws both screens into one target in turns»). El híbrido, con su caché de superficies de Azahar, tenía una superficie por escala; el nativo tiene un *target* por dirección.

### 2.2 Tiempo de GPU por cuadro (la línea `view:`)

| Paso | Dónde |
|---|---|
| `Recorder::MarkFrame(Begin)` al abrir la primera grabación tras la última pantalla | `native_gpu.cpp:2040` (`EnsureRecording`) |
| `MarkFrame(End)` antes de enviar, en la transferencia de pantalla | `native_gpu.cpp:4555-4559` |
| Las dos marcas son *timestamps* de GPU (`vkCmdWriteTimestamp`) en un *query pool* | `src/gpu/backend/sync/timestamps.cpp:113` (`Recorder::MarkFrame`), `:207` (`Backend::FrameGpuTimeNs`) |
| Se leen sin esperar y se acumulan: `FrameGpuTimeTotalNs` → `pacing::g_gpu_total_ns` | `native_gpu.cpp:3945-3947` (`PaceGpu`); activo salvo `MH4N_GPU_TIME=1` o `MH4N_GPU_SPANS=0` (`GpuSpans()`, `:1680`) |
| La línea `view:` divide la diferencia del total entre los cuadros de juego de ese segundo | `src/horizon_display/horizon_display.cpp:136-160` (`StatsLoop`): `GPU %.2f ms/frame` |

Matices para comparar con el híbrido:

- Es el tiempo del **intervalo** entre el primer comando grabado de una pantalla y su envío, no un contador de pasadas. Suma las dos pantallas (arriba y abajo) de cada cuadro de juego: `g_gpu_total_ns` es el total y se divide por cuadros de juego. **En la consola sólo es comparable con el «GPU por cuadro» del híbrido (E82: 33,85 ms en la aldea a 3× y 461 MHz) después de multiplicarlo por 1,628** (E104). El nativo usa el `timestampPeriod` de NXVK, que dice 1 ns, pero la GPU cuenta a 614,4 MHz (E51). El híbrido ya lo corrige. Tampoco se verificó que los dos midan el mismo tramo de trabajo.
- Si no hay *timestamps* en el dispositivo, la línea dice `n/a`. Con NVK en la consola, E97 y E98 ya mostraron cifras (1–2 ms en el título a 1×, sin corregir).
- Los contadores finos (`MH4N_GPU_COUNTERS`, `FrameCounters` en `:1700-1760`: `dst_copies`, `pingpongs`, `fixup_draws`, `pull_draws`, `draw_us`…) son variables de entorno. No sirven en la consola sin la puerta de la sección 2.3.

### 2.3 Cómo se parametriza el *renderer* (y qué hay que añadir)

El *renderer* tiene **tres** mecanismos, y sólo uno sirve en la consola:

| Mecanismo | Ejemplos | ¿Sirve en Horizon? |
|---|---|---|
| Opciones del *runner* (`MH4N_OPTION("runner", "--x", ...)`), leídas por la fábrica de la GPU | `--scale`, `--target-textures on\|off`, `--async-screens on\|off`, `--lighting-fixup gs\|vs\|off\|auto` (`native_gpu.cpp:8406-8429`, lectura en `:8460-8495`, destino `NativeOptions`, `native_gpu.h:91-113`) | Sí. El estilo de las banderas nuevas es éste. |
| Variables de entorno `MH4N_*` | `MH4N_MUL`, `MH4N_EXACT_SHADERS`, `MH4N_GPU_COUNTERS`, `MH4N_AB`, `MH4N_AB_FEATURE`, `MH4N_SHADERS_BEFORE`… (más de 60 en `native_gpu.cpp`) | **No.** El NRO sólo recibe `argv`. La única `setenv` del árbol es la de NVK en `horizon_display.cpp:287`. |
| A/B por fases (`AbFrames`, `AbFeatures`, `AbOffFor("nombre")`, `native_gpu.cpp:~5644-5700`) | `MH4N_AB=<n>` alterna cada `2n` transferencias entre «todo encendido» y «la i-ésima apagada»; `shaders` apaga los redondeos y vuelve a generar los *pipelines* (`:927-929`) | Sólo si se alimenta desde una opción. |

Propuesta común a las cinco (cuesta ~25 líneas y se hace una vez):

1. Registrar `--gpu-ab N` (cuántas transferencias por fase) y `--gpu-ab-features a,b,c` como opciones del *runner*. La fábrica (`:8460`) llama a `::setenv("MH4N_AB", ...)` y `::setenv("MH4N_AB_FEATURE", ...)` **antes** de crear la GPU: `AbFrames()` y `AbFeatures()` leen la variable en una variable estática de función, la primera vez que se llaman.
2. Cada mejora registra además su propia bandera estática (`on|off`), para un NRO que quiere sólo un lado.
3. Cada mejora añade un nombre de fase (`"tevround"`, `"mul"`, `"bottom1x"`, `"normals"`, `"fbloop"`) y la rama `AbOffFor(...)` correspondiente junto a la de `shaders` (`:927`).

Esto replica la `--ab-states` del híbrido sin tocar el contrato de las opciones existentes.

### 2.4 Cómo se verifica la imagen en la PC

`tools/s7_view_pc.sh run` ejecuta G1 (1700 cuadros hasta el título) con `--gpu native-display --deterministic --shots <dir> --shot-every f100`, sobre lavapipe. Genera un `*_top.ppm` y un `*_bottom.ppm` cada 100 cuadros y `presented_<n>.ppm` del cuadro compuesto. Es determinista: dos corridas con la misma configuración dan los mismos ficheros.

Protocolo para cada bandera (en este orden):

1. **Apagada = línea de base.** Corrida con la bandera apagada y comparar byte a byte (`cmp`) con una corrida sin el parche. Debe ser idéntica; si no, el parche cambió algo que no debía.
2. **Encendida = la mejora.** Comparar contra la corrida apagada. La regla de aceptación depende de la mejora:
   - E56 (`plain` contra `rule`): la nota del decompilador dice que la aldea y la cacería de la arena dan los mismos píxeles; se espera `cmp` igual (en el título, seguro).
   - E85, E59, E73–E75: **no son idénticas bit a bit** y no deben serlo (el redondeo, la interpolación del marco y el muestreo cambian los últimos bits). Aceptación: la diferencia máxima por canal y el número de píxeles distintos, contra la línea de base de *cuadros consecutivos* (como hizo `mh4g_shots.py` en E56, E59, E85: «dentro de la línea de base»). Hace falta un comparador pequeño; no hay Python en Windows, se corre dentro de Docker.
3. **Limitación de la PC.** G1 llega sólo al título: allí no hay iluminación por fragmento relevante, ni la aldea, ni la pantalla de abajo a escala 3 con la interfaz del juego. Hay que contar los dibujos que alcanzó cada camino con los contadores (`fixup_draws`, `pull_draws`, `dst_copies`, `pingpongs`) antes de dar por buena la prueba. Una prueba que llegue a la aldea necesita otro guion de entradas (hoy no existe); es una dependencia de S7-05.

## 3. Las cinco mejoras

### 3.1 Color del TEV sin redondeo por etapa (E85)

**1. Qué hace en el híbrido.** Azahar redondea a 8 bits la salida de cada etapa del TEV (`Byteround` = `OpRound(x*255)/255`). E85 deja de redondear el **color** de cada etapa y conserva el redondeo del **alfa** (alimenta la prueba de alfa y la mezcla). Cada etapa sigue saturando a [0, 1] y el color final sigue redondeado. Parche: `0006-dekopon-gpu-sync.patch`, `spv_fs_shader_gen.cpp`, `FragmentModule::WriteTevStage`: `Id color_output{AppendColorCombiner(stage.color_op)}`, y el alfa de `Dot3_RGBA` se redondea aparte. Bits de A/B en `mh4g_fs_knockout` (512: sin redondeo del alfa; 4096: redondea el color como antes). Medida (E85, a 3× y 461 MHz): campo −4 ms por cuadro (69,2 % → 75,8 % de velocidad, 20,8 → 22,7 FPS); con el alfa también sin redondeo, −6 ms. Aldea: ruido, porque a 461 MHz la GPU no limita ahí. Imagen: diferencia 6,5–9,1 \|d\| en el campo, dentro de la línea de base (6,1–9,4). E86 lo dejó por defecto en la producción.

**2. Dónde está en el nativo.** `src/gpu/fragment/generator.cpp`, `WriteTevStage`:

- `:627` — `vec3 color_output_N = byteround(<combinador de color>)` (el redondeo que E85 quita).
- `:646` — `alpha_output_N = byteround(<combinador de alfa>)` (se conserva).
- `:655-660` — el `clamp` a [0, 1] después del producto por la escala, se conserva.
- `:545` `AsBefore()` y `:549-580` `Rounded(...)`: **ya evitan el redondeo cuando el operando ya es un valor redondeado** (color primario redondeado, salida de la etapa anterior, búfer del combinador). Es una optimización exacta bit a bit, no equivale a E85: ahorra el redondeo cuando se sabe que es la identidad. Cuando el combinador suma, multiplica o interpola, el redondeo de la salida se hace siempre.
- `:233-246` `byteround` (`round(x * 255.0) * (1.0 / 255.0)`) y `:722-731` el redondeo final del color (se conserva).

Ya existe el mecanismo para variantes en una misma corrida: `kUserShadersAsBefore` (bit 31 de `UserConfig::raw`, `src/gpu/fragment/key.h:341-343`), puesto por `MakeKey` (`key.cpp:250-252`) mientras `ShadersAsBefore()` está activo, y leído por el generador con `AsBefore()`. «Las claves marcadas son otros *pipelines*, así que una corrida dibuja de las dos maneras.» El texto de ese comentario describe el uso exacto que necesitamos.

**3. Propuesta de port.**

- `key.h`: añadir `inline constexpr u32 kUserTevColorUnrounded = 1u << 30;` junto a `kUserShadersAsBefore`, más `SetTevColorUnrounded(bool)` / `TevColorUnrounded()` (un `std::atomic<bool>` como el de `key.cpp:255-264`).
- `key.cpp:250`: `if (TevColorUnrounded()) key.user.raw |= kUserTevColorUnrounded;` (una línea). La clave cambia, así que la caché de *pipelines* en disco y la lista no se mezclan con las del modo exacto; **no hay que subir la versión de la caché**, pero hay que comprobar que `kUserShadersAsBefore` ya recorre el mismo camino de la lista de claves (`pipeline/key_codec.cpp`): el campo `user` ya se guarda entero.
- `generator.cpp:627`: si el bit está puesto y la operación no es `Dot3_RGBA`, escribir `vec3 color_output_N = <combinador>;` sin `byteround`. Para `Dot3_RGBA` (`:643-645`) el alfa se toma del color: redondearlo, como el híbrido (`Byteround(OpCompositeExtract(...))`). Hay que revisar `buffer_rounded_` / `next_buffer_rounded_` (`:672`): con el bit puesto, la salida de una etapa **ya no está redondeada**, así que `Rounded()` debe devolver `false` para ella (para no saltarse un redondeo que sí hace falta en etapas posteriores). Lo más simple: `Rounded()` devuelve `false` si el bit está puesto, salvo para el color primario y el alfa.
- Bandera: `--gpu-tev-round on|off` (por defecto `on` = exacto, como hoy). `off` llama a `SetTevColorUnrounded(true)` y, si hay A/B, `AbOffFor("tevround")` alterna igual que `shaders` en `native_gpu.cpp:927-929`, con `fragment_state_->Invalidate()`.

**Verificación en la PC.** Apagada: `cmp` idéntica a la corrida sin parche. Encendida: no idéntica (el último bit de cada etapa cambia); medir diferencia máxima y píxeles distintos contra dos cuadros consecutivos de la misma corrida. En el título casi no hay cadenas de TEV con redondeo observable; hay que revisar el recuento de dibujos con más de un combinador activo.

**4. Riesgo y tamaño.** ~30 líneas en 3 ficheros (`key.h`, `key.cpp`, `generator.cpp`) más la opción. Riesgo bajo; el único cuidado es `Rounded()`. Tiene sentido a cualquier escala, pero la ganancia es por píxel, así que es mayor a 3×.

### 3.2 `fmulz` en los *shaders* de vértices (E56)

**1. Qué hace en el híbrido.** La regla de multiplicación de la PICA (0 × ∞ = 0, NaN se conserva) en Azahar son ~7 instrucciones por producto. E56 la reescribe como `mix(product, 0, min(|a|, |b|) == 0)`, que NIR convierte en `fmulz` y NAK en un `FMUL.DNZ`, una sola instrucción. `0006`, `vk_shader_disk_cache`/`MulRule` (la variante «regla» se restaura por reemplazo de texto) y `gpu_thread.h` (`mh4g_mul`, `MulMode`, `MulSalt`). Medida (E56): GPU por cuadro regla / `zero` / simple: aldea 1× 30,19 / 18,44 / 18,83 ms (−39 %), aldea 2× 44,82 / 34,20 / 34,69, punto fijo 1× 20,48 / 13,38 / 13,78. En NAK, el *shader* de vértices más usado baja de 2548 a 930 instrucciones (16 429 → 3681 ciclos estáticos). La imagen no cambia (dentro de la línea de base). La forma «simple» rinde igual pero pierde 0 × ∞ = 0.

**2. Dónde está en el nativo: ya está, por defecto.** `src/gpu/shader/glsl_decompiler.cpp:1050-1080` (`Generate()`):

- Con `exact` falso y `MH4N_MUL` ausente, `mul_mode == 2` («plain»): `vec4 sanitize_mul(vec4 lhs, vec4 rhs) { return lhs * rhs; }`. Es la forma «simple» de E56.
- `MH4N_MUL=zero` da `mix(lhs*rhs, vec4(0.0), zero)` con `zero = equal(lhs,0) | equal(rhs,0)` calculado con `uvec4`. **No es la forma `min(|a|,|b|) == 0`** que NIR reconoce como `fmulz`; es dudoso que NAK la compile a una sola instrucción.
- `MH4N_MUL=rule` (o `exact` verdadero): la regla de Azahar con las pruebas de NaN sobre los bits.
- `exact` viene de `exact_shaders_` (`native_gpu.cpp:8030-8035`, sólo `MH4N_EXACT_SHADERS=1`), `:6477`, y viaja en la clave del *shader* de vértices (`exact_arithmetic`, bit 8 de la palabra de banderas, `pipeline_builder.cpp:133` y `:168`; `vertex_shader.cpp:105`). El comentario del código dice que la regla costaba 2,5 ms de un cuadro de 42 en un teléfono y que las corridas deterministas de la aldea y de la arena dan los mismos píxeles sin ella.
- El camino de la CPU para vértices (`cpuvertex/shader_interpreter.cpp`) no pasa por la GPU: no cambia nada.

Estado: **4u-native tiene la mejora completa** en su variante por defecto. La ganancia de portar *algo más* es esperable ~0.

**3. Propuesta.** No hay nada que portar para el rendimiento. Sólo dos cosas pequeñas:

- Una opción `--gpu-vs-mul plain|zero|rule` (por defecto `plain`, el estado actual), que sustituye la lectura de `MH4N_MUL` (variable estática de función, `:1056`) por un `std::atomic<int>` fijado por la opción. Como cambia el texto del *shader*, entra en la clave: dos bits nuevos (64 y 128) en la palabra de banderas de `pipeline_builder.cpp:133/168` y en `VertexShaderConfig` (`vertex_shader.h:245`), y en el hash (`vertex_shader.cpp:105`). El campo viaja a la lista guardada de *pipelines*: **versionar** `pipeline_builder.cpp` (es un formato en disco; una lista vieja con bits desconocidos debe dar un error limpio o ignorarse como la de `ps1`, `:168` «never set in a source saved before it»).
- Reescribir la variante `zero` a la forma de E56 (`mix(product, vec4(0.0), equal(min(abs(lhs), abs(rhs)), vec4(0.0)))`) para que NAK la reduzca a `fmulz`. Sólo vale la pena si el director quiere 0 × ∞ = 0 sin pagar la regla.

**Verificación.** `cmp` entre `plain` y `rule` en G1: se espera igual. Es la única mejora que debería dar imagen idéntica. En consola, una A/B `plain` contra `rule` mide lo que ya se ganó; no es el objetivo de S7-06, pero deja el dato.

**4. Riesgo.** Bajo. ~40 líneas. Sólo ayuda a cualquier escala por el costo por vértice (no por píxel).

### 3.3 Pantalla de abajo a escala 1 (E73–E75)

**1. Qué hace en el híbrido.** Con el diseño «Large top» del director la pantalla de abajo se ve a 0,67× en 1280×720: sus píxeles por encima de 1× no se ven nunca. A 3× cuestan ~8–9 ms por cuadro (E62). `mh4g_bottom_1x` dibuja la pantalla de abajo a escala 1 mientras la resolución interna es mayor. Parche `0006`, `gpu_thread.h` (`mh4g_bottom_1x`, `mh4g_bottom_min_scale`, `Mh4gKeepBottom`), `rasterizer_cache.h` (`GetFramebufferSurfaces` reconoce sus dibujos por el *viewport*; `CopySurface` y `ValidateByReinterpretation` bajan la imagen de arriba a 1× en lugar de subir la de abajo; `InvalidateRegion` conserva las superficies de escala 1). Las superficies se conservan registradas entre cuadros (E74: `creates=0` en régimen, contra ~27/s). Por defecto desde 3× (E75). Medida:

- E73, 3×: GPU por cuadro 57,21 → 48,90 ms (−8,3, −15 %); pasada de abajo 9,04 → 1,19 ms; velocidad 55,9 → 66,4 %.
- E74, 3×: velocidad 55,1 → 72,2 %, p99 283 → 99 ms. A 2× **no** gana: la velocidad baja ~5 % porque las dos copias por cuadro cargan el hilo de GPU (límite en la aldea quieta a 2×).
- E75 (por defecto desde 3×): 3× a 91,2 % de velocidad y GPU 48,2 ms.

Sólo tiene sentido a 3× o más (y con la disposición en que la pantalla de abajo se ve a escala reducida: `Mode::Large`, parche `0053`).

**2. Dónde está en el nativo: no existe.** Lo más cercano:

| Mecanismo | Dónde | Qué da |
|---|---|---|
| Mapa de sombras a 1× | `GetTarget`, `native_gpu.cpp:2148-2218` | Prueba de que un *target* puede tener una escala distinta de `scale_` y que el resto del código lo acepta (`Target::scale`; las transferencias comprueban `t->scale != scale_`, `:4253`). |
| Pantalla táctil oculta | `NoteScreenTransfer`, `:1283-1345`; `touch_phase_`, `touch_source_`, `touch_turn_hidden_`, `touch_skip_enabled_` (`:8170-8200`) | Sabe cuándo empieza y termina el turno de la pantalla táctil (la alternancia de transferencias de 240×320 y las demás, `transfer_alternations_ >= 4`) y puede dejar sus dibujos fuera de la imagen (`DrawImpl`, `:6331`). Se usa sólo cuando la pantalla de abajo está **oculta** (Mali, `MH4N_TOUCH_SKIP`). |
| Imagen a escala N para la pantalla | `DrawScaledScreen` / `ScaledScreen` (`:614`) | La imagen que va a la pantalla se arma con `scale_` (`:4313`), y `display_mem.cpp:98` toma **una** escala para las dos pantallas. |

El obstáculo es el que ya se vio: arriba y abajo comparten un *target* por turnos. Un segundo *target* de escala 1 en la misma dirección rompería las suposiciones de «un *target* por dirección» (`FindTarget`, `UseTarget` que «escribe el otro de vuelta», `DirtyOverlaps`, `MarkStale`): cada cambio de turno costaría un *write-back* (espera de GPU).

**3. Propuesta.** Dos caminos; sólo el primero parece viable.

*A (preferida): reutilizar el turno oculto.* Cuando `--gpu-bottom-1x on` y `scale_ >= --gpu-bottom-1x-from` (3), el turno táctil (`touch_phase_`-como, pero sin ocultarlo) dibuja en una **imagen lateral** de 1×: un `Target` privado `touch1x_`, que no está en `targets_` (así `FindTarget` nunca lo ve). El `Target` de arriba no se toca, como cuando se oculta. La transferencia táctil que termina el turno toma su imagen de `touch1x_` (a 1×) y, para la memoria del invitado, hace la instantánea de 1× que el modo oculto ya hace («its snapshot is still taken, for its framebuffer's memory»). Pasos:

1. `native_gpu.cpp`: `DrawImpl` (cerca de `:6311-6335`): en el turno táctil con el modo activo, `draw_scale = 1` y el destino es `touch1x_`. Reutiliza `PreparePingPong` y la copia gemela del propio *target* para las lecturas de sí mismo.
2. `DrawScaledScreen` (`~:4313`): una transferencia táctil dibuja su imagen desde `touch1x_` con `n = 1`. `ScaledScreen` (`:614`) ya guarda su ancho y alto: verificar que no asuma `scale_`.
3. `scaled_screens.h` y `display_mem/display_mem.cpp:98, 528-543`: la escala deja de ser una por GPU. `ScreenScale()` pasa a ser por pantalla (o `ReadScaledScreen` devuelve el tamaño de lo que da: `rows`, `stride`, ya vienen de allí). `swapchain/presenter.cpp` compone con los rectángulos de `screen_layout` («CPU pixels at the renderer's scale», `horizon_display.cpp:10-13`): comprobar que acepta una imagen más chica para la pantalla de abajo.
4. Bandera `--gpu-bottom-1x on|off|auto` (auto: encendida si `scale >= 3` y `--layout large`) y `--gpu-bottom-1x-from N`; A/B con `AbOffFor("bottom1x")`.

*B (descartada de entrada): un `Target` más por dirección con escala 1.* Rompe la unicidad por dirección.

**Antes de escribir código: una prueba de campo corta.** Medir con `MH4N_GPU_COUNTERS` y `MH4N_TOUCH_HIDDEN=1` (variables de entorno: **en la PC**, no en la consola) en una corrida que llegue a un menú o a la aldea cuánto cuesta el turno táctil a 3×. `MH4N_TOUCH_HIDDEN=1` deja el turno fuera: da el techo de lo que puede ganar el modo (en el híbrido, 9 ms → 1,2 ms de la pasada de abajo). En la consola se obtiene lo mismo con la pantalla táctil oculta (`SetTouchScreenShown(false)`, ya conectada a `touch_shown_`), si la interfaz de la consola puede ocultarla.

**Verificación en la PC.** Arriba: idéntica (`cmp`) a la corrida con el modo apagado, bit a bit (la pantalla de arriba no la toca). Abajo: no idéntica; la imagen de 1× ampliada con vecino más cercano debe parecerse a la de 3× reducida; medir con el comparador y mirar la hoja de diferencias. Comprobar que la memoria del invitado de la pantalla de abajo (captura `--shots`) es la misma que con el modo apagado.

**4. Riesgo y tamaño.** 250–400 líneas en `native_gpu.cpp`, `scaled_screens.h`, `display_mem.cpp`, `presenter.cpp` (y su prueba). **Riesgo alto**: la ruta de lecturas de sí mismo, el *write-back* y el turno táctil son de lo más delicado del *renderer* (los comentarios de 1.0.2 de `NoteScreenTransfer` lo muestran). Sólo a 3×; a 2× el híbrido perdió ~5 % de velocidad (E74).

**Hecho (S7-05, 1 de diciembre de 2026, opción A):** el parche [`0070`](../../runtime/switch_native/patches-mh4n/0070-bottom-screen-at-1x.patch) dibuja el turno de la pantalla táctil en una imagen propia de 1× (`--gpu-bottom-1x on`, `--gpu-bottom-1x-from N`; apagado por defecto), sin tocar `presenter.cpp`: el compositor ya usa el tamaño de cada pantalla. Probado sólo en la PC; falta la consola ([guía de la sesión 12](../testing/s7-05-consola-12.md)).

### 3.4 Normales por vectores, sin GS (E59)

**1. Qué hace en el híbrido.** En Azahar el *vertex shader* da un cuaternión por vértice y un *geometry shader* fijo (`use_geometry_shader`) lo corrige por triángulo: niega el cuaternión de un vértice si su producto escalar con el del primer vértice es negativo; el fragmento interpola el cuaternión, lo normaliza y rota dos veces. E59 (`mh4g_vectors`): el VS rota **una vez por vértice** y entrega el normal y la tangente; el *fragment shader* los normaliza, vuelve a hacer perpendicular la tangente y arma el marco (`n`, `t`, `n × t`), sin GS. El signo del cuaternión deja de importar (q y −q rotan igual). Parches: `0006`, `vk_shader_disk_cache.cpp` (`Mh4gVsGsFor`, `Mh4gVsGs`), `spv_fs_shader_gen.cpp` (`Mh4gVectors`, la rama que reemplaza `quaternion_rotate`; `normquat.xyz` = normal, `normquat.w` = tangente.x, `location = 8` = tangente.yz), VS trivial con su versión. Medida (E59):

| Escena | Dekopon (GS) | Vectores | Ninguno |
|---|---|---|---|
| Aldea 2× | 31,79 ms | 28,04 | 28,95 |
| Aldea 3× | 62,05 | 56,51 | 57,64 |
| Punto fijo 2× | 28,81 | 26,49 | 26,87 |
| Punto fijo 3× | 54,85 | 52,19 | 52,58 |

Es decir −4,9 a −11,8 % (−2,7 a −5,5 ms a 3×). La imagen queda dentro de la línea de base (0,92–1,08 contra 0,91–1,45 en el punto fijo). Un dibujo cuesta 41,4 µs con el GS, 35,9 con vectores, 36,5 sin nada.

**2. Dónde está en el nativo: parcial.**

| Pieza | Dónde |
|---|---|
| El FS interpola `normquat`, lo normaliza y rota dos veces (normal y tangente) por fragmento | `src/gpu/fragment/lighting/lighting.cpp:345-347` (`WriteLighting`); `quaternion_rotate` en `generator.cpp:229-231` |
| El VS escribe `normquat = GetVertexQuaternion()` | `src/gpu/shader/vertex_shader.cpp:507, 585, 623`; salida `location 6` (`vertex_shader.h:150`), `view` en la 7 |
| El camino de la CPU escribe el cuaternión ya negado por triángulo (`flip_quaternion`) | `src/gpu/cpuvertex/triangle_batch.cpp:57, 71-72`; la etapa de vértice «trivial» es SPIR-V precompilado (`trivial_vertex_spv.inc` y `_v11.inc`, generado por `tools/native/spirv_inc.py` desde `shaders/trivial.vert`) |
| La corrección del GS de Azahar, tres modos (`--lighting-fixup gs\|vs\|off\|auto`) | `native_gpu.cpp:1818-1835` (elección), `:8426`; GS en `fragment/lighting/fixup.cpp` (`normquat = mix(vtx_quat, -vtx_quat, quats_opposite)`, `:118`) |
| **Modo `vs` (por defecto en toda GPU; el comentario de `:1824` dice que en una Adreno 830 a 3× el GS costaba 8–10 % más)** | `vertex_shader.h:65-100`, `vertex_shader.cpp:230-400, 454-560`, `native_gpu.cpp:6467-6480`. Dos pasadas de cómputo antes de los dibujos (`quaternion_compute`: una invocación por vértice que corre el programa del VS y guarda el cuaternión; `FlipPassGlsl`: una por esquina, que decide el signo) y el dibujo se hace indexado, con el VS **leyendo sus vértices del *ring*** (`pull_fixup`, un VS sin entradas de vértice). |

Así que el nativo **ya no tiene el GS** (equivalente parcial), pero lo reemplaza por dos pasadas de cómputo, un VS «de tirón» y un buffer de índices por dibujo iluminado. El costo por fragmento (normalizar el cuaternión y rotar dos veces) sigue igual al de Azahar. Con vectores desaparecen **las dos pasadas, el modo de tirón y la lista de índices**: no hace falta decidir el signo.

**3. Propuesta de port.**

- **Primero, medir sin código.** En la consola: `--lighting-fixup vs` contra `--lighting-fixup off` en la aldea a 3×, en dos NRO o en dos corridas. `off` pierde la corrección del signo (la imagen sale mal en algunos triángulos), pero da el techo de lo que ganaría quitar el costo de la corrección. Con `MH4N_GPU_COUNTERS` en la PC se ve cuántos `fixup_draws`, `pull_draws` y vértices (`pull_vertices`) hay por cuadro. Si `vs` ≈ `off`, **no se hace** E59 en el nativo.
- **Si se hace:** bandera `--gpu-lighting-normals quat|vectors` (por defecto `quat`).
  1. `vertex_shader.cpp:585-623` (VS con una etapa normal): con `vectors`, calcular `n = rotate(q, (0,0,1))` y `t = rotate(q, (1,0,0))` en el VS, y escribir `normquat = vec4(n, t.x)` y una salida nueva `location 8 = t.yz`. Las variables `quat` ya están en el *shader* (`GetVertexQuaternion`). Entra en la clave: otro bit en la palabra de banderas (`pipeline_builder.cpp:133/168`, `vertex_shader.cpp:105`, `VertexShaderConfig`), y la versión de la lista guardada.
  2. `lighting.cpp:345-347`: con la clave `vectors`, el marco como en el híbrido (`n = normalize(normquat.xyz)`, `t = normalize(t_in - n·dot(n, t_in))`, `b = cross(n, t)`). **Mejor que el híbrido:** el generador nativo ya conoce, en el modo especializado (`e.specialised()`), si no hay *bump mapping* (`surface_normal` y `surface_tangent` son constantes (0,0,1) y (1,0,0)): el resultado es sencillamente `n` y `t`, sin ninguna multiplicación.
  3. Entrada nueva `layout(location = 8) in vec2 tangent_yz` en `generator.cpp:359` (DefineInterface) y en el FS del modo *ubershader*.
  4. El camino de la CPU y el VS trivial: `triangle_batch.cpp:57-72` y `trivial.vert` (hay que regenerar `trivial_vertex_spv.inc` y `_v11.inc` con `tools/native/spirv_inc.py`, fuera de la consola). La alternativa más barata: que el camino de la CPU siga dando cuaternión y, para esos dibujos, el FS mantenga `quat` (otra clave). Se decide con el recuento de dibujos de la CPU en la escena.
  5. La clave del *fragment shader* necesita el mismo bit (`UserConfig`, bit 29), igual que el de E85.
  6. Con `vectors`, el modo `pull_fixup` deja de ser necesario para ese dibujo: en `native_gpu.cpp:6467-6480`, `needs.fixup_gs && fixup_mode_ == Vs` pasa a ser falso si `vectors` está puesto. Ahí está la ganancia real en el nativo.
- Intercambiar con la A/B: `AbOffFor("normals")`.

**Verificación en la PC.** `vectors` no es idéntica a `quat` (se interpola el marco, no el cuaternión): medir con el comparador, contra la línea de base de cuadros consecutivos. La prueba numérica de E59 (el marco coincide en cada vértice con la rotación del cuaternión, con q y −q) se puede repetir con `native/tests` (hay `gpu_shader_test`). El título casi no usa iluminación por fragmento: usar los contadores (`fixup_draws`) para ver qué se probó.

**4. Riesgo y tamaño.** 150–250 líneas en `vertex_shader.cpp`, `lighting.cpp`, `generator.cpp`, `key.h/.cpp`, `pipeline_builder.cpp`, `triangle_batch.cpp` y el SPIR-V regenerado. Medio: toca el formato en disco de la lista de *pipelines*, la ubershader y el camino de la CPU. Ganancia incierta hasta medir `vs` contra `off`.

### 3.5 Lectura en el lugar de la retroalimentación (E81)

**1. Qué hace en el híbrido.** Un dibujo que lee su propio destino de color (la corrección de color de MH4U lo hace en dos dibujos) lo copiaba entero (`Surface::CopyImageView`) y terminaba la pasada. Con `VK_EXT_attachment_feedback_loop_layout` el dibujo lo muestrea en el lugar: la extensión y su *feature* se activan en `Instance`, los formatos de color tienen el uso `eAttachmentFeedbackLoopEXT`, cada *render pass* deja el *attachment* de color en ese *layout* y declara una dependencia de su *subpass* hacia sí mismo, los *pipelines* llevan el *flag* de retroalimentación, `SyncTextureUnits` enlaza la vista del destino en ese *layout* y `Draw` pone una barrera de memoria por región dentro de la pasada. Parche `0006`: `vk_instance.cpp`, `vk_render_manager.cpp` (`CreateRenderPass(..., color_feedback_loop)`), `vk_rasterizer.cpp` (la rama `mh4g_feedback_loop`, `mh4g_feedback_barrier`), `gpu_thread.h` (`mh4g_feedback_loop`). Medida (E81, 3×, GPU a 307 MHz): aldea GPU por cuadro 48,35 → 45,99 ms (−2,4 ms, −4,9 %), FPS 19,22 → 19,96, p99 108,0 → 95,2 ms; misión 51,31 → 49,16 ms. Sin errores de Vulkan en ~13 minutos. `mh4g-fb`: con copia 14 835 copias y 314 lecturas en el lugar; en el lugar, 232 y 14 773.

**2. Dónde está en el nativo: otro camino, mismo problema, menos copias.**

| Caso | Dónde | Qué hace |
|---|---|---|
| Un dibujo muestrea el *target* al que dibuja (`TargetAsTexture`) | `native_gpu.cpp:5218-5340` | Marca `self_sampled_`, termina la pasada y usa el **gemelo** del *target* (`found->twin`), que se mantiene entre dibujos y se pone al día **sólo en las filas que cambiaron** (`twin_rows`, `TwinSame`, `TwinDiffers`, la copia `CopyImages`, `:5320-5345`). |
| **Ping-pong** (`PingPongBox`, `:5545`, `MH4N_PINGPONG`; `PreparePingPong` `:5704`, `CommitPingPong` `:5809`) | | Si el dibujo reemplaza **todos** los píxeles de su caja (como la corrección de color de pantalla completa), muestrea el *target* mismo y **dibuja en el gemelo**, que luego pasa a ser el *target*. Casi sin copias: sólo lo que el gemelo no tiene fuera de la caja. |
| Lectura del destino por el *shader* (mezcla `Min`/`Max` o operación lógica emuladas) | `compose.cpp:420-430` (`needs.dst_copy` → `rec.FeedbackCopy`) | Copia el *target* completo a un gemelo (`gpu/backend/targets/ops.cpp:350`, `Recorder::FeedbackCopy`, todos los *mips*), contada como `dst_copies`. No hay lectura en el lugar. |
| Extensión `VK_EXT_attachment_feedback_loop_layout` | `grep` en `src/` y `third_party/rhi`: **sólo aparece en las cabeceras de Vulkan**. Ningún uso. | El `rhi` (Plume, `gpu/backend/core/device.cpp`) no la pide ni la usa. |

Resultado: el caso que E81 optimizó (la corrección de color, que reemplaza toda la caja) **ya lo cubre el *ping-pong* sin copia**, y los demás casos de auto-muestreo copian sólo las filas sucias. Lo que queda por copia completa son los dibujos que leen el destino en el *shader* (`dst_copies`), que en MH4U son pocos.

**3. Propuesta.** No se codifica hasta medir:

1. En la PC (o con el contador impreso por la consola): en la aldea, `dst_copies` y `pingpongs` por cuadro, y los píxeles copiados por `twin_rows`. Si `dst_copies + twin_rows` es una fracción pequeña de los ~14 000 que el híbrido tenía (E81), no hay nada que ganar.
2. Si queda trabajo: la lectura en el lugar exige tocar la capa `rhi`. Habría que (a) activar la extensión y su *feature* en `device.cpp` (cerca de la línea 172, donde ya se lee `dynamic_rendering`), (b) dejar el *attachment* de color en el *layout* `eAttachmentFeedbackLoopOptimalEXT` y declarar la dependencia del *subpass* consigo mismo, (c) poner el *flag* de retroalimentación en los *pipelines* de dibujos que leen su destino, y (d) una barrera dentro de la pasada. El `Recorder` de Plume usa una sola disposición (`GENERAL`) y `setFramebuffer`; es un cambio de la capa de abstracción, no del *renderer*.
3. Bandera `--gpu-feedback-loop on|off` y `AbOffFor("fbloop")`.

**Verificación.** La imagen debe ser idéntica bit a bit (misma lectura, misma escritura, sólo cambia dónde se lee): `cmp` entre encendido y apagado. Lavapipe no anuncia la extensión; **no se puede probar en la PC**. Sólo se prueba en la consola (que ya la tiene con NVK, E81), por lo que es la mejora con peor cobertura de PC.

**4. Riesgo y tamaño.** 300+ líneas en `third_party/rhi` y `gpu/backend`, sin prueba en la PC. Riesgo alto, ganancia posiblemente cercana a 0. Última en la cola.

## 4. Lo que 4u-native tiene y el híbrido no (y pesa a 3×)

| Optimización de 4u-native | Dónde | Por qué importa a 3× |
|---|---|---|
| **Ping-pong** de dibujos que reemplazan toda su caja, sin copia | `native_gpu.cpp:5545` (`PingPongBox`) | Quita la copia del E81 en los filtros de pantalla completa. |
| **Copia incremental** del gemelo (sólo las filas sucias; `MH4N_HANDOVER_COLUMNS`, `MH4N_LAZY_TILES`) | `:5320-5345` | El híbrido copiaba la imagen entera. |
| **Dibujos de teselas** (`DrawTiles`, `MH4N_TILE_DRAW`) en lugar de copiar las de otro *target* | `:2781` | Menos copias entre *targets*. |
| **Primer dibujo que escribe todo** → `LoadOp::DontCare`/limpieza en lugar de carga (`FirstDrawClears`) | `:5566-5600` | A 3× la carga de un *target* de 1200×720 pesa. |
| **Fragment shaders especializados** por clave, con valores conocidos plegados (`e.specialised()`, `AsBefore`, `Rounded`), más un *ubershader* mientras se compila el específico en segundo plano | `fragment/generator.cpp`, `pipeline/caching_provider.cpp` | El costo por píxel es el límite a 3× (E57). El híbrido (Azahar) especializa por configuración, pero no pliega valores conocidos como éste. |
| **Pantalla de arriba desde el *target* mismo** (`MH4N_TARGET_SCREENS`) y **pantallas asíncronas** (`--async-screens`): la transferencia de pantalla va a la GPU, sin esperar | `scaled_screens.h`, `native_gpu.cpp:3027` | Sin la espera de GPU en cada transferencia. |
| **Los dibujos de la pantalla táctil oculta se omiten** (`touch_skip`) | `:1283`, `:8170` | No aplica con el diseño «Large top» (la de abajo se ve), pero sirve a otras disposiciones. |
| Presupuesto de texturas y decodificación asíncrona, subida adelantada (`MH4N_UPLOAD_AHEAD`) | `native_gpu.cpp:4886`, `texture/` | Menos paradas del hilo de GPU. |
| `AdaptGpuFrames`: 2 o 3 cuadros en vuelo según si la GPU es el límite | `:3952-4000` | Pone la GPU a trabajar sin esperar. |

Y lo contrario, un costo que el híbrido **no** tiene: **la imagen llega a la pantalla por memoria de la CPU.** `horizon_display` y `display_mem` publican los cuadros como «CPU pixels at the renderer's scale» (`horizon_display.cpp:10-13`): la GPU lee cada pantalla a un búfer y el presentador la sube de nuevo. A 3× son 1200×720 + 960×720 píxeles RGBA8 por cuadro de juego, ~6,2 MB de lectura y ~6,2 MB de subida. El camino «sin lectura» de 4u-native (`SetSharedScreens`, imágenes compartidas) está pensado para Android (`AHardwareBuffer`). Esto aumenta el valor del 3.3: la pantalla de abajo a 1× baja su parte de 2,8 MB a 0,3 MB. Hay que medirlo (en `MH4N_GPU_COUNTERS`, `writeback_kb`/`load_kb` y el tiempo de lectura) antes de S7-06, porque cambia lo que significa «GPU por cuadro» comparado con el híbrido, cuyo presentador es de GPU a GPU.

## 5. Preguntas abiertas y dependencias

| Pregunta | Cómo se contesta | Bloquea |
|---|---|---|
| ¿Cuánto cuesta cada camino en la aldea a 3×, 461 MHz? | Una corrida de consola con `--gpu-ab` y contadores (sección 2.3): no hay NRO que lo haga todavía | Las cinco banderas |
| ¿Cómo llega la PC a la aldea? | Un guion de entradas más largo que G1 (hoy sólo llega al título) | La verificación de 3.3 y 3.4 |
| ¿`--lighting-fixup vs` contra `off` en la consola? | Dos opciones ya existentes, sin código | 3.4 |
| ¿`dst_copies` y `pingpongs` en la aldea? | `MH4N_GPU_COUNTERS` en la PC, o la puerta de la sección 2.3 en la consola | 3.5 |
| ¿Se puede ocultar la pantalla táctil desde la interfaz de la consola? | `SetTouchScreenShown` ya existe en el *renderer*; falta quién lo llame | 3.3 (prueba previa) |
| ¿Hay que versionar la lista de *pipelines* en disco? | Sí si se agregan bits a la clave de VS (E56, E59): `pipeline_builder.cpp:133/168` | 3.2 y 3.4 |

## 6. Tabla de las banderas

| Bandera | Valores | Defecto | Sustituye a | Fase de A/B |
|---|---|---|---|---|
| `--gpu-ab N` / `--gpu-ab-features lista` | N transferencias por fase / nombres | apagada | `MH4N_AB`, `MH4N_AB_FEATURE` (sólo entorno) | todas |
| `--gpu-tev-round` | `on` (exacto), `off` (sin redondeo del color por etapa) | `on` | nada (nuevo) | `tevround` |
| `--gpu-vs-mul` | `plain`, `zero`, `rule` | `plain` | `MH4N_MUL` | `mul` |
| `--gpu-bottom-1x` / `--gpu-bottom-1x-from N` | `on`, `off`, `auto` / escala mínima | `off` en el primer NRO | nada (nuevo) | `bottom1x` |
| `--gpu-lighting-normals` | `quat`, `vectors` | `quat` | nada (nuevo); convive con `--lighting-fixup` | `normals` |
| `--gpu-feedback-loop` | `on`, `off` | `off` | nada (nuevo) | `fbloop` |

El orden de la tabla es el de la sección 1.
