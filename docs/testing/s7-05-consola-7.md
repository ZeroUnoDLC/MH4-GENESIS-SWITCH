# S7-05, sesión de consola 7: qué reloj sube el ritmo

Estado: **hecha el 1 de diciembre ([E115](../EXPERIMENTOS.md)):** la GPU mueve el ritmo y la CPU no. MAILBOX tampoco cambia nada. La GPU sólo llegó a 614,4 MHz.

**Es una prueba de diagnóstico, no una configuración para jugar:** la meta sigue siendo 30 cuadros/s con los relojes de portátil (CPU 1020 MHz, GPU 460,8 MHz).

[E114](../EXPERIMENTOS.md) mostró tres cosas en la aldea a 3×:
- los cuadros duran exactamente 2 o 3 VBlanks;
- el hilo del *renderer* está ocupado el 99,8 % del tiempo, con ~32 ms de CPU y ~12 de espera de la GPU por cuadro;
- la GPU trabaja sólo el 64 % del tiempo.

Esta sesión sube un reloj por vez y mira cuál mueve el ritmo:
- **GPU a 768 MHz** (CPU normal): si el ritmo sube, el límite es la latencia de la GPU, y la palanca es aligerar el trabajo de la GPU;
- **CPU a 1785 MHz** (GPU normal): si el ritmo sube, la palanca es la CPU del *renderer*.

Son relojes oficiales de la consola: 768 MHz es el de la GPU en el dock, y 1785 MHz el de la CPU durante las cargas. Se usan sólo durante una corrida de ~4 min cada uno.

## Qué hay que tener

- **El NRO** de la sesión 5 y 6: `artifacts/S7-05e-20261201/view/send/dekopon-game.nro` (`1e4ac184…`, privado). No hay NRO nuevo.
- **En la SD**, lo de siempre, sin `trace-*.bin` viejos en `switch/mh4g/native/`.
- **sys-clk**, para fijar los relojes de cada corrida. El registro guarda los relojes en cada línea `view:`, y el agente comprueba que fueron los pedidos.
- **Sin `--shots`.**

## La sesión (~15 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil. **sys-clk: GPU 768 MHz, CPU 1020 MHz.** Arranque en frío: HOME, **X**, **Cerrar**, **R**, **Y**. Pasale al agente la IP que muestra el cargador | — | 3 min |
| I1 | No toques nada | La corrida, con el registro en `trace-i1.bin` | ~4 min |
| — | **sys-clk: GPU 460,8 MHz, CPU 1785 MHz.** Arranque en frío, **Y** | — | 2 min |
| I2 | No toques nada | La corrida, con el registro en `trace-i2.bin` | ~4 min |
| Fin | **sys-clk: los relojes normales.** Copiá `trace-i1.bin` y `trace-i2.bin` de `switch/mh4g/native/` por MTP a `artifacts/S7-05g-20261201/consola-7/`, y **borralos de la SD**. Apagá el *hotspot* | — | 3 min |

## La línea de `nxlink` (desde `artifacts/S7-05e-20261201/view/send/`)

La de la sesión 6, con el búfer del registro a 32 MB (en la sesión 6 se llenó en el cuadro 5386) y un nombre por corrida:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_PACING_TRACE_MB=32 --env MH4N_PACING_TRACE=switch/mh4g/native/trace-iN.bin
```

## Qué mira el agente

Con `tools/s7_console_summary.sh` y `tools/pacing_report.py`, desde el cuadro 2400, contra H1 (E114), que tiene los relojes normales.

| Resultado | Qué quiere decir |
|---|---|
| **I1 sube mucho, I2 poco** | El límite es la latencia de la GPU: aligerar la GPU (`fmulz`, el TEV, las normales, la pantalla de abajo a escala 1) es la palanca |
| **I2 sube mucho, I1 poco** | El límite es la CPU del *renderer*: seguir recortándola, junto con lo que mantenga corta la espera de la GPU |
| **Los dos suben** | Las dos cuentan. El reparto de 2 y 3 VBlanks de cada una dice cuánto pesa cada una |
| **Ninguno sube** | El límite es otra cosa: la sincronización entre el juego y el *renderer*, por ejemplo las interrupciones de la GPU |

Además: `clk=` de cada línea `view:` tiene que mostrar los relojes pedidos en toda la ventana. Si no, la corrida no cuenta.
