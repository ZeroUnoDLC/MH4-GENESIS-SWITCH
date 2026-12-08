# S7-07, sesión de consola 9: ¿el segundo hilo de grabación funciona y gana en la consola?

Estado: **hecha** (7 de diciembre; [E183](../EXPERIMENTOS.md)). **El hilo funciona en la consola y la imagen está bien.** Encendido contra apagado, en las mismas escenas: la aldea a 3× pasa de 33 a 38 cuadros/s y el campo a 2× de 36 a 45, con `render_cpu` 4,5–5,3 ms más bajo. Cumple la condición del ADR-008. R2 no hizo falta. Guía del 7 de diciembre para la única sesión del noveno bloque de S7-07 ([E182](../EXPERIMENTOS.md)).

El [ADR-008](../decisions/ADR-008-segundo-hilo-de-grabacion.md) agrega un segundo hilo. El primero prepara los dibujos y el segundo los graba. En la sesión 8 ([E181](../EXPERIMENTOS.md)), sin grabar, el *renderer* tardaba un 27 % menos, y quedaba casi un núcleo libre.

En la PC el hilo da la misma imagen, también al cambiar ajustes desde el menú, y el detector de choques entre hilos no encontró ninguno nuestro. **Nunca corrió en la consola.**

Esta vez el hilo **se prende y se apaga solo cada 300 cuadros del juego (~9 s)**. Así cada escena se mide con y sin él en la misma corrida, aunque te muevas. No hace falta que te quedes quieto.

La sesión tiene tres preguntas:

1. **¿La imagen sigue bien con el hilo encendido?**
2. **¿Cuánto baja la CPU del *renderer*?** El ADR pide al menos 4 ms a 2× en el campo.
3. **¿Cuánto le cuesta el traspaso?** Las veces que hay que despertar al hilo y las esperas al vaciar la fila.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07h-20261207/view/send/dekopon-game.nro`. Empieza por `eeb4957a…`, lleva `0075`–`0129` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E181. El agente revisa `clk=` en la primera línea de la corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~10–15 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea, a 3×:** 3 veces el ida y vuelta. Después **el campo**, con el suavizado, girando la cámara ~1 min. Al final, **2× desde el menú** (L3; sin FSR, con el suavizado) y otro minuto girando en el campo. **Mirá la imagen todo el tiempo**: triángulos que parpadean, modelos rotos, texturas o luces raras, sobre todo si aparecen cada ~9 s. HOME → **Cerrar** | La línea **R1** | ~8 min |
| R2 | **Sólo si el agente la pide** (ver «Cómo se lee») | La línea **R2** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

Si el juego se cuelga o se cierra, avisale al agente en el momento: el registro dice si fue con el hilo encendido.

## Las líneas de `nxlink` (desde `artifacts/S7-07h-20261207/view/send/`)

**R1**: la de R1 de la sesión 8, sin el tramo sin grabar, y con el hilo alternado.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=60 --env MH4N_GPU_PASSES=120 --env MH4N_CORE_PROBE=120 --env MH4N_RECORD_THREAD=alt:300
```

**R2**, sólo si hace falta:

- **si la imagen se rompió:** R1 con `MH4N_RECORD_THREAD=1` en lugar de `alt:300`, en la aldea, para ver si se rompe siempre con el hilo;
- **si el traspaso cuesta mucho** (muchos despertares o esperas largas): R1 con `--env MH4N_RECORD_BATCH=4` o `=32`, según lo que pida el agente.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual |
| **Las líneas `record thread: on/off at game frame N`** | Una cada 300 cuadros | — |
| **La imagen** | Igual con el hilo encendido y apagado | Lo que veas vos |
| **`render_cpu` y `compose`**, en los tramos encendidos contra los apagados de la misma escena | Bajan. El techo es ~8 ms en la aldea a 3× | E181: 29,8 → 21,7 ms sin grabar |
| **Cuadros/s**, tramos encendidos contra apagados | Suben donde limita la CPU: la aldea a 3× y el campo a 2× | — |
| **La línea `breakdown record:`** | La CPU del hilo nuevo, los despertares por cuadro, la espera al vaciar la fila, `mirror_mismatches=0` y `errors=0` | En la PC: 28 despertares y 0,40 ms de espera por cuadro |
| **Las líneas `core probe:`** | `mh4n-record` en la lista. Los núcleos 0 y 1, más ocupados con el hilo encendido | E181: juntos, ~100 % de un núcleo |

## Cómo se lee

| Resultado de R1 | Qué sigue |
|---|---|
| La imagen bien, y `render_cpu` baja **4 ms o más** a 2× en el campo | El hilo sirve. El bloque siguiente lo deja encendido y ataca la ruta de la CPU en el campo |
| La imagen bien, pero baja **menos de 4 ms** | Se mira en qué se va el traspaso: despertares, esperas al vaciar la fila, otro núcleo ocupado. Si no se arregla, el ADR-008 se vuelve a decidir |
| **La imagen se rompe** o el juego se cuelga con el hilo encendido | Se anota cuándo y qué se vio. R2 con el hilo siempre encendido, para aislarlo |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
