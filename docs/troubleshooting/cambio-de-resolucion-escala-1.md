# Al subir de 1× a 2× se pierden el HUD y la pantalla de abajo

**Síntoma (2026-11-25, E58; también en E57).** Al cambiar la resolución interna de "Native (1x)" a 2× con el juego en marcha:
- la pantalla de abajo queda negra;
- arriba desaparece el HUD;
- la imagen de arriba se ve más oscura.

El juego sigue corriendo y la velocidad no cambia. Para arreglarlo basta con volver a 1× y otra vez a 2×: la segunda subida sale bien. No pasa siempre. En las sesiones con perfilador apareció en tres subidas de 1× a 2×, siempre después de un rato largo a 1×:
- E57, línea `perf` 922;
- E58, líneas 264 y 877.

Una subida hecha un segundo después de bajar (E58, línea 280) salió bien. La subida de 2× a 3× no lo mostró nunca.

## Diagnóstico

1. **Capturas.** Con `--shots` (ver `ParseArgs` en `runtime/dekopon/mh4g_runtime.h`), la captura tomada 2 s después de la subida muestra la pantalla de abajo negra y la de arriba sin HUD. Las capturas son privadas y quedan en `artifacts/`.
2. **Pasadas de GPU.** En el NRO del perfilador, `mh4g-gpu-rt` lista cada 10 s las áreas de dibujo con su tiempo y su número de pasadas.
   - **A 2× normal:** la escena y el postproceso van en `480x800` (~7 pasadas por cuadro) y la pantalla de abajo en `480x640`.
   - **Durante la falla:** sólo la escena sube a `480x800` (~3 pasadas por cuadro). Unas ~3 pasadas por cuadro siguen en `240x400` y una en `240x320`, es decir, a tamaño nativo.

   Esas superficies de escala 1 son las del HUD, el postproceso y la pantalla de abajo. La pantalla sólo muestra la escena escalada.
3. **Detector.** Pasadas `240x400` en una ventana con `res=2` en la línea `perf`, fuera de la ventana del cambio. E57 lo muestra en la línea 933 (`480x800:4912.3/875 240x400:422.7/873`), con el A/B apagado a 2× (`--ab-res 3`). Por lo tanto, no lo provoca el A/B de S4-03.

## Causa

Sin confirmar. Después del cambio de escala, la caché de superficies de Dekopon sigue sirviendo algunos destinos de dibujo con la escala anterior. Quedan por leer la invalidación de superficies al cambiar `resolution_factor` y la comparación de escala en `GetFramebufferSurfaces`.

## Qué hacer mientras tanto

- **En las sesiones de medición:** después de subir de 1× a 2×, si falta la pantalla de abajo, bajar a 1× y volver a 2×. En el análisis, descartar las ventanas con el detector de arriba.
- **Antes del NRO de producción** (S3-05): corregirlo. Cualquier jugador que cambie la resolución con el juego en marcha lo va a ver.

## Lectura del código (2026-11-28) y estado

Pospuesta por decisión del director: se retoma con una sesión de diagnóstico. En el NRO de producción, elegir la resolución antes de cargar la partida, o repetir el cambio si falta la pantalla de abajo.

Lo leído en `rasterizer_cache.h` de Dekopon:
- Al cambiar `resolution_factor`, `TickFrame` llama a `UnregisterAll`, que descarga todo, manda cada superficie a la cola de borrado (`sentenced`), llama a `runtime.Finish()` y corre el recolector.
- Las superficies entran a la cola con el *tick* actual (`GetResourceTick`), y el recolector borra sólo las que cumplen `GetResourceFreeTick() > tick`. Justo después de `Finish` es probable que ninguna lo cumpla todavía, así que quedan en la cola. En los cuadros siguientes, `CreateSurface` las **recicla** cuando tienen los mismos parámetros y una escala igual o menor, y las sube con `ScaleUp`, que llama antes a `RemoveFramebuffers`. A primera vista, ese camino está bien.
- Sospechosos sin confirmar:
  1. El caché `framebuffers` usa como clave los identificadores de las superficies, que se reutilizan. Hay que ver si algún camino borra una superficie sin `RemoveFramebuffers`; `UnregisterSurface` borra las de relleno directamente.
  2. En `FindMatch`, las superficies de relleno (`SurfaceType::Fill`, escala `u16` máxima) coinciden con cualquier escala, aun con `ScaleMatch::Exact`.
- De paso: en `Handle::Create` (`vk_texture_runtime.cpp`), `image_views[ViewType::Mip0] = image_views[ViewType::Mip0]` se asigna a sí misma. Es inofensivo, porque la vista se crea cuando se pide, pero probablemente quería copiar la de `ViewType::Sample`.

**Diagnóstico propuesto.** Un NRO que, en los cuadros que siguen a un cambio de escala, imprima cada destino de dibujo con escala distinta de `resolution_scale_factor`: su identificador, si vino de la cola de borrado, del caché de *framebuffers* o de una superficie de relleno, y su escala. En la consola: unos minutos a 1× y subir a 2×, tres o cuatro veces.
