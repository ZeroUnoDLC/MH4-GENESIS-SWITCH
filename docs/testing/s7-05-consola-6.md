# S7-05, sesión de consola 6: el registro de tiempos (quién espera a quién)

Estado: **hecha el 1 de diciembre ([E114](../EXPERIMENTOS.md)):** cuadros de exactamente 2 o 3 VBlanks (40 % y 60 %), y el hilo del *renderer* ocupado el 99,8 % del tiempo.

El NRO es el de la sesión 5 (`1e4ac184…`, [E111](../EXPERIMENTOS.md)), el mismo que ya está en la consola. **No hay NRO nuevo.** El NRO es privado, porque lleva código generado a partir del juego.

Una sola pregunta, la que dejó abierta [E112](../EXPERIMENTOS.md): con los programas compilados, el *renderer* está ocupado ~71 % del tiempo y la GPU ~65 %, a 23 cuadros/s. **¿Quién espera a quién en cada cuadro?**

La hipótesis a confirmar o rechazar: **los 23 cuadros/s son una mezcla de cuadros de 2 VBlanks (33 ms) y de 3 (50 ms)**, así que lo que limita es llegar a tiempo a un VBlank. Un candidato es el *presenter*, que comparte la cola de la GPU con el *renderer* (modo FIFO) y la frena hasta el vsync.

## Qué hay que tener

- **El NRO** de `artifacts/S7-05e-20261201/view/send/dekopon-game.nro`.
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.**
- **Sin `--shots`.**
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes: el NRO lo reescribe, pero así no se mezcla con nada.

## La sesión (~8 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y**. Pasale al agente la IP que muestra el cargador | — | 3 min |
| H1 | No toques nada. Mirá y escuchá | **Una sola corrida:** la línea de abajo | ~4 min |
| Fin | Copiá `switch/mh4g/native/trace.bin` por MTP a `artifacts/S7-05f-20261201/consola-6/`, y **borralo de la SD**. Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 2 min |

**Lo que hay que anotar:** si algo se ve mal, y si el registro cambió el ritmo (el agente lo compara con E112).

## La línea de `nxlink` (desde `artifacts/S7-05e-20261201/view/send/`)

La de la sesión 5 (F1, con G2) más dos `--env`:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_PACING_TRACE=switch/mh4g/native/trace.bin
```

- **`MH4N_GPU_COUNTERS=60` hace falta:** sin él, el *renderer* no lee su reloj y los tiempos de `kRenderPace` y `kRenderGpu` no existen.
- **El archivo se escribe cada 2 s** por un hilo propio, así que queda completo hasta 2 s antes del final. Si la corrida se corta, sirve igual.
- **¿Alcanzan los 16 MB?** Sí, no hace falta subir `MH4N_PACING_TRACE_MB`:
  - el búfer son 1 Mi marcas (16 MB). Una corrida de la PC con las mismas opciones dio **60,5 marcas por cuadro del juego** (181 176 marcas en 2995 cuadros);
  - a 23 cuadros/s son ~1400 marcas/s, y los 5400 cuadros (~235 s más el arranque) dan ~330 000 marcas, **un tercio del búfer**;
  - aun con el ritmo de marcas que dice el encabezado del código (una marca cada ~340 µs, ~6 min en el búfer), 4 min caben;
  - el riesgo es que las marcas de la consola salgan más seguido que las de la PC (por ejemplo `kGuestSleep`, que es la más frecuente: 9,6 por cuadro). Si el búfer se llena, **las marcas nuevas se descartan**, o sea que se pierde justo el final, que es la ventana. El lector avisa («BUFFER FULL?») cuando el total es un múltiplo exacto de 64 Ki marcas. Si pasa, se repite con `--env MH4N_PACING_TRACE_MB=32`.

## Qué mira el agente

Con `python -I tools/pacing_report.py artifacts/S7-05f-20261201/consola-6/trace.bin` (por defecto, la ventana de la aldea: desde el cuadro 2400 del juego, según los `kFrameStart`, como `tools/s7_console_summary.sh --from 2400`; `--from-frame` y `--to-frame` la cambian, y `--from-s` y `--to-s` mandan sobre ellos. Si la corrida no llega al cuadro 2400, usa el último 40 % y lo dice) y después `--dump-s S --dump-len 0.5` para mirar a ojo unos pocos cuadros. La PC (lavapipe, reloj virtual) no dice nada de esto: **los VBlanks de una corrida determinista de la PC salen todos de 3 cuadros, porque el reloj es virtual.**

| Pregunta | Qué se mira | Qué confirma la hipótesis | Qué la rechaza |
|---|---|---|---|
| **¿Los cuadros son de 2 o 3 VBlanks?** | Sección 3: el histograma de VBlanks por cuadro (con `kSwapApplied`) y el período del VBlank (debe ser ~16 667 µs, con poco *jitter*) | ~100 % de cuadros de 2 o 3, y la media cerca de 2,6 VBlanks (60 / 23). 23 cuadros/s son ~40 % de cuadros de 2 y ~60 % de 3 | Cuadros de 1, 4 o más en cantidad, o una media que no da 23. Entonces el ritmo no es una cuantización del VBlank, sino otra espera |
| **¿Qué distingue a un cuadro de 3 de uno de 2?** | Sección 3, la tabla por largo de cuadro: espera de la cola del juego, CPU ocupada del *renderer*, `pace` y GPU, por cuadro | Los cuadros de 3 tienen más trabajo del *renderer* (CPU + espera) que no entra en 33 ms | Los de 3 tienen el mismo trabajo que los de 2: la causa es el reloj o la cola, no el trabajo |
| **¿Llega el *renderer* a tiempo?** | Sección 4: de `kSwapCount` a `kPublishSwap`, y cuántas veces pasa de un período de VBlank | Muchas publicaciones tardías justo en los cuadros de 3 | Casi ninguna tarde: el *renderer* publica a tiempo y el cuadro de 3 viene del juego |
| **¿Quién frena al juego?** | Sección 5: `kQueueWait` por cuadro (el hilo del juego espera la cola del *renderer*) y `kGuestIdle` | Mucha espera de la cola en los cuadros de 3: el *renderer* es el cuello | Cola sin espera y el juego sin hilo para correr: el límite es el juego o su limitador |
| **¿Es el *presenter*?** | Con `--dump-s`: si `kRenderPace` y el final de `kRenderFrame` caen pegados a un VBlank cuando la espera de la GPU crece | Las esperas terminan alineadas con el VBlank, no con el fin del trabajo de la GPU | — |

**Lo que el lector no puede decir:** el *presenter* de nuestro NRO no tiene marcas (las `kApp*` son de la aplicación de Android de 4u-native y no salen), así que **un bloqueo del *presenter* sólo se ve de forma indirecta**, por la alineación con el VBlank. Si el dato indirecto apunta a él, el paso siguiente es marcar el *presenter* del NRO (entrada y salida de su `present` y de su espera), y no seguir recortando CPU del *renderer*.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con la salida del lector.
