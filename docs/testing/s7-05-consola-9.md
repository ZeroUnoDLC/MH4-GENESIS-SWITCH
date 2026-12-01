# S7-05, sesión de consola 9: enviar a la GPU más seguido

Estado: **cortada después de K1 el 1 de diciembre ([E118](../EXPERIMENTOS.md)):** enviar cada 128 dibujos no sube el ritmo; la GPU arranca antes, pero el cuadro no se acorta.

Una sola pregunta, la que dejó abierta [E117](../EXPERIMENTOS.md): **si el *renderer* envía su grabación cada 128, 64 o 32 dibujos en vez de cada 256, ¿la GPU empieza la escena de la aldea mientras el *renderer* sigue grabando, y sube el ritmo?** La sesión 8 ([E116](../EXPERIMENTOS.md)) mostró que la GPU queda quieta ~16 ms por cuadro mientras se graba la lista GX grande (~300 dibujos, ~22 ms), porque el primer envío de esa lista sale a los 256 dibujos, ~19 ms después de empezar. Apagar la regla de la pasada (`MH4N_SUBMIT_AT_PASS=0`) no cambió nada (E117). Falta probar el umbral mismo.

**Es una medición, no una configuración para jugar.** Los relojes son los de siempre de portátil (CPU 1020 MHz, GPU 460,8 MHz).

## Lo que se sabe de la PC, y por qué las tres corridas apagan la regla de la pasada

El parche `0068` hace que el umbral blando salga de `MH4N_DRAWS_PER_SUBMIT` (16 a 512; sin la variable, 256: nada cambia). En la PC (G2 a 3×, ventana desde el cuadro 2400, lavapipe: sólo valen las cuentas):

| | envíos por cuadro del juego | pasadas | dibujos retenidos por la regla de la pasada |
|---|---|---|---|
| 256 (por defecto) | 5,00 | 19,0 | ~0,3 |
| 64 | **5,00** | 19,0 | **~187** |
| 64 y `MH4N_SUBMIT_AT_PASS=0` | **8,03** | 22,2 | 0 |

**Con la regla de la pasada puesta, un umbral menor casi no cambia dónde se envía,** porque los dibujos de una misma pasada se retienen hasta el corte, o hasta el límite duro de 512. En la PC, las escenas de ese tamaño son una sola pasada.

**Por eso las tres corridas llevan la regla apagada** (`--env MH4N_SUBMIT_AT_PASS=0`), y lo único que cambia entre ellas es el umbral. **J2 ([E117](../EXPERIMENTOS.md)) es la línea base:** la regla apagada con 256 dio lo mismo que J1. Si con la regla apagada el ritmo sube al bajar el umbral, el efecto es del umbral. La revisión del orquestador reemplazó así el plan del subagente, que tenía tres corridas con la regla puesta y una cuarta sin ella.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05j-20261201/view/send/dekopon-game.nro` (`c4cdeee0…`, SHA-256 completo en `artifacts/S7-05j-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados como el de la sesión 8 (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.**
- **Sin `--shots`.**
- **Que no haya ningún `trace-*.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. Pasale al agente la IP que muestra el cargador | — | 2 min |
| K1 | **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y**. No toques nada. Mirá y escuchá | La línea de abajo con `--env MH4N_DRAWS_PER_SUBMIT=128` y `trace-k1.bin` | ~4 min |
| K2 | Arranque en frío otra vez, y lo mismo | La línea con `=64` y `trace-k2.bin` | ~4 min |
| K3 | Arranque en frío otra vez, y lo mismo | La línea con `=32` y `trace-k3.bin` | ~4 min |
| Fin | Copiá `trace-k1.bin`, `trace-k2.bin` y `trace-k3.bin` de `switch/mh4g/native/` por MTP a `artifacts/S7-05j-20261201/consola-9/`, y **borralos de la SD**. Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 3 min |

**Lo que hay que anotar:** si algo se ve mal en pantalla, y si el registro cambió el ritmo (el agente lo compara con J1 y H1).

## La línea de `nxlink` (desde `artifacts/S7-05j-20261201/view/send/`)

La G2 de la sesión 8 con la variable nueva. Para K1:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_DRAWS_PER_SUBMIT=128 --env MH4N_SUBMIT_AT_PASS=0 --env MH4N_GPU_COUNTERS=60 --env MH4N_PACING_TRACE_MB=32 --env MH4N_PACING_TRACE=switch/mh4g/native/trace-k1.bin
```

K2 cambia `=128` por `=64` y `trace-k1.bin` por `trace-k2.bin`; K3, por `=32` y `trace-k3.bin`. Las tres llevan `MH4N_SUBMIT_AT_PASS=0`.

- **`MH4N_DRAWS_PER_SUBMIT`** vale de 16 a 512; fuera de ese rango se recorta y avisa, y lo que no es un entero se ignora (vale 256) y avisa. **El registro de texto (`nxlink`) debe traer, una vez, la línea** `NativeGpu: the renderer submits every N draws (MH4N_DRAWS_PER_SUBMIT)` con la N de la corrida. **Si no está, o dice «clamped» o «ignored», la corrida no sirve:** midió otra cosa.
- **`MH4N_GPU_COUNTERS=60` sigue haciendo falta:** sin él no hay *timestamps* de GPU, y sin ellos la sección 6 del lector queda vacía. También da `submits` y `submits_deferred`.
- **`MH4N_PACING_TRACE_MB=32`** como en la sesión 8: cada corrida lleva las mismas marcas que J1, más algunos envíos.
- **El registro** debe traer, a los ~60 s y al final, la línea `GPU timeline: offset X ns, known within ±Y us over N samples`, con ±Y de decenas de µs (J1 dio ±61 µs).

## Qué mira el agente

Cada corrida con `python -I tools/pacing_report.py artifacts/S7-05j-20261201/consola-9/trace-kN.bin` (la misma ventana de la aldea, desde el cuadro 2400) y `tools/s7_console_summary.sh --from 2400` sobre su registro. **La línea base es J1 (y H1), con el umbral en 256:**

| | H1 ([E114](../EXPERIMENTOS.md)) | J1 ([E116](../EXPERIMENTOS.md)) | J2 ([E117](../EXPERIMENTOS.md), la regla apagada) |
|---|---|---|---|
| cuadros del juego por segundo | 23,1 | 22,8 | 23,1 |
| CPU del *renderer* por cuadro | 30,1 ms | 30,6 ms | 29,1 ms |
| espera de la GPU (`PaceGpu`) | 11,6 ms | 11,5 ms | 12,3 ms |
| la GPU quieta | | 35,9 % de la ventana, ~15,7 ms por cuadro (p50) | |
| envíos por cuadro | | 4,70 (`submits_deferred` 2,16) | 4,67 (0) |
| primer envío de la lista grande | | ~19 ms después de empezar | |

| Qué se mira | Si da esto, **confirma** | Si da esto, **rechaza** |
|---|---|---|
| **El ritmo** (cuadros del juego por segundo) | **Sube** por encima de lo que separa a H1, J1 y J2 (22,8 a 23,1): de ~24 para arriba, y más con el umbral más bajo | Queda en 22,8 a 23,1 en las tres corridas |
| **La GPU quieta por cuadro** (sección 6, «idle per game frame», y su % de la ventana) | **Baja** de ~15,7 ms (p50) y del 35,9 %, y baja más con el umbral menor. «Why the GPU was idle»: baja «nothing submitted yet» | No baja: la GPU sigue quieta lo mismo |
| **Los envíos por cuadro** (`submits`) | **Suben** respecto de 4,7: más envíos por cuadro cuanto menor es el umbral | **No suben:** algo no llegó (ver la línea del umbral en el registro) |
| **La latencia del primer envío** (sección 6, «submission latency») | Baja de ~19 ms | Sigue en ~19 ms |
| **El costo** | La CPU del *renderer* sube poco: ~120 µs por envío de más (E116), es decir, menos de 1 ms por cuadro con unos 3 a 6 envíos de más (en la PC, 64 con la regla apagada dio +3) | La CPU del *renderer* sube más de 2 ms por cuadro, o el ritmo **baja**: el costo de los envíos le gana a lo que la GPU adelanta |

Lectura de conjunto:
- **El ritmo sube y el hueco baja:** el umbral era el freno. Se elige el N de mayor ritmo, siempre que la CPU no haya subido más de lo que se ganó, y se propone en un parche aparte un valor por defecto para Horizon, con la regla de la pasada apagada.
- **Los envíos suben pero el ritmo no se mueve:** enviar antes **no** adelanta a la GPU. Hay que ver en la sección 6 por qué: la GPU espera una dependencia, un semáforo o el candado de la cola. Esta línea se descarta, porque el freno es otro.
- **Los envíos no suben:** algo no llegó. Puede que la variable no se haya leído, o que la grabación se corte antes por otro motivo. Se mira el registro de texto antes de seguir.
- **El ritmo baja con el umbral menor:** el costo de enviar le gana a la GPU. Se anota el umbral a partir del cual pasa.

**Lo que esta sesión no puede decir:** si el cambio de ritmo es del umbral o del ruido de una sola corrida cada uno (J1, J2 y H1 estuvieron dentro de 0,3 cuadros/s); por eso el criterio pide un salto claro y no una décima. Si el resultado cae en la zona gris, se repite la corrida que más se acerca.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con la sección 6 de cada corrida y la línea `GPU timeline:` del registro. Las trazas quedan en `artifacts/S7-05j-20261201/consola-9/` (privado) y se borran de la SD.
