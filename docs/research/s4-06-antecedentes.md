# S4-06 · Antecedentes del costo por píxel

Investigación del 26 de noviembre de 2026, antes de leer código para S4-06. La pregunta: ¿alguien ya resolvió el costo de los *fragment shaders* de la PICA a resolución alta, en los proyectos de los que partimos o en otros? Cada hallazgo indica su tipo, como en el [informe de 4u-native](4u-native.md): **código**, **documentación** o **inferencia**.

## Revisiones consultadas

| Proyecto | Revisión | ¿Avanzó desde nuestra base? |
|---|---|---|
| `khorne-hub/4u-native`, `main` | `cd1b36ed` (v1.0.2, 21 de noviembre) | Es la misma que auditó [4u-native.md](4u-native.md). |
| MH4UltimateDC `native` | `4115c4ec` (6 de noviembre) | No: es la revisión que tenemos en `upstream/`. |
| MH4UltimateDC `main` | `68251476` (v0.1.7) | No. |
| Dekopon `master` | `dfba28f5` (20 de septiembre) | No: es nuestra base. |
| NXVK `switch` | `a5841f80` (13 de noviembre) | Sí: memoria SLM y pilas de hilos. Nada del costo por píxel. |
| Azahar `master`, `src/video_core/shader/generator` | `1edf59ef` (25 de octubre) | Correcciones, caché en disco y cámara libre. Ninguna optimización del *fragment shader*. |

## Hallazgos

| Fuente | Hallazgo | Para S4-06 |
|---|---|---|
| 4u-native, `mh4n/native/src/gpu/fragment/lighting/fixup.h` | **Código:** el GS de cuaterniones *"cost 17 ms of a Moto g06's frame"* en una Mali. Allí la prueba de signo pasa al VS (`pull_fixup`, `--lighting-fixup vs`). | **Inferencia:** confirma por otro camino lo de E58. Nuestra solución, los vectores (E59, E60), es distinta y no depende de leer los vértices vecinos. |
| 4u-native, `fragment/lighting/lighting.cpp` y `feature.h` | **Código:** el generador es un port del de Azahar, en dos modos (especializado y *ubershader*). La única poda por píxel es saltear la iluminación cuando ningún TEV lee sus colores. | **Inferencia:** el compilador ya elimina ese código muerto, porque nada más lo usa. No hay una optimización por píxel que traer. |
| 4u-native, `CHANGELOG.md` | **Documentación:** en teléfonos débiles el rendimiento sale de opciones que cambian la imagen: Low-end, Toaster y Brick (texturas a 1/16), efectos de partículas apagados, sombras, escalado barato (Moto g06 a 2×: aldea de 47 a 56 FPS), FSR 1 y generación de cuadros. | **Inferencia:** S4-04 pide "sin cambios visibles", así que ninguna aplica tal cual. Quedan como opciones del NRO de producción, si el director las quiere. |
| MH4UltimateDC `native`, `docs/native/gpu-fragment-design.md` (censo de 7 capturas, 9645 dibujos) | **Documentación:**<br>• Texturas procedurales encendidas en el 30–98 % de los dibujos, siempre en el pase de *sprites* que usa el GS programable de la PICA.<br>• Iluminación sólo con las configuraciones 0 y 1, y LUT FR+RR, DA o D0+RR.<br>• Mapa de normales en 50 dibujos.<br>• Sombra de iluminación activa en hasta 800 dibujos de una captura, con niebla.<br>• Los costos por función están marcados *unverified*. | **Inferencia:**<br>• Los *sprites* son los dibujos `sw` de Dekopon (47 % en E59).<br>• Que los *shaders* de 280–450 instrucciones de E61 sean de iluminación con sombra y niebla, o de texturas procedurales, hay que confirmarlo con nuestras propias configuraciones. |
| Reddit, r/EmulationOnAndroid (marzo de 2025) | **Documentación** (anécdota): MH4U a 2× a 60 FPS y a 3× a ~45 en Android, con trucos que apagan el *dithering* y el *bloom*. El mismo usuario atribuye después el problema a la versión del emulador. | **Inferencia:** el *bloom* y el *dithering* del juego pesan. Apagarlos cambia la imagen, como los filtros pesados de S3-06. |
| Blog de Citra, "Hardware Renderer Updates" | **Documentación:** antigua, sobre el traductor de *shaders* y la multiplicación exacta. Nada del costo por píxel. | Ninguna. |
| Búsquedas sobre NVK, NAK y Maxwell | Nada publicado sobre el costo de `texelFetch` o de los *fragment shaders* de la PICA en NVK. | Hay que medirlo nosotros. |

## Conclusión

Nadie publicó una solución al costo por píxel de los *fragment shaders* de la PICA sin cambiar la imagen. 4u-native confirma el diagnóstico del GS por otro camino, pero no tiene una optimización por píxel que traer: en los equipos débiles cede imagen. El censo de MH4UltimateDC indica qué funciones usa MH4U, pero no cuánto cuesta cada una. S4-06 sigue como estaba planteada:
1. Saber qué funciones arman los *fragment shaders* más caros de E61 (`dec8dbba…`, `cdb312e1…`, `f2b8b019…`).
2. Leer cómo los escribe el generador SPIR-V de Dekopon.
3. Proponer candidatos ordenados por ganancia esperada.
