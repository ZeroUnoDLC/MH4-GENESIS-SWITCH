# S7-05, sesión de consola 4: los valores por defecto nuevos y dónde gasta el *renderer*

Estado: **preparado; nada corrió todavía.** El NRO `view` es `d52e66bd…`, con la serie `0001`–`0065` ([E109](../EXPERIMENTOS.md)).

Es una sesión corta, de dos corridas en la aldea a 3×, que busca dos respuestas:
1. **¿El NRO sin opciones rinde como C3 y D2?** Desde `0064`, el hilo del *renderer* y la copia cero vienen encendidos por defecto en la consola ([E107](../EXPERIMENTOS.md)). Hasta ahora sólo se probó en la PC.
2. **¿En qué gasta el hilo del *renderer* sus 42 ms por cuadro?** Así lo midió E106. En la PC, ~63 % del tiempo de los dibujos se va en preparar el estado de fragmentos ([E108](../EXPERIMENTOS.md)), pero en la consola también pesa el *driver* NXVK. `0065` le pasa al NRO los contadores de 4u-native (`--env MH4N_GPU_COUNTERS=60`) y los suma por segundo.

## Qué hay que tener

- **El NRO `view`** de `artifacts/S7-05d-20261130/view/send/dekopon-game.nro`, con la serie `0001`–`0065`.
- **En la SD**, lo de las sesiones anteriores: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.** El registro guarda los relojes.
- **Sin `--shots`** (E104).

## La sesión (~12 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y** | — | 3 min |
| E2 | No toques nada. Mirá y escuchá, como en D2 | Sin opciones de hilo ni de copia: lo que dan los valores por defecto | ~4 min |
| E1 | Arranque en frío, **Y**. No toques nada | Lo mismo, con `--env MH4N_GPU_COUNTERS=60` | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

E2 va primero: si los valores por defecto fallaran, se ve antes de medir lo demás.

**Lo que hay que anotar:** sólo si algo se ve o se oye mal, en qué corrida y más o menos en qué minuto. Esta sesión no graba audio.

## Las líneas de `nxlink` (desde `artifacts/S7-05d-20261130/view/send/`)

Las dos llevan G2 en la línea, con las mismas 13 pulsaciones de siempre:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3
```

- **E2:** así, sin nada más.
- **E1:** agrega `--env MH4N_GPU_COUNTERS=60`.

## Qué mira el agente

Usa `tools/s7_console_summary.sh` desde el cuadro 2400.

| Pregunta | Qué se mira |
|---|---|
| **Los valores por defecto** | En los dos registros: «the renderer runs on its own thread (2 frames queued at most)» y `screens zero-copy: on (the default on Horizon)`. El script tiene que dar `render-thread=on` y `screens-zero-copy=on` sin que la línea `args:` lo diga |
| **¿Rinde como C3 y D2?** | E2 contra D2 y C3: cuadros/s, GPU, `render_cpu`, presentados por segundo. Las opciones son las mismas y el NRO es otro. Hay una corrida de cada una, así que sólo una diferencia grande dice algo |
| **Lo que cuestan los contadores** | E1 contra E2: cuadros/s y `render_cpu`. Si E1 va mucho más lento, los milisegundos por parte están inflados, y la proporción entre partes vale más que el valor absoluto |
| **Dónde gasta el *renderer*** | Las líneas `counters sum:` de E1: los ms por cuadro de cada parte (`prep_us`, `vtx_us`, `tex_us`, `compose_us`, `pace_us`…) y lo que queda fuera de los dibujos. **Esos tiempos son de reloj, no de CPU** (E109): un tramo incluye lo que se bloquea dentro de él. Se comparan con `render_cpu` de la misma ventana. Si `draw_us` lo supera, hay esperas adentro |

**Lo que esta sesión no prueba:** otras escenas con los valores por defecto nuevos, ni la causa de las repeticiones del audio (E106).
