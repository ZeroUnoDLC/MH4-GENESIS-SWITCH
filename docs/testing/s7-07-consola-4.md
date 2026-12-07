# S7-07, sesión de consola 4: por qué se turnan la CPU y la GPU en la aldea

Estado: **hecha** (6 de diciembre; [E173](../EXPERIMENTOS.md)). No es A ni D: todas las esperas de la aldea son `gated`, con la CPU muy adelantada y el *renderer* despierto a tiempo. Con la memoria a 1600 MHz, el hueco de la GPU baja un 12 % (14,7 → 12,9 ms) y lo medido por los pases un 2 %: los ~15 ms por cuadro son trabajo de la GPU que no se mide, limitado sobre todo por la memoria (C). `gated` no separa B de C, y la tabla de abajo lo daba como B. El plan cambió durante la sesión: R2 no estaba en la guía y fue la de R1 con la memoria a 1600, elegida por el director. Guía del 6 de diciembre para la única sesión del cuarto bloque de S7-07 ([E172](../EXPERIMENTOS.md)).

En E171, en la aldea a 3×, cada cuadro duraba ~40 ms. El *renderer* trabajaba 26,5 ms y pasaba **12 ms bloqueado**, mientras la GPU trabajaba 25,9 ms y pasaba **14 ms ociosa**. Un tercer cuadro en vuelo no cambiaba nada.

La sesión tiene dos preguntas:

1. **¿Por qué se turnan?** La línea `breakdown pacing:` de `0113` distingue cuatro causas:
   - **A:** la CPU envía tarde el trabajo del cuadro;
   - **B:** el trabajo está enviado pero la GPU no lo empieza;
   - **C:** la GPU está ocupada en algo que los tiempos no cubren;
   - **D:** el aviso de que la GPU terminó, o el despertar del *renderer*, llegan tarde.
2. **¿Lo arregla el interruptor que corresponde?** `MH4N_PACE_LATE=1` es para A y `MH4N_PACE_SPIN_US` para D. B y C no tienen arreglo en este NRO: van a otro bloque.

Sólo hace falta la aldea. Las corridas se cortan al salir de ella.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07c-20261206/view/send/dekopon-game.nro`. Empieza por `b1592a5e…`, lleva `0075`–`0114` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y memoria 1331,2, como en E171. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea**: 5 s quieto y 3 veces el ida y vuelta, como en la sesión 3. HOME → **Cerrar** | La línea **R1** | ~5 min |
| R2 | Arranque en frío. La aldea, igual | La línea **R2**, que el agente elige según R1 | ~5 min |
| R3 | Sólo si el agente la pide. Arranque en frío. La aldea, igual | La línea **R3** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-07c-20261206/view/send/`)

**R1**: la de la sesión 3, a 3× y con todo por defecto.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120
```

Las siguientes, según lo que diga R1:

| R1 dice | R2 | R3 |
|---|---|---|
| **A** (`idle_cpu` cerca de `gap`, casi todo `starved`) | R1 más `--env MH4N_PACE_LATE=1` | Sólo si R2 mejora pero no llega a 30: R2 más `--env MH4N_DRAWS_PER_SUBMIT=96` |
| **D** (`done_before` > 0, o `woke_late` de 1–2 ms o más) | R1 más `--env MH4N_PACE_SPIN_US=20000` | — |
| **B** o **C** | — (la sesión termina con R1) | — |
| Mezclado, o `clock_pm` de 0,5 ms o más | R1 más `--env MH4N_PACE_LATE=1` | R1 más `--env MH4N_PACE_SPIN_US=20000` |

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` en todas | E171 |
| **Las líneas de arranque** | En R2 o R3, `pacing: MH4N_PACE_LATE=1 …` o `pacing: MH4N_PACE_SPIN_US=…` | E172 |
| **`breakdown pacing:`** en R1, en las ventanas de la aldea | `pushes/frame` cerca de 2,00; `clock_pm` por debajo de 0,5 ms; `idle_cpu` contra `idle_queue`; cuántas esperas quedan `starved`, `gated` o `busy`; `done_before`, `woke_late`, `queued`, `lag_values`; `present_hold` y `present_lock_wait` | E171: 12 ms bloqueado y 14 ms de GPU ociosa por cuadro |
| **Las filas `breakdown pacing wait:`** | Si las esperas de la pantalla de arriba y las de abajo se comportan distinto | — |
| **El arreglo contra R1** | Menos `blocked/frame` y menos `gap_ms`, y la aldea más cerca de 30 cuadros/s | R1 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| A, y `MH4N_PACE_LATE=1` sube la aldea a ~30 | `MH4N_PACE_LATE` pasa a venir encendido, y se ajusta el primer envío |
| D, y `MH4N_PACE_SPIN_US` saca el bloqueo | Se cambia la espera que bloquea por una que pregunta, sin gastar un núcleo entero |
| B | El bloque siguiente separa el trabajo del presentador del que espera el *renderer* |
| C | Sólo sirve quitarle trabajo a la GPU en la aldea |
| El arreglo de la causa no mueve nada | Se revisa la causa con las filas `wait:` antes de otro intento |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
