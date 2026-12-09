# S7-07, sesión de consola 11: ¿cuánto gana el frente de PICA?

Estado: **hecha** (8 de diciembre; [E187](../EXPERIMENTOS.md)). **La imagen, bien.** **El frente cumple el ADR-009:** a 2× en el campo, `render_cpu` baja 4,6 ms (20,5 → 15,8) y los cuadros/s suben de 45 a 48. Ninguna escena pierde cuadros/s. **Los recortes ganan ~2 ms** en el campo. Con todo encendido, 2× va a ~50 cuadros/s; el *renderer* espera al frente ~3,4 ms por cuadro, y eso es casi todo lo que falta para 60. Guía del 8 de diciembre para la única sesión del undécimo bloque de S7-07 ([E186](../EXPERIMENTOS.md), [ADR-009](../decisions/ADR-009-frente-de-pica.md)).

En la [sesión 10](s7-07-consola-10.md) ([E185](../EXPERIMENTOS.md)), 2× en el campo quedó en 42–44 cuadros/s. Para 60 faltan ~5 ms de CPU. El undécimo bloque trae dos cosas:

- **El frente de PICA.** Un hilo nuevo, `mh4n-pica`, lee las listas de comandos del juego antes que el *renderer* y corre la ruta de la CPU (las partículas del campo). **Viene apagado.**
- **Los recortes chicos** de 4u-native y xx-native. **Vienen encendidos.**

Se espera que 2× en el campo baje de ~21,5 a **~18 ms, unos 55 cuadros/s**. Es una estimación: nada de esto corrió en la consola.

El frente no se puede prender y apagar durante la corrida. Por eso la sesión son **dos arranques en frío con el mismo recorrido**: R1 con el frente encendido y R2 apagado. Los recortes sí se alternan solos, cada 300 cuadros del juego (~8 s), en las dos corridas.

La sesión tiene tres preguntas:

1. **¿La imagen sigue bien con el frente encendido?** La PC no puede comparar capturas con los tres hilos andando, así que lo que veas vos es la prueba.
2. **¿Cuánto baja `render_cpu` a 2× en el campo?** El ADR-009 pide al menos 3 ms.
3. **¿Bajan los cuadros/s en alguna escena?** El autor lo dejó apagado porque en su teléfono bajaban.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07j-20261207/view/send/dekopon-game.nro`. Empieza por `9ef5a15a…`, lleva `0075`–`0142` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E185. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido**, con el frente **encendido**. Mirá la imagen todo el tiempo: triángulos que parpadean, modelos rotos, partículas raras (humo, chispas, polvo), texturas o luces raras. HOME → **Cerrar** | La línea **R1** | ~7 min |
| R2 | **Arranque en frío.** **El mismo recorrido**, con el frente **apagado**. HOME → **Cerrar** | La línea **R2** | ~7 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido**, igual las dos veces:

1. **La aldea, a 3×:** 2 veces el ida y vuelta.
2. **El campo, a 3×** con el suavizado: ~1 min girando la cámara.
3. **El campo, a 2×** desde el menú (L3; sin FSR, con el suavizado): **2 minutos** girando la cámara, **parado en el mismo lugar en las dos corridas**.

Si R1 se cuelga o se cierra, avisale al agente en el momento.

## Las líneas de `nxlink` (desde `artifacts/S7-07j-20261207/view/send/`)

**R1**, con el frente encendido:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=60 --env MH4N_GPU_PASSES=120 --env MH4N_CORE_PROBE=120 --env MH4N_SMALL_CUTS=alt:300 --env MH4N_PICA_AHEAD=1
```

**R2**, con el frente apagado: la misma, sin `--env MH4N_PICA_AHEAD=1`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en las dos |
| **La línea de arranque del frente** | R1: `the command lists are decoded ahead, on a thread of their own`, y `pica_front_draws` mayor que 0. R2: ninguna de las dos | Si R1 dice `no command came through the render queue`, el frente no arrancó y la corrida no sirve |
| **Las líneas `small cuts: on` / `off at game frame N`** | Una cada 300 cuadros | — |
| **La imagen** | Igual en las dos corridas | Lo que veas vos |
| **`render_cpu` a 2× en el campo** | R1 al menos 3 ms más bajo que R2 | E185: ~21,5 ms. La meta: 16,7 |
| **Los cuadros/s** (las líneas `view:`) | R1 igual o más alto en las tres escenas | E185: aldea 39, campo a 3× con suavizado 31, campo a 2× 42–44 |
| **La línea `front:`** (R1) | `cpu_ms/f` por debajo de 16,7; `take_wait_ms/f` chico; `replay_us/draw` | En la PC, en las escenas pesadas: 1,0 ms, 0,6 ms y 0,5 µs |
| **Los recortes: encendidos contra apagados** | `render_cpu` más bajo con los recortes encendidos | Dentro de cada corrida, por las líneas `small cuts:` |
| **Las líneas `core probe:`** | Los tres hilos entran en los núcleos 0 y 1 | E185 |

El `cpu_path_ms/f` de la línea `front:` **no se compara** con el `cpu_path_ms` del *renderer*: el del frente mide más cosas.

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **El frente baja `render_cpu` 3 ms o más** a 2× en el campo, y los cuadros/s no bajan en ninguna escena | El bloque siguiente lo deja encendido por defecto en la consola, y busca lo que falte para 60 |
| **Baja menos de 3 ms** | Condición 1 del ADR-009: queda apagado y se pasa a su opción B |
| **Los cuadros/s bajan en alguna escena** | Condición 2 del ADR-009: los tres hilos no entran en dos núcleos. Queda apagado y decide el director |
| **La imagen se rompe en R1** | Se anota cuándo y qué se vio. El frente queda apagado hasta aislarlo |
| **La imagen se rompe en las dos** | Son los recortes. Se mira si coincide con los tramos `small cuts: on` |
| **Los recortes bajan `render_cpu`, o no cambian nada** | Quedan encendidos, como ya están |
| **Los recortes lo suben** | Se apagan por defecto |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
