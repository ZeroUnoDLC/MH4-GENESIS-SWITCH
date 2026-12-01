# S7-05, sesión de consola 5: los programas de PICA compilados

Estado: **hecha el 1 de diciembre ([E112](../EXPERIMENTOS.md)).**
- **Lo que se ganó:** los programas compilados bajan 4,7 ms de CPU del *renderer* por cuadro (35,5 → 30,8).
- **Lo que no cambió:** el ritmo sigue en 23 cuadros/s, porque la espera de la GPU sube lo mismo.

El NRO `view` es `1e4ac184…`, con la serie `0001`–`0066` y los programas de PICA del juego compilados ([E111](../EXPERIMENTOS.md)). **Es privado**, porque lleva código generado a partir del juego.

Una sola pregunta: **¿cuánto baja la CPU del hilo del *renderer* cuando el camino de la CPU deja de interpretar los programas de PICA?** En E110, ese camino gastaba 8,2 ms por cuadro con 74 198 pasos del intérprete, y la CPU del *renderer* era el límite: 35 ms por cuadro, a 23 cuadros/s.

## Qué hay que tener

- **El NRO** de `artifacts/S7-05e-20261201/view/send/dekopon-game.nro`.
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.**
- **Sin `--shots`.**

## La sesión (~12 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y**. Pasale al agente la IP que muestra el cargador | — | 3 min |
| F1 | No toques nada. Mirá y escuchá | Los contadores, con los programas compilados (el valor por defecto) | ~4 min |
| F2 | Arranque en frío, **Y**. No toques nada | Lo mismo con `--env MH4N_PICA_NATIVE=off`: el intérprete, como antes | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

Las dos corridas usan el mismo NRO y sólo cambian en el intérprete, así que su diferencia mide sólo eso. F2 es también el control contra E1.

**Lo que hay que anotar:** si algo se ve mal, sobre todo en la geometría de los personajes y los objetos (los programas compilados son los de los *geometry shaders*), en qué corrida y en qué minuto.

## Las líneas de `nxlink` (desde `artifacts/S7-05e-20261201/view/send/`)

Las dos llevan G2 en la línea:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

- **F1:** así.
- **F2:** agrega `--env MH4N_PICA_NATIVE=off`.

## Qué mira el agente

Con `tools/s7_console_summary.sh` desde el cuadro 2400:

| Pregunta | Qué se mira |
|---|---|
| **¿La consola encuentra la tabla?** | En F1, «the code library has 45 PICA programs compiled». En F2 no tiene que aparecer |
| **¿Cuánto baja la CPU?** | F1 contra F2: la CPU del hilo del *renderer* (p50 y p95), que es CPU de verdad, y los pasos del intérprete por cuadro. Después, `cpu_us`, que es tiempo de reloj (E109) |
| **¿Sube el ritmo?** | Los cuadros/s de F1 contra F2 y contra E1 (23,0). Si la CPU del *renderer* baja y el ritmo no sube, el límite pasó a otro lado: la espera de la GPU o el hilo del juego |
| **¿Cambió algo a la vista?** | Lo que vio el director. En la PC, el modo `check` dio 0 diferencias en 1,8 millones de ejecuciones |
