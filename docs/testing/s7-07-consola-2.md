# S7-07, sesión de consola 2: las preguntas a la GPU, el *flush* y el costo de cada pase a 3×

Estado: **hecha** (5 de diciembre; [E169](../EXPERIMENTOS.md)). `0104` y `0105` bajan `render_cpu` 0,9–1,3 ms, y la memoria de la consola es coherente. A 3×, la GPU se reparte en 23 ms de escena, 4,0 de enderezar y 4,0 de suavizado. El suavizado liviano ahorra sólo 0,7 ms. Sin suavizado, 3× va a ~28 cuadros/s, y el director lo ve bien y más fluido. El *renderer* espera a la GPU 9–14 ms por cuadro a 3×. Guía del 5 de diciembre: era la única sesión del segundo bloque de S7-07 ([E168](../EXPERIMENTOS.md)).

La sesión tiene tres preguntas:

1. **¿Cuánto ahorran `0104` y `0105` en la consola?**
   - En E167, el grupo de «esperas» (en realidad, preguntas a la GPU) costaba 1,5 ms por cuadro, y el de mapeos 0,5 ms.
   - En la PC, las preguntas bajan de 26 a 7 por cuadro, y los *flush* de 785 a 0.
   - El techo es de ~2 ms.
2. **¿La memoria de la consola es coherente?** Si no lo es, `0105` no cambia nada allí. La línea `breakdown commands:` lo dice con `flush[issued …]`.
3. **¿Cuánto cuesta cada pase de la GPU a 3×?**
   - En E167, la GPU tardaba 31,8 ms por cuadro a 3×, y eso era el límite.
   - `MH4N_GPU_PASSES` separa la escena, el pase que endereza la imagen, el suavizado, FSR, la copia y la presentación.
   - Además, el director juzga el suavizado liviano de `0107`, que cambia la imagen.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07a-20261205/view/send/dekopon-game.nro`. Empieza por `b69c6ebb…`, lleva `0075`–`0107` y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y memoria 1331,2. El agente revisa `clk=` en la primera línea de cada corrida; si no está en 460,8, se cambia antes del recorrido (sys-clk se aplica con el juego andando).
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~25 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido** a 2×. Al final, en el campo: **L3 → 3× → «Aplicar»**, y 90 s más girando la cámara. **Mirá cómo se ven los bordes a 3×.** HOME → **Cerrar** | La línea **R1** | ~8 min |
| R2 | Arranque en frío. **El recorrido** a 2×, sin tocar el menú. HOME → **Cerrar** | La línea **R2** | ~7 min |
| R3 | Arranque en frío. **El recorrido**, que ya arranca a 3×, sin tocar el menú. **Compará los bordes con los de R1.** HOME → **Cerrar** | La línea **R3** | ~7 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido**, igual en las tres:
1. en la aldea, 5 s quieto y 3 veces el ida y vuelta;
2. el campo, 90 s girando la cámara despacio.

## Las líneas de `nxlink` (desde `artifacts/S7-07a-20261205/view/send/`)

**R1**: la de la sesión 1, con los pases de la GPU.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120
```

- **R2**: R1 más `--env MH4N_POLL_CACHE=0 --env MH4N_FLUSH_SKIP=0`, que apaga `0104` y `0105`.
- **R3**: R1 con `--scale 3` en lugar de `--scale 2`, más `--env MH4N_AA_QUALITY=0`, el suavizado liviano.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` en las tres | E167 |
| **R2 escribe sus dos líneas de apagado** | `MH4N_POLL_CACHE=0` y `MH4N_FLUSH_SKIP=0` al arrancar | E168 |
| **R1 contra R2** | En R1, menos `render_cpu`, y en `breakdown driver:` menos llamadas y ms en `wait` y en `map` | E167: `wait` 24 llamadas y 1,5 ms; `map` 1131 y 0,5 ms |
| **`breakdown polls:`** | En R1, la mayoría de las preguntas contestadas sin el *driver*, y las esperas que bloquean, con su tiempo | E168: 26 → 7 preguntas en la PC |
| **`breakdown commands:`** | `flush[issued …]` en 0 en R1 si la memoria es coherente | E168: 785 → 0 en la PC |
| **`gpu passes:` a 3× al final de R1** | Cuánto se llevan `aa`, `upright`, `snapshot`, `present` y la escena (`other`), del total | E167: GPU 31,8 ms a 3× |
| **R3 contra el final de R1** | Menos `aa` en `gpu passes:`, y más cuadros por segundo a 3×. **El director juzga los bordes** | El final de R1 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| R2 − R1 es de ~0,5 ms o más de `render_cpu` | `0104` y `0105` quedan encendidos. Si es menos, también quedan (no cambian nada), y el ahorro se anota como no medible. No se repite la corrida |
| `flush[issued …]` es mayor que 0 en R1 | La memoria de la consola no es coherente y `0105` no hace nada allí: se agrupan los *flush* por envío en otro bloque |
| Las esperas que bloquean se llevan más de ~0,5 ms | Se busca qué espera, por el lugar que da la línea `polls` |
| A 3×, `aa` se lleva 4 ms o más, y R3 se ve aceptable y va más rápido | El director decide si el suavizado liviano pasa a ser el de 3× |
| A 3×, `aa` pesa y R3 no convence | El bloque siguiente une los pases (enderezar, suavizar y FSR) en uno |
| A 3×, la escena (`other`) es casi todo | Para 3× hay que aliviar los dibujos de la escena, no los pases finales |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
