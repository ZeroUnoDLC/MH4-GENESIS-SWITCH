# 4u-native y lo que le sirve a MH4 Genesis

Auditoría del 24 de noviembre de 2026. Cada hallazgo indica su tipo:
- **Código:** lectura de fuentes de la revisión citada.
- **Documentación:** resultados que declaran los mantenedores.
- **Inferencia:** consecuencias para este proyecto.
- **Pendiente:** pruebas que todavía tiene que hacer este proyecto.

## Revisiones y alcance

| Referencia | Revisión | Interés |
|---|---|---|
| `khorne-hub/4u-native`, `main`, v1.0.2, 20 de noviembre | `cd1b36ed502c4a457497ee457ab64ebeae220bb4` | MH4U para Android y PC sobre un runtime nativo, sin emulador. 16 commits desde el 8 de noviembre. No es fork de MH4UltimateDC en GitHub. |
| MH4UltimateDC, rama `native`, 6 de noviembre | `4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f` | Origen de `mh4n/`, según `mh4n/README.md`: el runtime, el recompilador y los hooks. |
| MH4UltimateDC, `main` = `v0.1.7` | `68251476c441ef0c716967b8345f1b89988dc3c8` | La base de este proyecto ([informe](mh4ultimatedc.md)). `main` no avanzó: la comparación de la API de GitHub da 0 commits por delante. |

**Licencia.**
- **Documentación.** `mh4n/` viene de la rama `native`, bajo GPL-3.0 o posterior.
- **Documentación.** Lo que agregó khorne-hub (`app_native/`, `android/` y sus cambios en `mh4n/`) lleva además los términos de la sección 7 de `ADDITIONAL-TERMS`: conservar su atribución, marcar como modificada toda versión cambiada y no usar el nombre "4u-native".
- **Inferencia.** Cada idea se trae de la rama `native` original cuando está allí. Lo que sólo existe en 4u-native se reimplementa aquí, o se cumplen esos términos.

## Hallazgos

| Pieza | Qué hace | Consecuencia para MH4 Genesis |
|---|---|---|
| **El limitador del juego**, `sMain::updateFrameTiming` (USA `0x006442f8`, EUR `0x00644320`) | **Documentación** (`docs/research/system-services.md` de `main`, "Main loop, frame limiter, delta time", confianza alta): `sMhMain` fija el tope `[sMain+0x30]` en 60,0. El tiempo se mide en sesentavos de segundo y la jugabilidad escala con él. En una 3DS, el juego corre a lo que da el hardware.<br>**Código** (`mh4n/port/src/hooks.cpp`): el hook fija el tope (`fps`). Con `pace = vblank`, cada cuadro arranca en un VBlank. Con `steady`, cuando el tope no se sostiene, el juego baja a la mitad pareja en vez de alternar. | **Inferencia.** Explica E48: con la CPU emulada al 100 %, el mapa grande sube a 60. Un hook con el tope en 29,9 (59,83 / 2) daría 30 cuadros parejos, con la CPU emulada al 100 % y no al 35 % de E49. Ahora, a 35 %, los cuadros alternan 16 y 32 ms. El punto de enganche ya está compilado en nuestro C (índice 21).<br>**Pendiente:** A/B en la consola. |
| **Los 32 puntos de enganche de nuestro C** | **Código:** `RC_HOOK_POINT(i, fb_…)` en el C de E26, con `rc_hooks[]` y `set_hook` en `recomp.h`. Como `0002` deja `hooks.h` fuera en Switch, los 32 quedan vacíos y llaman a la función original. | **Inferencia.** Activar un hook no requiere recompilar el C del juego. Están el limitador, los 14 filtros de postproceso, la pantalla ancha (proyección y destinos de render) y la cámara. |
| **Los filtros de postproceso**, `u*Filter::render` | **Código:** los hooks permiten saltar bloom, profundidad de campo, desenfoque de movimiento, desenfoque radial, calor, desenfoque múltiple y bokeh (opciones de `mh4u.ini`). | **Inferencia.** A 3×, cada pasada a pantalla completa cuesta 9 veces los píxeles de 1×.<br>**Pendiente:** S3-06 puede medir cuánta GPU ahorra saltar cada una. |
| **El recompilador** | **Código:** `arm.py`, `thumb.py`, `emit.py` e `insn.py` son idénticos a los de `main`. Cambian `analysis.py` (+9/−2: código de mods fuera de `.text`), `recomp.h` (+39/−7) y `rc_dll.c` (+30/−3). Esos dos últimos agregan el modo `RC_NATIVE`: memoria plana (`ctx->mem + a`), y un `RC_TICK` que sólo mira una bandera de interrupción, sin contar ciclos. | **Inferencia.** No hay mejoras del código generado que traer. `RC_NATIVE` es la M2 del [ADR 003](../decisions/ADR-003-fastmem-codigo-traducido.md) en un runtime dueño de toda la memoria, sin el caché de texturas de Azahar: confirma que el modelo funciona, pero no resuelve la coherencia del híbrido. |
| **La decodificación de texturas** | **Código** (`gpu/texture/decode.cpp`): `DecodePool` reparte una textura grande entre hasta 3 hilos más, por filas de tiles (`MH4N_DECODE_THREADS`). Su comentario mide 17 ms de un cuadro de un Moto g06 en una carga de zona. | **Inferencia.** Es la misma causa que la familia B de E50. Se puede aplicar a `UploadSurface` de Dekopon. Prioridad baja a 1×, porque no se percibe. |
| **y2r** | **Código** (`services/y2r/y2r_convert.cpp`): derivado de `y2r.cpp` de Azahar, con NEON. **Documentación:** la 1.0.2 lo hace "varias veces más rápido". | **Inferencia.** En E50 hubo 478 conversiones de ~4,4 ms en el hilo de emulación. *Corrección de E53: fueron en el video de introducción, no durante el juego.* Una versión NEON propia en el `y2r` de Dekopon (S3-11) es exacta, pero sólo acorta ese video. |
| **El runtime nativo completo** | **Código:** kernel, servicios, DSP, una GPU PICA200 propia sobre Vulkan y presentación, para Android y PC.<br>**Documentación** (`CHANGELOG.md`): "Adreno Vulkan 1.1 a 3× como mínimo", "Fast scaling" y FSR 1. | **Inferencia.** Es la otra palanca para 3× si Dekopon no escala. Portarlo a Switch (NXVK, memoria plana, hilos) sería un proyecto en sí mismo y una decisión de arquitectura. Se decide con los datos de S3-06. |
| **`OpenDirectory`** | **Código:** el sistema de archivos es propio (`services/fs/`), sin una técnica trasladable a Dekopon a la vista. | La familia A de E50 sigue con la hipótesis de E50: una caché del listado de carpetas en Dekopon. |
| **Otros** | **Código:** `limiter_sleep` hace que el limitador duerma en vez de girar sobre el reloj; `job_poll_us` sólo importa por encima de 60 FPS. El resto son funciones de juego: pantalla ancha, HUD, cámara, recolección y comodidades. | Fuera del alcance de rendimiento. Pueden ser tareas aparte. |

## Propuestas, por valor y costo

1. **El tope del juego por hook.** 30 cuadros parejos, con la CPU emulada al 100 %. Es un hook en `mh4g_runtime`, sin recompilar el C del juego, con un A/B contra el CPU Clock a 35 % en el punto fijo y en la aldea.
2. **En S3-06**, medir la GPU con y sin los filtros de postproceso a 3×.
3. **y2r con NEON** en Dekopon.
4. **La decodificación de texturas en paralelo**, cuando las cargas importen.
5. **Con los datos de S3-06**, decidir si el runtime nativo es la alternativa para 3×. Sería un ADR nuevo.
