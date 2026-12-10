# S7-07, sesión de consola 14: ¿un depósito propio de memoria lleva 2× a 60?

Estado: **hecha** (9 de diciembre; [E193](../EXPERIMENTOS.md)). **La imagen, bien.** Sólo hizo falta R1. **2× en el campo va a 60:** el juego hace 59,83 cuadros por segundo, el ritmo de la pantalla, con el depósito y sin él, sin perder ningún cuadro. El depósito baja `render_cpu` ~0,7 ms a 2× y ~1,2 ms a 3×, y usa ~1 MB de sus 8 MiB. El recorrido de cada 30 s ya no está. **El criterio de abajo estaba mal planteado:** con una pantalla de 59,83 Hz, la mediana de las líneas `view:` queda en ~59,6 aunque no se pierda ningún cuadro. 60 se lee con los cuadros del juego contra el tiempo. Guía del 9 de diciembre para la única sesión del decimocuarto bloque de S7-07 ([E192](../EXPERIMENTOS.md)).

En la [sesión 13](s7-07-consola-13.md) ([E191](../EXPERIMENTOS.md)), sin el recorrido del montículo, 2× en el campo llegó a **59,6 cuadros/s** sin sondas. Lo que falta para 60 es **el candado único de la memoria** de newlib. El *renderer* lo toma ~2360 veces por cuadro y pierde ~1,2 ms esperándolo, porque compite con `mh4n-main`, que lo toma ~1050 veces.

¿Por qué tantas? En la consola, cada `new` de 32 bytes o más toma el candado de 2 a 4 veces (`malloc` pasa por `_memalign_r`), y cada `delete`, una.

El decimocuarto bloque trae:

- **Un depósito propio de memoria para el *renderer*** (`MH4N_ALLOC_POOL`, encendido por defecto en `render`). Los pedidos de hasta 1024 bytes, que en la PC son el 98,6 %, salen de una reserva de 8 MiB del propio hilo, sin candado. Lo más grande sigue yendo a newlib.
- **Sin el recorrido de cada 30 s:** con `cheap` sólo se recorre al cargar, al cambiar la escala y con el aviso de poca memoria. Se va el tirón de ~15 ms cada 30 s.
- **El desglose más liviano** (`MH4N_CPU_BREAKDOWN`): en la PC, su paso `counters` cuesta la mitad.

**No hay una estimación de cuadros/s.** La PC no tiene el candado de newlib: no puede medir lo que gana el depósito. Si el candado era lo que faltaba, 2× en el campo llega a 60.

La sesión tiene tres preguntas:

1. **¿La imagen sigue bien con el depósito?**
2. **¿El depósito lleva 2× en el campo a 60?** Dentro de R1: apagado contra encendido, sin sondas.
3. **Si no llega:** ¿ayuda un depósito también para `mh4n-main` (R2)? ¿Y qué sigue esperando el *renderer* (R3)?

## Qué hay que tener

- **El NRO**, `artifacts/S7-07m-20261209/view/send/dekopon-game.nro`. Empieza por `8fed09f9…`, lleva `0075`–`0160` sin `0111`, y es privado. Su ELF (`7167e121…`) está en `view/`, y hace falta para leer el muestreador.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E191. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~12 min; ~22 si hacen falta R2 y R3)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El depósito.** Mirá la imagen todo el tiempo: triángulos que parpadean, modelos rotos, partículas raras (humo, chispas, polvo), texturas o luces raras. HOME → **Cerrar** | La línea **R1** | ~7 min |
| — | Esperá a que el agente lea R1 (un par de minutos). Si con el depósito 2× ya llega a 60, la sesión termina acá | — | 2 min |
| R2 | **Sólo si el agente la pide.** **Arranque en frío.** Al campo, a 2×: **2 minutos** girando la cámara en el mismo lugar que en R1. HOME → **Cerrar** | La línea **R2** | ~5 min |
| R3 | **Sólo si el agente la pide.** Igual que R2 | La línea **R3** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido de R1:**

1. **La aldea, a 3×:** 1 ida y vuelta.
2. **El campo, a 2×** desde el menú (L3; sin FSR, con el suavizado): **3 minutos** girando la cámara, parado en el mismo lugar que en las sesiones 12 y 13.

En R1 no tenés que tocar nada más: el depósito se apaga y se prende solo cada 300 cuadros del juego (~5 s a 2×). R1 va **sin ninguna sonda**, y los cuadros/s salen de las líneas `view:`.

**Cuándo siguen R2 y R3** (lo decide el agente al leer cada corrida):

- Si con el depósito 2× en el campo da una mediana de 60 y el peor 10 % no baja de 59,5, no hay R2 ni R3.
- Si no llega, **R2**, también sin sondas: el depósito se apaga y se prende en `render` y `main` juntos. Se compara con R1 por el tramo apagado de cada corrida.
- Si R2 tampoco llega, **R3**, con el depósito fijo y las mismas sondas que la R2 de la sesión 13: cuántas veces toma ahora el candado el *renderer* y qué sigue esperando.

Si una corrida se cuelga o se cierra, avisale al agente en el momento. Si con R3 andando el juego se traba, cerralo: el muestreador frena al hilo un instante en cada muestra.

## Las líneas de `nxlink` (desde `artifacts/S7-07m-20261209/view/send/`)

**R1:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_ALLOC_POOL=alt:300
```

**R2:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_ALLOC_POOL=alt:300:render,main
```

**R3,** con el depósito por defecto (`render`). Si en R2 ganó `render,main`, el agente le suma `--env MH4N_ALLOC_POOL=render,main`. **Sin `MH4N_GPU_COUNTERS`.**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_SAMPLER=1000 --env MH4N_SAMPLER_THREADS=render,pica --env MH4N_HEAP_LOCK_PROBE=1 --env MH4N_ALLOC_PROBE=1 --env MH4N_CPU_BREAKDOWN=60
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en todas |
| **`pica front:`** | `on (default)` | Si dice `off`, la corrida no sirve |
| **`alloc pool: off\|on (render) at game frame`** (R1) | Un cambio cada 300 cuadros | — |
| **`alloc pool: thread=mh4n-render on served/f= fallback/f= … live_kb= reserved_kb=`** | `served/f` cerca de los `new` por cuadro; `fallback/f` en 0; `live_kb` muy por debajo de 8192 | E191: ~863 `new` por cuadro. En la PC: ~783 atendidos, 0 a newlib, ~3180 KB |
| **`heap info: mode=cheap walks=`** | `walks=0` después de la carga: ya no hay recorrido cada 30 s | E191: uno cada 30 s, de 14–16 ms |
| **La imagen** | Bien con el depósito apagado y encendido | Lo que veas vos |
| **Los cuadros/s a 2× en el campo** (R1), encendido contra apagado | Más con el depósito. La meta: 60 | E191: 59,6 sin sondas |
| **Los cuadros/s a 3× en la aldea** (R1) | Iguales: a 3× manda la GPU | E191: 39,2–39,8 |
| **`free … MiB`** en las líneas `view:` | Parecido a la sesión 13: la reserva es de 8 MiB | E191: ~2008 MiB |
| **`heap lock: thread=mh4n-render`** (R3) | Muchas menos tomas y mucha menos espera | E191: ~2360 tomas y 1,16 ms por cuadro |
| **`alloc: thread=mh4n-render`** (R3) | Los mismos `new` por cuadro: la sonda cuenta antes del depósito | E191: ~863 |
| **El paso `counters` del desglose** (R3) | Mucho menos | E191: 1,27 ms por cuadro |

Las cuentas de R1 y R2 se hacen sólo con los tramos de 300 cuadros que no tienen un cambio de escena adentro.

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **Con el depósito, 2× en el campo llega a 60** | El candado era lo que faltaba. El depósito queda encendido, como ya está. Con 3× ya a 30, S7-07 cumple sus dos metas |
| **Sube, pero no llega a 60** | R2: el depósito también para `mh4n-main`. Si con eso llega, el valor por defecto pasa a `render,main` |
| **No llega ni con R2** | R3 dice cuántas veces toma ahora el candado el *renderer* y qué otro candado espera (en E191, `ComposeDraw` venía segundo). Eso decide el bloque siguiente |
| **`fallback/f` lejos de 0** | La reserva queda chica en la consola: se agranda |
| **La imagen se rompe con el depósito** | Se anota cuándo y qué se vio. `MH4N_ALLOC_POOL=0` por defecto hasta aislarlo |
| **`walks=` sube cada 30 s** | Algo sigue recorriendo el montículo: la línea dice desde qué hilo |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md). El muestreador se lee después, en la PC: `aarch64-none-elf-nm -C -n --defined-only` sobre el ELF, y `python -I tools/s7_sampler_report.py <registro> --nm <símbolos> --base auto --elf <ELF> --thread mh4n-render --callers mutexLock`.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, los símbolos del ELF y los informes del muestreador se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
