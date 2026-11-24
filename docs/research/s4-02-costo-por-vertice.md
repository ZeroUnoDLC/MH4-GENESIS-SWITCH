# S4-02: por qué cada vértice y cada dibujo cuestan tanto en la GPU

Lectura de código del 25 de noviembre de 2026, sin sesión en la consola. Parte de los datos de E55. Cada hallazgo indica su tipo:
- **Medición:** números de E55, releídos.
- **Código:** lectura de fuentes de la revisión citada.
- **Documentación:** resultados que declaran los mantenedores.
- **Inferencia:** consecuencias para este proyecto.
- **Pendiente:** pruebas que todavía hay que hacer en la consola.

## Revisiones y alcance

| Referencia | Revisión | Interés |
|---|---|---|
| NXVK (NVK de Mesa 26.2.2 con el compilador NAK) | `a5841f80f805` | El camino de cada dibujo en el driver y el compilador de *shaders* para SM53. |
| Dekopon, con los parches `0001`–`0010` | `dfba28f5e534` | Lo que se graba en cada dibujo y el traductor de *shaders* de vértices de la PICA (`glsl_shader_decompiler.cpp`, sin parches nuestros). |
| `khorne-hub/4u-native` | `cd1b36ed502c` | Su traductor de *shaders* de la PICA (`mh4n/native/src/gpu/shader/glsl_decompiler.cpp`). |
| Log de E55 | `artifacts/S4-02-20261125/run-s402.log` | Ráfagas `mh4g-gpu-draw` y la línea `mh4g: graphics` (línea 9). |

## Lo que dicen los datos de E55, releídos

- **Medición.** **El costo por vértice manda.** En la aldea a 1×, los dibujos con *geometry shader* se llevan el 84 % del tiempo de cada ráfaga: entre 45,8 y 48,0 ms de entre 54,8 y 57,7. Son ~740 dibujos con ~350 vértices de media. Los dibujos grandes (1024–4095 vértices) cuestan 244 µs a 1× y 264 µs a 3×, con ~1930 vértices: **~127 ns por vértice**, casi sin depender de la resolución.
- **Medición.** **El costo fijo por dibujo es menor de lo que dio el ajuste de E55.** Los dibujos del camino por software (~9 vértices) cuestan 6,3–8,1 µs a 1× y ~28 µs a 3×, así que crecen con los píxeles. Con *t* = *f* + *p*·*s* (*s* = 1 o 9), queda *f* ≈ 4,5 µs y *p* ≈ 2,6 µs. Los ~15 µs fijos de E55 eran en buena parte los píxeles de los dibujos chicos, que suelen ser cuadrados de pantalla completa.
- **Inferencia.** Con ~850 dibujos por cuadro, el costo fijo real ronda los **~4 ms por cuadro**. Los ~19 ms por vértices son la parte grande de los ~24 ms de la aldea que no dependen de la resolución (E52). Un tercio de esa parte es el *geometry shader* (E53); **el resto es el *shader* de vértices y lo que lo rodea.**

## Hallazgos

| Pieza | Qué hace | Consecuencia |
|---|---|---|
| **La multiplicación exacta de la PICA** (`shaders_accurate_mul`) | **Medición:** la consola corre con `accurate_mul=1` (línea 9 del log).<br>**Código** (Dekopon, `glsl_shader_decompiler.cpp`, `Generate`): cuando está activa, `sanitize_mul` hace el producto, tres `isnan` y tres `mix` anidados: ~7 instrucciones por componente donde bastaría una. Se usa en MUL, DP3, DP4, DPH y MAD, y MAX y MIN pasan a comparar y elegir. Un MUL de `vec4` sale ~28 instrucciones en vez de 4, y un DP4, ~31 en vez de 4–7.<br>**Código:** el preset "Performance" de Dekopon la apaga (`citra_switch/config.cpp`, `ApplyPreset`). El valor por defecto es `true`. | **Inferencia.** Es lo que más cuesta en cada vértice de un modelo con *skinning*, que vive de DP4 y MAD.<br>**Pendiente:** cuánto pesa en los ~127 ns. |
| **Lo que hizo 4u-native con esa regla** | **Código** (`glsl_decompiler.cpp`, `Generate`): por defecto multiplica como la GPU (`plain`). `MH4N_MUL=zero` hace que un factor 0 dé 0, y `rule` aplica la regla completa.<br>**Documentación** (comentario en el mismo sitio): la regla le costaba 2,5 ms de un cuadro de 42 en un Moto g06. Corridas deterministas de la aldea y de la cacería de la Arena dibujan los mismos píxeles sin ella, porque los programas de MH4U nunca multiplican 0 por infinito donde se ve. | **Inferencia.** Es una prueba independiente de que, para este juego, apagarla no cambia la imagen. Ese 6 % es en Mali con otro compilador; en NAK puede ser más o menos. |
| **`fmulz` en NAK** | **Código** (NXVK): NAK declara `has_fmulz_no_denorms` y `has_ffmaz_no_denorms` (`nak/api.rs`). Traduce `fmulz` y `ffmaz` a FMUL y FFMA con el bit DNZ, que da 0 si un factor es 0 (`nak/from_nir.rs`). `nir_opt_algebraic.py` reconoce `min(abs(a), abs(b)) == 0.0 ? 0.0 : a * b` y lo convierte en `fmulz`, siempre que el *shader* no pida conservar los denormales. Los de Dekopon no lo piden. | **Inferencia.** Con `sanitize_mul` escrito así, cada producto vuelve a ser **una sola instrucción**, y se conserva 0 × inf = +0. Frente a la regla actual, sólo cambian 0 × NaN, que da 0 en vez de NaN, y el signo de un producto nulo. |
| **El camino de cada dibujo en NVK** | **Código** (NXVK, `nvk_cmd_draw.c` y `nvk_cmd_buffer.c`): no hay ningún WAIT_FOR_IDLE por dibujo. Sólo lo emiten las barreras y la escritura de registros privilegiados. Las invalidaciones de cachés van una vez por *command buffer*.<br>**Código:** antes de Turing, la macro de dibujo escribe cuatro palabras en el cb0 en cada dibujo, sin comparar con el valor anterior. La rama de `nvk_mme_set_cb0_mthd` comentada como "Fermi is really tight on registers" cubre también Maxwell. Cada cambio de *offset* dinámico vuelve a subir el descriptor raíz y a enlazar el *constant buffer* en cada etapa que lo usa. | **Inferencia.** No hay una espera escondida que serialice los dibujos. El costo fijo (~4 ms por cuadro) está repartido en estado y en el *front-end*. Bajarlo exige tocar NVK o agrupar dibujos en Dekopon. |
| **El planificador de NAK en Maxwell** | **Código** (`nak/api.rs`): `opt_instr_sched_prepass` y `opt_instr_sched_postpass` corren también en SM50. Sólo cambia `opt_jump_thread`, que en Maxwell pasa a ser `opt_crs`. El modelo de latencias de `nak/sm50.rs` es grueso: (6, 13) para casi todo y el comentario "This is BS and we know it". | **Inferencia.** Hay margen en el compilador, pero es trabajo largo y sin medida previa. No es el primer paso. |
| **Las estadísticas de NAK** | **Código** (`nvk_shader.c`, `nvk_shader_get_executable_statistics`; `pipelineExecutableInfo` en `nvk_physical_device.c`): NVK expone, por *shader*, instrucciones, ciclos estáticos, GPRs, warps por SM, y *spills* y *fills*. | **Inferencia.** Con `VK_KHR_pipeline_executable_properties`, el perfilador puede imprimir eso para los *shaders* más caros de `mh4g-gpu-draw`. Muestra si el vértice está limitado por instrucciones, por ocupación o por *spills*, sin costo de GPU. |
| **Las lecturas relativas de *uniforms*** | **Código** (Dekopon, `get_offset_register`): con el registro a0, el índice de `uniforms.f[]` cambia de un vértice a otro (*skinning*). | **Inferencia.** En NVIDIA, una lectura de *constant buffer* con direcciones distintas dentro de un warp se repite una vez por dirección.<br>**Pendiente:** las estadísticas no lo muestran. Hace falta un A/B que lea esos *uniforms* desde un *storage buffer*. |
| **El reloj de la GPU** | **Código** (Dekopon, `citra_switch`): sólo sube el reloj de la CPU mientras carga (`CpuBoostScope`). La GPU queda con el perfil del sistema; la consola está en modo portátil (E06). | **Inferencia.** Las cuentas por ciclo de GPU asumen el reloj de portátil. |

## Candidatos, de mayor a menor ganancia esperada

1. **La multiplicación exacta en forma `fmulz`**, en A/B contra la regla actual y contra la multiplicación simple.
   - **Ganancia esperada:** de ~6 % del cuadro (lo de 4u-native en otra GPU) a unos 10 ms de los ~32 de la aldea a 1×, si las instrucciones del *shader* de vértices limitan cada vértice.
   - **Cambio:** un parche al traductor con tres modos, `rule`, `zero` (`fmulz`) y `plain`. Se elige con una opción de la corrida y con un quinto campo de `--ab-states`.
   - **Caché:** el caché de disco guarda el programa de la PICA y regenera el GLSL al cargar, así que basta con salar la clave en memoria de cada variante, como en S3-12.
   - **Riesgo:** la primera vez, cada variante compila todos los *shaders* de vértices; con *shaders* asíncronos, algunos modelos faltan un momento. El primer ciclo del A/B queda como calentamiento.
2. **Las estadísticas de NAK en el perfilador.** No ahorran nada por sí mismas, pero distinguen instrucciones, ocupación y *spills*, y confirman cuántas instrucciones quita el candidato 1. Van en el mismo NRO.
3. **Un *geometry shader* más barato** (S4-03). E53 le atribuye un tercio de la parte fija. Es independiente del candidato 1.
4. **Las lecturas relativas de *uniforms* desde un *storage buffer*.** La ganancia es desconocida y cambia el *layout* de los *shaders* de vértices de Dekopon. Va después de ver las estadísticas.
5. **El costo fijo por dibujo.** Son ~4 ms por cuadro como techo, y bajarlos exige cambiar NVK o agrupar dibujos. Va al final.

**Prueba que distingue:** en una misma sesión, con el ritmo de E52, A/B de `rule`, `zero` y `plain` en la aldea y en el punto fijo, a 1× y a 3×, mirando GPU por cuadro y `mh4g-gpu-draw`. El director revisa además el arma, los monstruos, el agua y la interfaz en cada estado.
