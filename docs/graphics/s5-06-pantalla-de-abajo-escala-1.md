# S5-06 · La pantalla de abajo a escala 1

**Estado:** diseñado e implementado el 26 de noviembre de 2026, sobre Dekopon `dfba28f5`. Validado en la consola en E73 y E74, y encendido por defecto desde 3× por decisión del director (ver el final).

## Para qué

El director juega en portátil con "Large top, small bottom" (proporción 4). En el panel de 1280×720, la pantalla de arriba se ve a 2,67× y la de abajo a 0,67×. Aun así, Dekopon dibuja las dos a la escala interna: a 3×, la de abajo cuesta 9,0 ms por cuadro sin que nadie vea esa resolución.

Medido con `mh4g-gpu-rt` en E62, la pasada de la pantalla de abajo es una por cuadro y crece con los píxeles:

| Escala | ms por pasada | % del tiempo de GPU |
|---|---|---|
| 2× | 4,07 | 14–16 % |
| 3× | 9,0 | 17 % |

Ajustada a un costo fijo más uno por píxel, a 1× costaría ~1,1 ms. El ahorro esperado es **~3 ms por cuadro a 2× (−10 %)** y **~7,9 ms a 3× (−14 %)**, sin cambiar la imagen que ve el director.

## Por qué S4-01 no aplicó

S4-01 (`50e9edb`, E54) daba escala 1 en `RasterizerCache::GetFramebufferSurfaces` a los destinos de 240×320. El juego dibuja la pantalla de abajo en el mismo destino de 240×400 que la de arriba: primero arriba, después abajo en las filas 80–400. El tamaño del destino nunca fue 240×320, así que el interruptor no aplicó nunca. **Lo que distingue a la pantalla de abajo es el viewport, de 240×320**, y el de sus pasadas con borde, de 248×328. Así aparecen en las ráfagas de E62.

## Cómo se comporta la caché (lectura de `rasterizer_cache.h`)

1. **`GetFramebufferSurfaces`** (línea 719): arma los parámetros del destino con `res_scale = resolution_scale_factor` y busca la superficie con `ScaleMatch::Exact`.
   - Si se pide escala 1 y sólo existe la de 3×, `GetSurfaceSubRect` (líneas 527–535) crea una **segunda superficie a escala 1** para la misma memoria. Desde el cuadro siguiente la encuentra directamente.
   - Color y profundidad comparten la escala, porque `depth_params` se copia de `color_params`.
2. **`FramebufferHelper`** (`framebuffer_base.h`): el área de dibujo, el viewport y el *scissor* se escalan con `fb->Scale()`, la escala de la superficie, no la global. Los uniformes del *scissor* del *fragment shader* salen de ahí (`vk_rasterizer.cpp:674`).
   - En la ruta de Vulkan, `framebuffer_scale` está declarado pero no se usa.
   - Los demás usos de `gl_FragCoord` (sombra, mezcla) son relativos al destino que se dibuja.
3. **`ValidateSurface`** (línea 972): cuando una superficie tiene una región inválida, busca con la escala ignorada la superficie válida de **mayor** escala y la copia con un *blit* que reescala. Un *fill* del juego tiene la escala máxima y gana, y entonces la copia es sólo un borrado.
4. **`AccelerateDisplayTransfer`** (línea 289): busca la fuente con `ScaleMatch::Ignore`, y `FindMatch` prefiere la de **mayor** escala aunque esté inválida. La valida, así que copia la región de abajo de 1× a 3×, y la transfiere a la escala de la fuente (`dst_params.res_scale`, línea 324).

**Consecuencia:** con el cambio mínimo, la pantalla de abajo se dibuja a 1× y después se reescala a 3× para la copia a la pantalla. Lo que se ve es lo mismo, porque el contenido ya tenía resolución 1× y se muestra a 0,67×. El ahorro de dibujo se mantiene. Cada cuadro suma dos *blits* de 240×320: de 3× a 1× al empezar la pasada de abajo, salvo que haya un *fill*, y de 1× a 3× antes de la copia. Se estiman en décimas de ms, y la prueba los mide.

## Primera prueba en la consola (E68)

La regla se activó, pero al subir a 2× la caché creó ~300 superficies de más en un segundo, y Dekopon cayó en un `UNREACHABLE` de `Vulkan::Handle::Create`: `vmaCreateImage` no pudo crear la imagen. El punto 1 de arriba tenía un supuesto equivocado. El respaldo de `GetSurfaceSubRect` no crea la superficie con los parámetros del destino, sino con los de la superficie que encuentra `FindMatch<SubRect>` con la escala ignorada, que prefiere la de mayor intervalo. Además, `InvalidateRegion` descarta toda superficie que queda entera inválida.

La corrección cambia tres cosas:
- **Superficie a medida:** los dibujos de la pantalla de abajo piden una superficie del tamaño exacto del destino (`GetSurface` con `ScaleMatch::Exact`), para el color y para la profundidad.
- **Diagnóstico:** se imprimen las primeras 24 superficies que crean esas búsquedas.
- **Freno:** si se crean más de 250 superficies de cualquier tipo entre dos informes, el modo se apaga hasta el final de la sesión.

## Segunda prueba (E69)

La superficie a medida funciona: las búsquedas crean superficies del tamaño del destino. Pero en el menú del juego, que dibuja en un destino de 256×512, los dibujos de la pantalla de abajo se alternan con otros sobre la misma memoria. Cada alternancia descarta la superficie a escala 1 y la vuelve a crear: 249 en un segundo, hasta que saltó el freno.

La regla queda limitada a la pasada principal (viewport 240×320). Las pasadas con borde (248×328) quedan afuera: valen ~0,3 ms a 2× y comparten memoria con las de arriba.

## Tercera prueba (E70)

Exigir además un destino de 240 de ancho dejó afuera también la aldea, y la regla no se activó nunca. El destino de la escena es, con toda probabilidad, el mismo de 256×512 que el del menú; "240×400" era el área de dibujo. La regla vuelve a ser sólo el viewport. Para que el menú no la apague toda la sesión, el freno ahora la pausa 15 informes en lugar de apagarla. El freno cuenta sólo las superficies de la pantalla de abajo. En la aldea, E68 mostró los dibujos de abajo seguidos, así que se espera a lo sumo una o dos superficies recreadas por cuadro: la de arriba invalida entera a la de escala 1.

## Cuarta y quinta prueba (E71, E72): la causa

El punto 3 de arriba estaba mal. `ValidateSurface` no copia "con un *blit* que reescala": `CopySurface` (`rasterizer_cache.h:460-464`) **sube la escala del destino** a la de la fuente (`ScaleUp`), porque en la caché de Azahar las superficies sólo crecen. El efecto en cadena:
1. La superficie de la pantalla de abajo nacía a escala 1 y pasaba a 3× al validarse desde la de arriba.
2. El dibujo salía a 3×.
3. La búsqueda siguiente a escala 1 fallaba y creaba otra, que también subía a 3×.

El resultado fue una superficie por dibujo (E71) y la memoria agotada de E68. Lo mostró el diagnóstico de E72: las superficies de las búsquedas anteriores seguían registradas, con `scale=3`.

**Corrección:** mientras se validan las superficies de la pantalla de abajo (`mh4g_bottom_validate`), `CopySurface` y `ValidateByReinterpretation` no suben la escala, y la copia va por `BlitTextures`, que achica el contenido.

## Alternativas

| | Qué cambia | A favor | En contra |
|---|---|---|---|
| **A1 (elegida para empezar)** | En `GetFramebufferSurfaces`, `res_scale = 1` cuando el viewport es 240×320 o 248×328 y la escala global es mayor que 1. Detrás de un interruptor, como el resto de los modos. | Unas 15 líneas en `0006`, en el mismo ancla que S4-01. No cambia la política de la caché. No toca archivos de la versión de la caché de *shaders*, así que no hay regeneración. | Dos *blits* chicos por cuadro. La copia a la pantalla de abajo sigue saliendo a 3×. |
| A2 | A1, y además la copia a la pantalla de abajo toma la fuente válida en lugar de la de mayor escala. | Ahorra los dos *blits* y la copia a 3×. | Cambia la elección de superficies de `FindMatch` o de la transferencia: hay riesgo de tomar superficies viejas en otros casos. Sólo si A1 muestra que los *blits* pesan. |
| A3 | Escala de cada pantalla según el layout: el menor entero ≥ la escala a la que se muestra (abajo, 1 con "Large top" y 2 con "Vertical stack"). | Generaliza: cada pantalla se dibuja a la resolución que se ve. | El layout vive en el *frontend* (`emulation.cpp`) y cambia con R3. Es un paso después de A1, con la misma regla de la caché. |
| A4 | Dibujar la pantalla de abajo un cuadro sí y otro no. | Ahorro parecido a cualquier escala. | Cambia la imagen en el tiempo (el mapa y su flecha). Descartada. |

## Riesgos y cómo se ven

| Riesgo | Señal | Instrumento |
|---|---|---|
| Un dibujo de la pantalla de arriba con viewport de 240×320 caería a 1× | La pantalla de arriba cambia | `--shots`: la diferencia de arriba entre los estados tiene que quedar dentro de la línea de base |
| El juego mezcla pasadas de arriba y abajo en el mismo destino dentro de un cuadro | Muchos *blits* por cuadro y la GPU no baja lo esperado | Un contador de cambios de escala por cuadro en el informe de `0005` |
| Superficies creadas cada cuadro | `new` en `mh4g-load` crece sin parar | `mh4g-load` (S3-07) |
| Interacción con la falla de S4-05 al cambiar la escala | La pantalla de abajo negra o el HUD a escala 1 | Subir de 1× a 2× con el modo encendido |
| El juego lee la pantalla de abajo como textura | Copias de más, pero el contenido es correcto | Las mismas capturas |

## Prueba de aceptación

NRO del perfilador con el modo como interruptor (`--bottom-1x`) y como campo de `--ab-states`. La aldea quieta a 2× y a 3×, con `--shots 2,20`. Se acepta si:
- **la GPU por cuadro baja** al menos 2 ms a 2× y 6 ms a 3×, y la pasada de abajo de `mh4g-gpu-rt` cae a ~1,1 ms;
- **la pantalla de arriba no cambia:** su diferencia entre estados queda dentro de la línea de base;
- **la de abajo se ve igual** en la consola con "Large top": lo juzga el director;
- **la caché se mantiene estable:** sin superficies nuevas por cuadro, y con unos dos cambios de escala por cuadro.

Si pasa, se propone al director dejarlo por defecto a 2× y más, como `zero` y los vectores. Después se evalúa A3.

## Resultado y decisión (E73, E74)

La pantalla de abajo se dibuja de verdad a escala 1, y la superficie se conserva entre cuadros (`Mh4gKeepBottom`). En la aldea quieta:

| | GPU por cuadro | Velocidad | FPS |
|---|---|---|---|
| 3×, normal → abajo a 1× | 57,2 → 48,9 ms (E73) | 55 → 72 % (E74) | 16,5 → 19,5 |
| 2×, normal → abajo a 1× | 29,5 → 26,3 ms (E73) | 101 → 96 % (E74) | 30,3 → 28,7 |

La pantalla de arriba no cambia: su diferencia entre estados queda dentro de la línea de base. A 3× manda la GPU, y el modo gana mucho. A 2×, en la aldea quieta, manda el hilo de la GPU, y las dos copias por cuadro (de 2× a 1× al validar y de 1× a 2× para la transferencia a la pantalla) le cuestan ~5 % de velocidad.

**Decisión del director:** encendido por defecto desde 3× (`VideoCore::mh4g_bottom_min_scale`). Las opciones son `--no-bottom-1x`, `--bottom-1x-from N` y `--bottom-1x` (desde 2×). Para que también rinda a 2× falta saltear la copia de 2× a 1×, si se confirma que la pantalla de abajo se redibuja entera en cada cuadro.
