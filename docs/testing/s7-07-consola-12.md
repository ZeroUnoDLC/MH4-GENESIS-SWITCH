# S7-07, sesión de consola 12: ¿se va la espera del frente?

Estado: **hecha** (9 de diciembre; [E189](../EXPERIMENTOS.md)). **La imagen, bien.** **Las tandas sacan la espera:** a 2× en el campo, de 51,8 a 55,5 cuadros/s con las sondas. Mover los hilos suma 0,9 en esa escena y nada en las otras. **Sin sondas, 2× va a 58 cuadros/s:** se agregó una corrida sin ninguna sonda, porque `MH4N_GPU_COUNTERS` le costaba ~1,8 ms por cuadro al *renderer*. El muestreador pasó a R3. Lo que falta para 60 son ~2,6 ms por cuadro en que el *renderer* está bloqueado en un candado. Guía del 8 de diciembre para la única sesión del duodécimo bloque de S7-07 ([E188](../EXPERIMENTOS.md)).

En la [sesión 11](s7-07-consola-11.md) ([E187](../EXPERIMENTOS.md)), con el frente de PICA y los recortes, 2× en el campo llegó a ~50 cuadros/s. El *renderer* tarda ~20,2 ms por cuadro, y **~3,4 de esos ms son espera al frente**. Esa espera es casi todo lo que falta para 60.

La revisión de esos registros dice **por qué** espera. No le falta procesador: mientras lee una lista, el frente gasta en CPU lo mismo que en reloj (7,22 ms por cuadro las dos cosas). Lo que pasa es que entrega el resultado de una lista **entera** de golpe, al final. El *renderer* no puede empezar el dibujo 1 hasta que el frente termina el dibujo ~416.

El duodécimo bloque trae:

- **El frente, encendido por defecto** en la consola. Ya no hace falta `MH4N_PICA_AHEAD=1`.
- **Las entregas en tandas** de 32 dibujos (`MH4N_PICA_CHUNK`). El *renderer* puede repetir la primera tanda mientras el frente lee la segunda.
- **Mover los hilos** (`MH4N_PICA_PLACE=both`): el frente con un punto más de prioridad (58) y en el núcleo 1, y el *renderer* en el núcleo 0. Es un experimento.
- **Sondas nuevas:**
  - la espera del *renderer*, repartida en sus partes (`front wait:`);
  - los pasos de la transferencia y del VBlank (`breakdown transfer:` y `breakdown vblank:`), que en E187 costaban ~1,6 ms cada uno;
  - **un muestreador**, que dice en qué funciones se le va el tiempo a cada hilo.

Se espera que 2× en el campo baje de ~20,2 a **~17,5 ms, unos 55–57 cuadros/s**. Es una estimación: en la PC el *renderer* esperaba sólo 0,7 ms y la tanda los bajó a 0,2. **60 no está asegurado.**

La sesión tiene cuatro preguntas:

1. **¿La imagen sigue bien con las tandas?**
2. **¿Las tandas sacan la espera?** A 2× en el campo, dentro de la misma corrida: lista entera contra tandas de 32.
3. **¿Mover los hilos suma algo?**
4. **¿Dónde se va el tiempo del *renderer* y del frente?** Lo dice el muestreador en R2, y decide el bloque siguiente.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07k-20261208/view/send/dekopon-game.nro`. Empieza por `741e260c…`, lleva `0075`–`0150` sin `0111`, y es privado. Su ELF (`55b250fa…`) está en `view/`, y hace falta para leer el muestreador.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E187. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido.** Mirá la imagen todo el tiempo: triángulos que parpadean, modelos rotos, partículas raras (humo, chispas, polvo), texturas o luces raras. HOME → **Cerrar** | La línea **R1** | ~9 min |
| — | Esperá a que el agente lea R1 (un par de minutos) | La línea **R2**, con lo que haya ganado en R1 | 2 min |
| R2 | **Arranque en frío.** Al campo, a 2×: **2 minutos** girando la cámara en el mismo lugar que en R1. HOME → **Cerrar** | — | ~4 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido de R1:**

1. **La aldea, a 3×:** 2 veces el ida y vuelta.
2. **El campo, a 3×** con el suavizado: ~1 min girando la cámara.
3. **El campo, a 2×** desde el menú (L3; sin FSR, con el suavizado): **2 minutos** girando la cámara, parado en el mismo lugar que en la sesión 11.
4. **El mismo lugar, a 2× con FSR** (L3): 1 minuto.

En R1 no tenés que tocar nada más: las tandas y los hilos cambian solos. Las tandas cambian cada 300 cuadros del juego (~6 s a 2×) y los hilos cada 600. Así salen las cuatro combinaciones en tramos de 300 cuadros:

- lista entera, hilos como siempre;
- tandas, hilos como siempre;
- lista entera, hilos movidos;
- tandas, hilos movidos.

Si una corrida se cuelga o se cierra, avisale al agente en el momento. Si con R2 andando el juego se traba, cerralo: el muestreador frena al hilo un instante en cada muestra.

## Las líneas de `nxlink` (desde `artifacts/S7-07k-20261208/view/send/`)

**R1:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=60 --env MH4N_GPU_PASSES=120 --env MH4N_CORE_PROBE=120 --env MH4N_PICA_CHUNK=alt:300:32 --env MH4N_PICA_PLACE=alt:600:both
```

**R2:** la base de R1, a 2× (`--scale 2`), **sin** `MH4N_GPU_COUNTERS` y sin los `alt:`, con `--env MH4N_SAMPLER=1000 --env MH4N_SAMPLER_THREADS=render,pica`. Lleva el tamaño de tanda que gane en R1 y `MH4N_PICA_PLACE=both` si mover los hilos ganó. Sin los contadores, el paso `counters` de la línea `breakdown vblank:` mide casi nada, así que lo que queda en esa línea es el trabajo propio del VBlank y no el de la sonda.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en las dos |
| **`pica front:`** | `on (default)` en las dos | Si dice `off`, la corrida no sirve |
| **`pica chunk:`** (R1) | `whole` y `32`, una cada 300 cuadros | — |
| **`pica place:`** (R1) | `both`: el frente con `priority 58 set, core mask 0x2 (ideal 1) set` y el *renderer* con `priority 59 set, core mask 0x1 (ideal 0) set`; `off` les devuelve 59 y `0x3` | Un `NOT set` quiere decir que Horizon no lo dejó: ese tramo no cuenta |
| **La imagen** | Bien en todos los tramos | Lo que veas vos |
| **`take_wait_ms/f`** en la línea `front:`, 2× en el campo | Con tandas, bien por debajo de los ~3,4 ms de E187 | Entera contra tandas, dentro de R1 |
| **El tiempo del *renderer* y los cuadros/s** a 2× en el campo | Con tandas, de ~20,2 a ~17,5 ms y 55–57 cuadros/s | E187: 20,18 ms, 49,8 cuadros/s. La meta: 16,7 ms |
| **`front wait:`** | Casi todo en `working`. Si `wake_ms/f` sale grande, el frente tarda en despertarse, y ahí sí importa dónde está | En la PC, `wake` fue 0,005–0,12 ms por cuadro |
| **`breakdown transfer:`** y **`breakdown vblank:`** | Dónde se van los ~1,6 ms de cada uno | En la PC, el 87 % del VBlank es `counters`, el costo de la sonda misma |
| **`core probe:`** | `cores=n/a`: Horizon no reparte el tiempo de un hilo por núcleo (E188) | — |
| **`outcome_peak_kb`** en la línea `front:` | Más chico con tandas | En la PC, 12,3 MB → 6,9 MB |
| **Las líneas `sampler:` de R2** | `module base=…`, `thread mh4n-sampler priority 44 set`; `pause_us` en decenas de µs y `paused_fail` cerca de 0 | Si la pausa pasa de ~100 µs o hay muchos fallos, se baja la frecuencia |

Las cuentas de R1 se hacen sólo con los tramos de 300 cuadros que no tienen un cambio de escena adentro.

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **Con tandas, la espera baja y los cuadros/s suben** a 2× en el campo, sin perder en ninguna escena | Las tandas de 32 quedan encendidas, como ya están. El bloque siguiente ataca lo que diga el muestreador: un ADR nuevo, por escribir, para que el frente le prepare más cosas al *renderer* |
| **La espera baja, pero los cuadros/s no suben** | El frente pasa a ser el camino crítico: hay que sacarle trabajo. Decide el muestreador |
| **La espera no baja** | Mirar `front wait:`: si es `wake`, el problema es el despertar (mover los hilos); si es `working`, una tanda tarda lo mismo que la lista |
| **Mover los hilos sube los cuadros/s** | El bloque siguiente lo deja por defecto |
| **No suma, o dice `NOT set`** | Queda apagado |
| **La imagen se rompe en los tramos con tandas** | Se anota cuándo y qué se vio. `MH4N_PICA_CHUNK=0` por defecto hasta aislarlo |
| **El muestreador traba el juego o sus pausas son largas** | Se repite con menos frecuencia (`MH4N_SAMPLER=250`) en otra sesión |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md). El muestreador se lee después, en la PC: `aarch64-none-elf-nm -C -n --defined-only` sobre el ELF, y `python -I tools/s7_sampler_report.py <registro> --nm <símbolos> --thread mh4n-render` (y `mh4n-pica`).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, los símbolos del ELF y los informes del muestreador se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
