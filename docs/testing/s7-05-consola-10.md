# S7-05, sesión de consola 10: qué hace la GPU en los ~16 ms que no se ven

Estado: **hecha el 1 de diciembre ([E119](../EXPERIMENTOS.md)):** la GPU está ocupada el 99,8 % con trabajo del *renderer* (~43 ms por cuadro); la composición del presentador cuesta ~1 ms.

Una sola pregunta, la que dejaron abierta [E116](../EXPERIMENTOS.md) y [E118](../EXPERIMENTOS.md): **en la aldea a 3×, ¿qué hace la GPU durante los ~16 ms por cuadro que quedan fuera de los *timestamps* de las pantallas del *renderer*?** Lo que se sabe:

- La GPU es el límite: con más reloj de GPU sube el ritmo (E115); con más CPU, con envíos más seguidos (E118) y con otro modo de presentación (E115), no.
- Las pantallas del *renderer* (`kGpuBegin`..`kGpuEnd`) cubren sólo el ~64 % del tiempo, y al enviar cada 128 dibujos el hueco se achicó a la mitad, lo que miden las pantallas creció lo mismo, y el ritmo no cambió.
- Hay dos explicaciones, y esta corrida las separa: **(a)** hay trabajo de la GPU fuera de esas pantallas (la composición del *presenter*, `Compositor::Submit`, u otro envío a la cola compartida); **(b)** la GPU está esperando algo, por ejemplo un semáforo al principio de un envío.

**Lo que mide el parche `0069`:** un tramo de GPU **para cada envío a la cola compartida**, sea del *renderer* o de la composición del *presenter*. Cada envío lleva dos listas de comandos chicas, una antes y otra después de las suyas, que escriben tres *timestamps*. Con el registro apagado no pasa nada de eso.

| Marca | Cuándo la escribe la GPU | Qué dice |
|---|---|---|
| `kSubmitGpuSeen` | en `TOP_OF_PIPE`, al principio | la cola llegó a ese envío (sus esperas de semáforo, que son de etapas gráficas, no la frenan) |
| `kSubmitGpuBegin` | en `BOTTOM_OF_PIPE`, antes de sus comandos | **terminó todo lo anterior en la cola y pasaron sus esperas**: lo más temprano en que la GPU quedó libre para ese envío |
| `kSubmitGpuEnd` | en `BOTTOM_OF_PIPE`, después de sus comandos | terminó el último comando |

El tramo de un envío es `Begin`..`End`. `Begin - Seen` es lo que esperó al principio (un semáforo, o el trabajo de antes). Todas llevan el valor de línea de tiempo del envío (32 bits bajos), el mismo de su `kGpuSubmit`, y el mismo `kPresentSubmit` si es la composición.

**Es una medición, no una configuración para jugar.** Los relojes son los de siempre de portátil (CPU 1020 MHz, GPU 460,8 MHz). **Se corre una sola vez, con el umbral de envío en 256** (no se pasa `MH4N_DRAWS_PER_SUBMIT` ni `MH4N_SUBMIT_AT_PASS`), así que es comparable con J1 de la sesión 8.

## Lo que ya mostró el registro J1, sin nada nuevo

Mirando los números de J1 (`artifacts/S7-05i-20261201/consola-8/trace.bin`) con otro ojo, **la atribución de cada pantalla a su envío (`kGpuBeginSubmit`) es correcta**, y E116 la leyó mal:

- Las 10 729 pantallas del registro pasan tres comprobaciones: el envío que lleva el `Begin` de cada pantalla sube sin una sola excepción en el orden de las pantallas (10 728 de 10 728); el que lleva el `End` también; y el del `End` nunca es anterior al del `Begin` (10 729 de 10 729).
- **La «latencia de envío de ~81 ms» es real:** el *renderer* está unos 11 envíos adelantado de la GPU (el máximo y la mediana de la diferencia entre el último valor enviado y el del `Begin`: 11), unos 2 cuadros del juego. Es lo que deja `PaceGpu` en vuelo, no un error de emparejamiento.
- **Y por eso el «100 % ya enviado, no empezado» también es verdad,** pero no dice lo que E116 le hizo decir. La GPU **no** espera trabajo: tiene una cola de ~80 ms por delante. Entre el fin de una pantalla y el principio de la siguiente, en los 3287 huecos de 10 ms o más después de los 60 s, **el único envío que hay en medio es la composición del *presenter*** (1 envío en 2947, 2 en 147, y 193 sin ninguno); ningún hueco largo tiene un envío del *renderer* adentro.
- **Por qué el volcado a mano de E116 no cuadraba con el lector.** En el volcado de 0,12 s del segundo 140, la siguiente pantalla (secuencia 7812) empieza a las 23,302 ms, **antes** del primer envío de la lista grande (el valor 21982, a las 25,789 ms): no puede ser de esa lista. El lector la une al envío 21970, hecho unos 80 ms antes, fuera del volcado. Y el hueco empieza justo cuando el *renderer* empieza a grabar la lista (6,83 y 6,87 ms) **no porque la GPU espere a esa lista, sino porque `PaceGpu` suelta al *renderer* en el momento en que la GPU termina su pantalla** (`kPaceOut` y el `End` de la 7811 coinciden). Lo que hay entre el fin de la 7811 (envío 21968) y el principio de la 7812 (envío 21970) es el envío 21969, que es la composición del *presenter*.

**Esto es una lectura de los envíos, no una medición de la GPU.** Que el hueco largo sea la composición **es lo que la corrida L1 tiene que confirmar o desmentir**: si la composición ocupa ~16 ms de GPU por cuadro, o si en cambio ese envío espera algo.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05k-20261201/view/send/dekopon-game.nro` (`beff5ee1…`, SHA-256 completo en `artifacts/S7-05k-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados como el de las sesiones 8 y 9 (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.**
- **Sin `--shots`.**
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.

## La sesión (~8 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y**. Pasale al agente la IP que muestra el cargador | — | 3 min |
| L1 | No toques nada. Mirá y escuchá | **Una sola corrida:** la línea de abajo | ~4 min |
| Fin | Copiá `switch/mh4g/native/trace.bin` por MTP a `artifacts/S7-05k-20261201/consola-10/`, y **borralo de la SD**. Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 2 min |

**Lo que hay que anotar:** si algo se ve mal, y si el registro cambió el ritmo (el agente lo compara con J1, 22,8 cuadros/s, y con H1, 23,1).

## La línea de `nxlink` (desde `artifacts/S7-05k-20261201/view/send/`)

La G2 de la sesión 8, sin tocar el umbral de envío:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_PACING_TRACE_MB=32 --env MH4N_PACING_TRACE=switch/mh4g/native/trace.bin
```

- **`MH4N_GPU_COUNTERS=60` sigue haciendo falta:** los tramos de los envíos se leen donde se leen los *timestamps* de las pantallas, y el reloj que los pone en la hora de la CPU sale de ellas. Sin él no hay ninguna marca nueva.
- **`MH4N_PACING_TRACE_MB=32`** (2 Mi marcas): cada envío agrega 3 marcas (unas 18 por cuadro del juego) a las ~75 de J1. 32 MB dejan lugar de sobra; si el lector avisa «BUFFER FULL?», se pierde justo el final, que es la ventana.
- **El registro de texto (`nxlink`) debe traer, a los ~60 s y al final,** las dos líneas:

  `GPU timeline: offset X ns, known within ±Y us over N samples`

  `submission spans: N read, 0 submissions without one (every slot in use), 0 never written, 0 end before start, 0 not submitted, K in use`

  La **±Y** como en J1 (±61 µs). **En la segunda, «without one», «never written» y «end before start» tienen que ser 0** (el «in use» son los últimos envíos, que todavía no terminaron). **Si «without one» no es 0** hubo envíos sin tramo (el anillo de 512 se llenó): el lector lo cuenta, y la corrida sirve igual, pero hay que decir cuántos.
- **No hay marcas nuevas en la SD ni en la carpeta del usuario:** sólo el `trace.bin`.

## Qué mira el agente

Con `python -I tools/pacing_report.py artifacts/S7-05k-20261201/consola-10/trace.bin` (la misma ventana de la aldea, desde el cuadro 2400): las secciones 1 a 6 de siempre, y la **7, «EVERY SUBMISSION ON THE GPU»**, nueva. **Antes de leerla:**

- **El ritmo.** Si L1 da bastante menos de 22,8 cuadros/s, **las marcas cambiaron lo que miden** (un `BOTTOM_OF_PIPE` puede ser, en el *driver*, «esperar a que la GPU quede quieta y escribir», y eso impide que dos envíos seguidos se solapen). Los números de la sección 7 valen entonces como cota, no como el sistema sin medir.
- **La comprobación de las pantallas** (última línea de la sección 7): «screens whose begin lies inside the span of the submission kGpuBeginSubmit names: N of N». **Tiene que ser todas.** Si no, el emparejamiento de la sección 6 o el reloj tienen un problema, y los demás números no valen.
- **El aviso «BEGAN BEFORE ITS SUBMISSION BEGAN»** de la sección 6 no debe aparecer (como en J1).

| Pregunta | Qué se mira (sección 7) | Si da esto, significa | El paso siguiente |
|---|---|---|---|
| **¿Está llena la GPU?** | «GPU busy by the union of the submissions' spans» | **~95 % o más:** la GPU no queda quieta. El 64 % de las pantallas era un piso: **el resto es trabajo de otros envíos.** El límite es lo que la GPU trabaja por cuadro | Ver quién ocupa ese tiempo, abajo |
| | | **~65-70 %:** la GPU queda quieta de verdad, aunque haya cola | Ver qué termina cada hueco, abajo |
| **¿Quién ocupa la GPU?** | «time inside the spans»: la composición del *presenter* contra los envíos del *renderer* | **La composición del *presenter* es ~10-16 ms por cuadro:** la composición es el trabajo que no se veía. Es lo que hay que aligerar | Medir qué cuesta de ella: la resolución de la ventana contra la de las pantallas a 3×, el filtro, el formato de las imágenes. Probar una composición sin escalado, o que el *renderer* escale en su propia pasada |
| | | **La composición es unos ms y el resto es del *renderer*, más que sus pantallas:** hay envíos del *renderer* que no son pantallas (copias, transferencias, las pasadas de `PaceGpu`) y cuestan | Sacar del tramo de cada envío qué lleva, con las marcas por envío contra `kRenderListOut` |
| **¿Espera la GPU?** | «what ended each gap»: «already submitted before the gap began», y la línea «held at its own start»; «wait at the start» por dueño | **Los huecos que esperaron son casi todos, y casi todo su tiempo es «held at its own start»:** la GPU ya había visto el envío (`Seen`) y no lo empezó: un semáforo. **Mirar de quién:** si los envíos que esperan son los de la composición, espera una pantalla del *renderer* (`kPresentWait`); si son los del *renderer*, algo del *presenter* o de la cola | Quitar la espera, o reordenar los envíos para que la composición no frene a la siguiente pantalla |
| | | **Los huecos son «submitted after the gap began»:** la GPU no tenía qué correr. Con la cola de ~80 ms de J1 esto sería sorprendente | Volver a mirar `kGpuSubmit` contra los tramos: ¿hubo un tramo que terminó pero el siguiente se envió tarde? |
| **¿Cuánto tarda la composición?** | «the presenter's composition on the GPU»: por envío y por cuadro | **Por envío ~16 ms o más:** es la causa. **Por envío ~1-3 ms:** no lo es (en la PC dio 2,3 ms, pero ahí la GPU es la CPU y no vale) | El mismo de arriba |

**Lo que el lector no puede decir:**
- **Dónde dentro de un envío se va el tiempo.** El tramo es de ida y vuelta, del primer al último comando; no separa vértices, fragmentos ni copias.
- **Los envíos que no pasan por `core/submit.cpp`:** el de la señal del *presenter* (`vk_swapchain.cpp`) y el vacío que exporta un archivo de sincronización (`kFenceSubmit`) no llevan comandos, y no tienen tramo.
- **Si la composición se solapa con las pantallas del *renderer*.** `Begin` espera a todo lo anterior en la cola, así que dos envíos seguidos nunca se solapan en estas marcas, aunque la GPU pudiera hacerlo.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con la salida de la sección 7 y las líneas `GPU timeline:` y `submission spans:` del registro.
