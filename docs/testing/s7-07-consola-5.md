# S7-07, sesión de consola 5: dónde se van los ~15 ms de la GPU en la aldea

Estado: **hecha** (6 de diciembre; [E175](../EXPERIMENTOS.md)). Los ~15 ms son el cómputo: ~13 ms por cuadro en la aldea a 1331, en 13–17 despachos, limitados sobre todo por la memoria (cada despacho baja un 10–13 % con la memoria a 1600). La GPU no descansa: entre envíos quedan 0,7 ms por cuadro. El orden cambió durante la sesión. R1 corrió con la memoria a 1600, porque sys-clk había quedado así desde la sesión 4, y se comparó con R2 de E173. R2 corrió con la memoria a 1331, para tener la referencia y ver cuánto depende de ella. Guía del 6 de diciembre para la única sesión del quinto bloque de S7-07 ([E174](../EXPERIMENTOS.md)).

En E173, en la aldea a 3×, cada cuadro duraba ~40 ms:
- los cinco pases de `0106` medían 25,9 ms de GPU;
- **~14,7 ms por cuadro quedaban fuera de todos los pases** (`gap_ms` de `0109`);
- con la memoria a 1600 MHz, ese hueco bajaba un 12 % y lo medido un 2 %. Por eso parece trabajo de la GPU limitado por la memoria, y no una espera. Pero nada lo nombraba.

`0115` pone **cada envío a la cola** entre dos marcas de tiempo y, dentro de cada envío, una marca donde cambia el tipo de trabajo. Así reparte el tiempo de la GPU en categorías:
- dibujos (`draw`) y subidas de texturas (`upload`);
- mips, copias, *blits* y limpiezas;
- lecturas, cómputo, retroalimentación y barreras;
- los cinco pases y la composición del presentador (`compose`).

Lo que pasa **entre** dos envíos queda en `between_ms`. Puede ser la GPU quieta, una espera o trabajo sin marcas.

La sesión tiene una pregunta: **¿en qué categoría están los ~15 ms?**

## Qué hay que tener

- **El NRO**, `artifacts/S7-07d-20261206/view/send/dekopon-game.nro`. Empieza por `46284218…`, lleva `0075`–`0115` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en R1 de E173. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~10–20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea**: 5 s quieto y 3 veces el ida y vuelta, como en la sesión 4. HOME → **Cerrar** | La línea **R1** | ~5 min |
| R2 | Sólo si el agente la pide. **Memoria a 1600** en sys-clk. Arranque en frío. La aldea, igual | La línea **R1**, igual | ~5 min |
| Fin | Volvé las frecuencias a lo normal (memoria incluida) y apagá el *hotspot* | — | 1 min |

## La línea de `nxlink` (desde `artifacts/S7-07d-20261206/view/send/`)

**R1**: la R1 de la sesión 4, más `--env MH4N_GPU_WORK=120`.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120 --env MH4N_GPU_WORK=120
```

**R2**, con la misma línea, sólo si R1 deja los ~15 ms repartidos o en `between_ms`. Con la memoria a 1600, la categoría que baja ~12 % es la que depende de la memoria.

No hace falta una corrida sin la sonda: la referencia es R1 de E173, con el mismo recorrido, los mismos relojes y el mismo NRO salvo `0115`, que apagada no graba nada.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` (en R2, `…/1600.0`) | E173 |
| **La línea de arranque** | `GPU work: MH4N_GPU_WORK=120 …` | E174 |
| **`gpu work:`** en las ventanas de la aldea (por cuadro del juego = valor / (`vblanks`/2)) | `wall_ms` cerca de los ~40 ms del cuadro; `unaccounted_ms` cerca de 0; `dropped` cerca de 0 | E173: 40,2 ms por cuadro |
| **`between_ms` contra `busy_ms`** | Si los ~15 ms son trabajo, están en `busy_ms`; si son GPU quieta o espera, en `between_ms` | E173: 14,7 ms fuera de los pases |
| **Las categorías**, con sus bytes (`_rd_mb`, `_wr_mb`) | **`draw_ms` contra la escena de `gpu passes:`** (`other_ms`, 16,3 ms en E173); `compute_ms`, `upload_ms`, `mips_ms`, `copy_image_ms`, `blit_ms`, `barrier_ms`, `compose_ms` | E173 |
| **El costo de la sonda** | Cuadros/s y `gpu passes:` como en R1 de E173 (24,6 cuadros/s; pases 25,9 ms). Si bajan más de ~1 cuadro/s, las marcas frenan a la GPU y los repartos se leen con cuidado | E173 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| Una categoría lleva 10 ms o más fuera de los pases (por ejemplo, `compute` o `upload` en el preludio de cada grabación) | El bloque siguiente recorta esa categoría, con su interruptor y la misma imagen |
| `draw_ms` supera la escena de `0106` en ~15 ms | Hay dibujos fuera de los cuadros de `0106`, por ejemplo la primera grabación antes de la marca de inicio del cuadro. El bloque siguiente busca cuáles son y por qué cuestan |
| Casi todo está en `between_ms` | La GPU queda quieta o espera entre envíos, aunque E173 dijera memoria. R2 con la memoria a 1600 dice si ese tiempo baja igual; después, el camino del envío en el *driver* |
| Repartido entre varias, sin una dominante | R2 con la memoria a 1600 dice cuál depende de la memoria |
| La sonda baja el ritmo más de ~1 cuadro/s | Los repartos incluyen el costo de las marcas: se comparan las proporciones, no los ms |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
