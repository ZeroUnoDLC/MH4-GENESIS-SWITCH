# S7-07, sesión de consola 10: ¿cuánto ganan el giro de la espera y los recortes de la ruta de la CPU?

Estado: **hecha** (7 de diciembre; [E185](../EXPERIMENTOS.md)). **La imagen, bien.** Con el hilo encendido, la pérdida del traspaso desapareció en la aldea: `prep` 2,9 → 1,6 ms, 39 cuadros/s a 3×. **El giro no conviene** (gasta ~40 % de un núcleo y no baja `render_cpu`) y queda apagado. **Los recortes no ganan** en la consola. 2× en el campo sigue en 42–44 cuadros/s: faltan ~5 ms para 60. R2 mostró que la ruta de la CPU del campo son partículas: un dibujo de ~206 puntos (1,4 ms) y ~36 chicos que repiten su salida el 97 % de las veces. Guía del 7 de diciembre para la única sesión del décimo bloque de S7-07 ([E184](../EXPERIMENTOS.md)).

En la [sesión 9](s7-07-consola-9.md) ([E183](../EXPERIMENTOS.md)), el segundo hilo de grabación llevó 2× en el campo de 36 a 45 cuadros/s. Para 60 faltan ~4 ms de CPU. El décimo bloque trae tres cambios:

- **El segundo hilo, encendido por defecto.** Ya no hace falta pedirlo.
- **Menos pérdida en el traspaso.** Con el hilo encendido, el primer hilo perdía ~1,5 ms en `prep` y en las texturas. Una parte eran datos de los dos hilos en la misma línea de caché. En la PC, esa pérdida baja a menos de la mitad.
- **Dos recortes en la ruta de la CPU del campo.** Cada vértice que sale del *geometry shader* se convierte una sola vez, y con una tabla hecha de antemano. Están encendidos por defecto.

Además hay un interruptor nuevo, **el giro de la espera**: el hilo nuevo, antes de dormirse, gira un rato esperando más dibujos. Así hay que despertarlo menos veces. **Viene apagado**, porque en Horizon una espera que gira puede quitarle el núcleo a otro hilo, y eso la PC no lo puede mostrar.

En la PC, todo da la misma imagen, y el detector de choques entre hilos no encontró ninguno nuestro. **Nada de esto corrió en la consola.**

Esta vez **el giro y los recortes se prenden y se apagan solos**. Así cada escena se mide en las cuatro combinaciones en la misma corrida. Un ciclo dura 1200 cuadros del juego, unos 30 s:

| Cuadros del juego | El giro | Los recortes |
|---|---|---|
| 0–299 | apagado | apagados |
| 300–599 | 300 µs | apagados |
| 600–899 | apagado | encendidos |
| 900–1199 | 300 µs | encendidos |

Después vuelve a empezar. No hace falta que te quedes quieto.

La sesión tiene cuatro preguntas:

1. **¿La imagen sigue bien?** Ahora con el hilo encendido siempre, y con el giro y los recortes cambiando.
2. **¿El primer hilo perdió menos en el traspaso?** Se compara con los tramos encendidos de E183, en las mismas escenas.
3. **¿Conviene el giro?** Si baja `render_cpu` sin quitarle cuadros/s a nadie, puede quedar encendido por defecto.
4. **¿Cuánto falta para 2× a 60?** Con todo lo que sirva encendido.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07i-20261207/view/send/dekopon-game.nro`. Empieza por `9761005c…`, lleva `0075`–`0134` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E183. El agente revisa `clk=` en la primera línea de la corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | Lo mismo que en la sesión 9, pero **más tiempo a 2×**. **La aldea, a 3×:** 3 veces el ida y vuelta. Después **el campo**, con el suavizado, girando la cámara ~1 min. Al final, **2× desde el menú** (L3; sin FSR, con el suavizado) y **2 minutos** girando en el campo. **Mirá la imagen todo el tiempo**: triángulos que parpadean, modelos rotos, partículas raras (humo, chispas, polvo), texturas o luces raras, sobre todo si aparecen y desaparecen cada ~8 s. HOME → **Cerrar** | La línea **R1** | ~10 min |
| R2 | **Arranque en frío.** El juego empieza a 2×. Andá **al campo** y girá la cámara ~2 min, con el suavizado. HOME → **Cerrar** | La línea **R2** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

Si el juego se cuelga o se cierra, avisale al agente en el momento: el registro dice qué estaba encendido.

## Las líneas de `nxlink` (desde `artifacts/S7-07i-20261207/view/send/`)

**R1**: la de la sesión 9, sin `MH4N_RECORD_THREAD` (ahora el hilo viene encendido), y con el giro y los recortes alternados.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=60 --env MH4N_GPU_PASSES=120 --env MH4N_CORE_PROBE=120 --env MH4N_RECORD_SPIN_US=alt:300:300 --env MH4N_SINK_CACHE=alt:600 --env MH4N_SINK_PLAN=alt:600
```

**R2**: la misma con `--scale 2` en lugar de `--scale 3`, sin los tres interruptores alternados, y con `--env MH4N_CPU_PATH_PROBE=1`. La sonda cuesta 1–2 ms por cuadro en el campo, así que los números de `render_cpu` y de cuadros/s de R2 no se comparan con los de R1. R2 sirve para otra cosa: dice qué programas corren en la ruta de la CPU del campo, cuánto tarda cada uno y cuánto se repiten. Con eso se decide el bloque siguiente.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual |
| **La línea de arranque `record thread:`** | `on (the default on Horizon; MH4N_RECORD_THREAD=0 turns it off)` | — |
| **Las líneas `record spin: <us> at game frame N`** | Una cada 300 cuadros, 300 y 0 alternados | — |
| **La línea `cpu path output vertices:`** | `cache alternating, plan alternating` | — |
| **La imagen** | Igual en las cuatro combinaciones | Lo que veas vos |
| **`prep` y las texturas**, con el giro y los recortes apagados | Más bajos que con el hilo encendido en E183 | E183, la aldea a 3×: `prep` 2,9 y texturas 2,7 ms; con el hilo apagado, 1,7 y 2,3 |
| **El giro: 300 µs contra apagado** | Menos despertares y menos espera al vaciar la fila (la línea `breakdown record:`); `render_cpu` igual o más bajo, y los cuadros/s iguales o más altos | E183: 12–18 despertares y 0,4–0,55 ms de espera por cuadro |
| **Los recortes: encendidos contra apagados** | `cpu_path_ms` más bajo en el campo a 2×; `cpu_sink_copies` mayor que 0 | E181: la ruta de la CPU, 3,5 ms en el campo a 2× |
| **2× en el campo, con lo que sirva encendido** | `render_cpu` 19–20 ms, ~47–50 cuadros/s | E183: 20,6 ms y 45 cuadros/s. La meta: 16,7 ms |
| **Las líneas `core probe:`** | Con el giro, `mh4n-record` más ocupado, pero sin quitarle tiempo al *renderer* ni al presentador | E183: el hilo nuevo, ~10 % de un núcleo |
| **Las líneas `cpu path:`** (R2) | Por razón y por programa: dibujos, vértices, triángulos y ms por cuadro | En la PC, un solo programa de geometría hace casi todo |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **El giro gana:** `render_cpu` baja y los cuadros/s no bajan en ninguna escena | El bloque siguiente lo deja encendido por defecto en la consola |
| **El giro no gana**, o baja los cuadros/s en alguna escena | Queda apagado |
| **Los recortes bajan `cpu_path_ms`** | Quedan encendidos, como ya están |
| **Los recortes no cambian nada** | Quedan igual: dan la misma imagen. Se anota que no ganan |
| **2× en el campo sigue lejos de 16,7 ms** | El bloque siguiente elige entre tres fuentes: los vaciados de la fila que quedan (3 por cuadro), el envío del cuadro en el segundo hilo (etapa 2 del ADR-008) y la ruta de la CPU. R2 dice cuánto se lleva el programa de geometría del campo |
| **La imagen se rompe** en alguna combinación | Se anota cuándo y qué se vio. La fila del registro dice qué combinación era. Se repite con ese interruptor fijo para aislarlo |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
