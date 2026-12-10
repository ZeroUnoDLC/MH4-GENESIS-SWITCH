# S7-07, sesión de consola 13: ¿el candado de la memoria frena al *renderer*?

Estado: **hecha** (9 de diciembre; [E191](../EXPERIMENTOS.md)). **La imagen, bien.** **Sin el recorrido del montículo (`cheap`), 2× en el campo sube de 58,4 a 59,6 cuadros/s** sin sondas; a 3× no cambia nada. Los recortes no se notan. Un recorrido del montículo tarda ~14 ms en la consola. **R2:** el *renderer* toma el candado de la memoria ~2360 veces por cuadro y lo espera ~1,2 ms. La otra mitad de su bloqueo son nuestros candados, `ComposeDraw` primero. Guía del 9 de diciembre para la única sesión del decimotercer bloque de S7-07 ([E190](../EXPERIMENTOS.md)).

En la [sesión 12](s7-07-consola-12.md) ([E189](../EXPERIMENTOS.md)), sin ninguna sonda, 2× en el campo llegó a **58 cuadros/s**. Para 60 faltan ~2,6 ms por cuadro en que el *renderer* no trabaja: está **bloqueado**, casi siempre dentro de `mutexLock`.

La sospecha es **el candado único de la memoria** de newlib. Lo toman todos los `malloc` y `free` del proceso, y también `mallinfo`, que lo retiene mientras recorre el montículo entero. Hasta ahora, `mallinfo` corría una vez por segundo para la línea `view:` y cada 120 cuadros en el propio *renderer*.

El decimotercer bloque trae:

- **`MH4N_HEAP_INFO`:** la memoria libre se calcula sin recorrer el montículo (`cheap`, por defecto). Sólo se recorre cada 30 s, en el hilo de las estadísticas. `walk` vuelve a lo de antes.
- **Recortes de memoria en el *renderer*** (`MH4N_ALLOC_CUTS`, encendidos): en la PC sacan ~9 % de los `new` por cuadro.
- **La sonda de `MH4N_GPU_COUNTERS`, más barata:** en la PC el paso `counters` baja un 31 %. Igual se sigue midiendo sin ninguna sonda.
- **Sondas nuevas, para R2:**
  - `MH4N_HEAP_LOCK_PROBE`: cuánto espera cada hilo por el candado de la memoria;
  - `MH4N_ALLOC_PROBE`: cuántos `new` hace cada hilo por cuadro;
  - el muestreador, ahora con la base bien puesta y con **cadenas de llamadas**: dice quién llamó a `mutexLock`.

**No hay una estimación de cuadros/s.** La PC no puede medir el recorrido del montículo: allí no usa `mallinfo`. Si el candado era el recorrido, 2× en el campo puede llegar a 60. Si no, R2 dice qué candado es.

La sesión tiene cuatro preguntas:

1. **¿La imagen sigue bien con los recortes?**
2. **¿Sacar el recorrido del montículo sube los cuadros/s?** A 2× en el campo, dentro de R1: `walk` contra `cheap`.
3. **¿Los recortes de memoria suman algo?** Dentro de R1: apagados contra encendidos.
4. **¿Quién espera el candado y por qué?** Lo dicen R2, la sonda del candado y las cadenas del muestreador. Eso decide el bloque siguiente.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07l-20261209/view/send/dekopon-game.nro`. Empieza por `9b9f40d2…`, lleva `0075`–`0156` sin `0111`, y es privado. Su ELF (`c8c37895…`) está en `view/`, y hace falta para leer el muestreador.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E189. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido.** Mirá la imagen todo el tiempo: triángulos que parpadean, modelos rotos, partículas raras (humo, chispas, polvo), texturas o luces raras. HOME → **Cerrar** | La línea **R1** | ~8 min |
| — | Esperá a que el agente lea R1 (un par de minutos) | La línea **R2**, con lo que haya ganado en R1 | 2 min |
| R2 | **Arranque en frío.** Al campo, a 2×: **2 minutos** girando la cámara en el mismo lugar que en R1. HOME → **Cerrar** | — | ~4 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido de R1:**

1. **La aldea, a 3×:** 1 ida y vuelta.
2. **El campo, a 3×** con el suavizado: ~1 min girando la cámara.
3. **El campo, a 2×** desde el menú (L3; sin FSR, con el suavizado): **2 minutos** girando la cámara, parado en el mismo lugar que en la sesión 12.

En R1 no tenés que tocar nada más: los modos cambian solos. Los recortes cambian cada 300 cuadros del juego (~5 s a 2×) y el modo de la memoria cada 600. Así salen las cuatro combinaciones en tramos de 300 cuadros:

- `walk`, recortes apagados;
- `walk`, recortes encendidos;
- `cheap`, recortes apagados;
- `cheap`, recortes encendidos.

R1 va **sin ninguna sonda**, porque cada sonda le cuesta tiempo al *renderer* (E189). Los cuadros/s salen de las líneas `view:`.

Si una corrida se cuelga o se cierra, avisale al agente en el momento. Si con R2 andando el juego se traba, cerralo: el muestreador frena al hilo un instante en cada muestra.

## Las líneas de `nxlink` (desde `artifacts/S7-07l-20261209/view/send/`)

**R1:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_HEAP_INFO=alt:600 --env MH4N_ALLOC_CUTS=alt:300
```

**R2:** la base de R1, a 2× (`--scale 2`) y sin los `alt:`, con `--env MH4N_SAMPLER=1000 --env MH4N_SAMPLER_THREADS=render,pica --env MH4N_HEAP_LOCK_PROBE=1 --env MH4N_ALLOC_PROBE=1 --env MH4N_CPU_BREAKDOWN=60`. Lleva el modo de la memoria y los recortes que ganen en R1; si no gana ninguno, los valores por defecto (`cheap` y recortes encendidos). **Sin `MH4N_GPU_COUNTERS`.**

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en las dos |
| **`pica front:`** | `on (default)` en las dos | Si dice `off`, la corrida no sirve |
| **`heap info: walk\|cheap at game frame`** (R1) | Un cambio cada 600 cuadros | — |
| **`alloc cuts: on\|off at game frame`** (R1) | Un cambio cada 300 cuadros | — |
| **`heap info: mode=… walks= avg_ms= max_ms= threads=`** | Cuánto tarda un recorrido en la consola y desde qué hilo. Con `cheap`, ~1 recorrido cada 30 s; en `mh4n-render`, sólo al cargar y al cambiar la escala | La PC no lo puede medir |
| **La imagen** | Bien en todos los tramos | Lo que veas vos |
| **Los cuadros/s a 2× en el campo** (R1), por combinación | Con `cheap`, más que con `walk` si el recorrido era el freno | E189: 58,0 sin sondas. La meta: 60 |
| **Los cuadros/s a 3×** (R1) | Iguales en las cuatro combinaciones | E189: la aldea 39,3; el campo con suavizado 31,1 |
| **`free … MiB`** en las líneas `view:` | Parecido en `walk` y en `cheap` | `cheap` es una estimación: puede errar por lo que se pidió o se soltó desde el último recorrido |
| **`sampler: module base=… agree=yes`** (R2) | `agree=yes`: la base sale bien | Si dice `no`, el agente lee con la base de la línea |
| **`heap lock: thread=…`** (R2) | Por hilo: `waits/f`, `wait_ms/f` y `max_ms`. Si el *renderer* espera ~2,6 ms por cuadro, el candado es éste | E189: ~2,6 ms por cuadro bloqueado |
| **`alloc: thread=…`** (R2) | Los `new` por cuadro del *renderer* y del frente en la consola | En la PC, 100–300 por cuadro en el *renderer* |
| **Las cadenas del muestreador** (R2) | Quién llama a `mutexLock` desde el *renderer* | — |

Las cuentas de R1 se hacen sólo con los tramos de 300 cuadros que no tienen un cambio de escena adentro.

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **`cheap` sube los cuadros/s a 2× en el campo** y en R2 la espera del candado es chica | Era el recorrido. `cheap` queda por defecto, como ya está |
| **`cheap` no cambia nada, pero en R2 el *renderer* espera mucho el candado** | La espera viene de los `malloc` y `free` de otros hilos. `heap lock:` dice de cuáles, y el bloque siguiente les saca memoria dinámica o les da un depósito propio |
| **`cheap` no cambia nada y la espera del candado es chica** | El candado no es éste. Las cadenas del muestreador dicen qué otro `mutexLock` es |
| **Los recortes suben los cuadros/s** | Quedan encendidos, como ya están |
| **La imagen se rompe en los tramos con recortes** | Se anota cuándo y qué se vio. `MH4N_ALLOC_CUTS=0` por defecto hasta aislarlo |
| **`free … MiB` se va muy lejos con `cheap`** | La estimación no sirve en la consola: se recorre más seguido, siempre fuera del *renderer* |
| **El muestreador traba el juego o sus pausas son largas** | Se repite con menos frecuencia (`MH4N_SAMPLER=250`) en otra sesión |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md). El muestreador se lee después, en la PC: `aarch64-none-elf-nm -C -n --defined-only` sobre el ELF, y `python -I tools/s7_sampler_report.py <registro> --nm <símbolos> --base auto --elf <ELF> --thread mh4n-render --callers mutexLock`.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, los símbolos del ELF y los informes del muestreador se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
