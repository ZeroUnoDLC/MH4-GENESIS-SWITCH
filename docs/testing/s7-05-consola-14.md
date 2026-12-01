# S7-05, sesión de consola 14: tres recortes de CPU del hilo del *renderer*

Estado: **hecha el 1 de diciembre ([E126](../EXPERIMENTOS.md)).** Los parches `0072`, `0073` y `0074` (opción A de [`s7-05-cpu-renderer.md`](../research/s7-05-cpu-renderer.md), aprobada el 1 de diciembre) se habían probado sólo en la PC. El resultado está al final, en [Resultado](#resultado).

Una sola pregunta: **¿cuánta CPU del hilo `mh4n-render` devuelven los tres recortes en la aldea a 3×, con la pantalla de abajo a 1×?** Lo que se sabe:

- En la consola, con esa configuración, el hilo del *renderer* gasta **31 ms de CPU por cuadro**, y dos VBlanks son 33,3 ms (E124). La GPU ya tiene margen (18,4 ms). Los tres parches quieren dar margen a la CPU.
- En la PC (lavapipe, ~8× más rápida) el perfil de esa ventana pone las tres cosas en ~11 % del hilo: los mapas de texturas ~3 %, el intérprete de la lista GX ~4 % y las listas de índices ~5 % (la nota de investigación, secciones 4 y 6). Los ahorros que da la nota para la consola, **~0,8–1,1 ms, ~0,5–0,8 ms y ~0,6–0,8 ms, no están medidos allá**: esta sesión es lo que los mide.
- Los tres son **idénticos bit a bit por diseño** y están **encendidos por defecto**. Cada uno tiene un interruptor que lo apaga, para esta A/B.

**Lo que hacen**

| Parche | Qué recorta | Interruptor que lo apaga (`--env`) |
|---|---|---|
| `0072` | Las búsquedas de texturas: una tabla de iteradores delante de los dos `std::map` (`TextureCache` y las imágenes de `native_gpu.cpp`). Los mapas siguen siendo los mismos, con el mismo orden | `MH4N_TEX_LOOKUP_MAP=1` |
| `0073` | El intérprete de la lista de comandos GX: la máscara por tabla, la lista leída por puntero sin copiar los parámetros, una máscara en los booleanos de uniformes, un solo recorrido del programa del *shader* | `MH4N_GX_FAST=0` |
| `0074` | Las listas de índices: una sola pasada que ensancha, busca el mínimo y el máximo y arma la tabla de triángulos del camino *pull*, con cargas de 16 bits que el compilador vectoriza | `MH4N_INDEX_ONE_PASS=0` |

Cada interruptor, cuando **apaga** su recorte, escribe **una línea** al arrancar (ver más abajo). Encendidos, no escriben nada.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05p-20261201/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-05p-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 8 a 13.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**: la corrida es de ritmo, no de traza (si no hay traza, la parte de «2 VBlanks» sale de la línea final de `view:` y de los intervalos).
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.
- **Sin ningún argumento de `--gpu-bottom-1x`**: el valor por defecto de `0071` ya lo enciende.

## La sesión (~16 min)

Dos corridas, **cada una con arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**), en este orden: Q1 y después Q2. Las dos pasan por la misma G2 de las sesiones anteriores.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío.** Pasale al agente la IP que muestra el cargador | — | 3 min |
| Q1 | **Mirá la pantalla** (como siempre), sin tocar nada | La línea de **Q1**: los tres recortes encendidos | ~4 min |
| Q2 | **Arranque en frío otra vez.** Mirá la pantalla | La línea de **Q2**: los tres recortes apagados por sus interruptores | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot*. El agente copia los registros y los borra de la SD | — | 2 min |

Las dos corridas tienen que verse **igual**: los recortes no cambian ni un píxel. **Si ves algo distinto entre Q1 y Q2, anotá cuándo** y decile al agente (es lo que más importa: un cambio visual quiere decir que un recorte no es idéntico).

## La línea de `nxlink` (desde `artifacts/S7-05p-20261201/view/send/`)

La G2 de las sesiones 8 a 13, sin traza y **sin** `--gpu-bottom-1x`. Las dos llevan `--env MH4N_GPU_COUNTERS=60` (los contadores que dan `vtx_us`, `tex_us`, `compose_us`).

**Q1** (los tres recortes encendidos, que es el valor por defecto):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

**Q2** (los tres apagados, cada uno con su `--env`):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEX_LOOKUP_MAP=1 --env MH4N_GX_FAST=0 --env MH4N_INDEX_ONE_PASS=0
```

- **El registro de texto (`nxlink`) debe traer, al arrancar:**
  - **Q1:** `gpu bottom 1x: on (the default on Horizon: the bottom screen is shown at 0.67x)` (de `0071`), y **ninguna** de las tres líneas de abajo;
  - **Q2:** esa misma línea y **las tres**, una por recorte apagado:
    - `texture lookups: MH4N_TEX_LOOKUP_MAP=1, the plain std::maps (no table of iterators in front of them)`;
    - `GX command-list interpreter: MH4N_GX_FAST=0, the loop as it was before 0073`;
    - `index lists: MH4N_INDEX_ONE_PASS=0, read in the two loops of before 0074`.
- **Si en Q2 falta alguna de las tres líneas**, ese recorte no se apagó y la comparación no sirve para él: el agente mira el `args:` y las líneas `mh4n-switch: env ...` del registro antes de seguir.
- **`tools/s7_console_summary.sh`** muestra `bottom-1x=on` en las dos, y `env` con las variables de cada una.

## Qué comparar (Q1 contra Q2)

Desde el cuadro 2400 (`tools/s7_console_summary.sh --from 2400 <registro>`), como en E124:

| Qué | Dónde sale | Qué quiere decir |
|---|---|---|
| **`render_cpu`**, p50 y p95 | La CPU del hilo `mh4n-render` en las líneas `view:` | Lo principal. El objetivo de la serie: bajar de los 31 ms de E124 |
| **`vtx_us`** | `counters sum:` (ms por cuadro del juego) | Dónde se nota `0074` (la lista de índices) y `0073` (los uniformes y el programa) |
| **`tex_us`** | `counters sum:` | Dónde se nota `0072` (las búsquedas de texturas) |
| **`compose_us`** | `counters sum:` | Control: no debería moverse (el *driver*, NXVK, no se toca) |
| **Cuadros/s** y su **p5** | La línea final de `view:` y la de cada segundo | Si la CPU que se ahorra se vuelve ritmo. El p5 es el ritmo de los peores segundos |
| **La parte de cuadros de 2 VBlanks** | Sin traza: los intervalos de las líneas `view:`; con traza (`MH4N_PACING_TRACE`), `tools/pacing_report.py` | La meta es 2 VBlanks (33,3 ms) en cada cuadro del juego |
| **`draw_us`** y **GPU por cuadro** | `counters sum:`, `view:` | Control: la GPU no cambia (~18 ms) |

- **Una corrida de cada una.** El ruido de una corrida a otra (arranque en frío, caché de *pipelines*, el hilo del juego y el audio en los mismos núcleos) **no está medido en la consola**: con una sola corrida de cada una, una diferencia chica no dice nada. Si la diferencia entre Q1 y Q2 es de pocas décimas de milisegundo, el agente repite Q1 (y Q2) antes de afirmar que los recortes sirven.
- **Lo que la PC ya dijo:** la dirección (menos CPU con los tres encendidos) y que los píxeles son idénticos. Lo que sólo esta sesión puede decir es **cuántos ms** son en el Cortex-A57, con otro compilador (devkitA64) y NXVK de *driver*.
- **Sin los contadores la CPU baja ~0,8 ms** (E110: son las lecturas del reloj). Las dos corridas llevan los contadores, así que se comparan entre sí; el valor «de producción» (sin contadores) es ese valor menos ~0,8 ms.

## Qué confirma

| Qué | Q1 (recortes encendidos) | Q2 (apagados) | Qué quiere decir |
|---|---|---|---|
| **Las líneas del registro** | ninguna de las tres | las tres | Los interruptores andan |
| **La imagen** | igual que Q2 | igual que Q1 | Los recortes no cambian píxeles (en la PC: 0 píxeles distintos) |
| **`render_cpu` p50** | menor que Q2 | ~31 ms (E124) | Lo que devuelven los tres. La nota estima ~1,9–2,7 ms en total (sin medir) |
| **`vtx_us`, `tex_us`** | menores que Q2 | los de E124 (~8,0 y ~2,3 ms) | Cuál de los tres es la que más rinde |
| **`compose_us`, GPU** | igual que Q2 | igual | El control: no se tocó |
| **Cuadros/s y su p5** | igual o más que Q2 | ~29,5 (E124) | Si la CPU se vuelve ritmo |

- **Confirma el parche:** Q1 gasta menos CPU que Q2 en `render_cpu` por más que el ruido, sin cambiar la imagen. Se anota cuánto, y cuál de las tres secciones (`vtx_us`, `tex_us`) lo explica.
- **Si Q1 no baja**, el agente mira por sección: si `tex_us` y `vtx_us` bajan y `render_cpu` no, el ahorro está en la parte que la nota no vio (hay esperas dentro de los tramos: son de reloj, no de CPU, E109). Se anota igual: es lo que dice la consola.
- **Lo que no se sabe todavía:** cuánto rinde cada uno por separado en la consola (esta sesión los mide juntos: encendidos contra apagados). Si hiciera falta, una corrida con un solo interruptor (por ejemplo, sólo `--env MH4N_GX_FAST=0`) la dice. Queda para después, si hay diferencia y hay que saber de quién es.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con las líneas de contadores de Q1 y Q2 y las de arranque de cada registro.

## Resultado

Se hicieron cuatro corridas en orden ABBA: Q1 y Q2 como dice la guía, y después la repetición, Q2b y Q1b, porque la diferencia era de menos de 1 ms. Cada una tuvo su arranque en frío. Los interruptores andan: Q2 y Q2b traen las tres líneas, y Q1 y Q1b ninguna.

| Desde el cuadro 2400 | Q1 | Q1b | Q2 | Q2b | Encendidos − apagados |
|---|---|---|---|---|---|
| `render_cpu`, media de cada segundo | 30,36 | 30,42 | 31,14 | 31,34 | **−0,85 ms** |
| `render_cpu` p50 / p95 | 30,4 / 31,2 | 30,4 / 31,3 | 31,3 / 31,7 | 31,4 / 32,3 | −0,95 / −0,75 |
| `tex_us` | 1,99 | 1,99 | 2,35 | 2,38 | −0,37 (−16 %) |
| `decode_us` | 0,57 | 0,56 | 0,68 | 0,70 | −0,12 |
| `vtx_us` | 8,40 | 8,44 | 8,16 | 8,23 | **+0,22** |
| `compose_us` / GPU p50 | 6,68 / 18,4 | 6,66 / 18,3 | 6,63 / 18,4 | 6,66 / 18,4 | ≈ 0 |
| Cuadros/s | 29,9 | 29,6 | 29,2 | 30,0 | ≈ 0 |

- **Confirma el parche, con menos de lo estimado:** ~0,85 ms de CPU por cuadro, contra los 1,9–2,7 ms que estimaba la nota. Las texturas (`0072`) explican ~0,5 ms.
- **`vtx_us` sube 0,22 ms con los recortes**, en las dos parejas. Falta saber si es `0073` o `0074`: lo dice una corrida con un solo interruptor.
- **El ritmo y la imagen no cambian.** El director no vio nada raro. La impresión de que Q1 iba más rápido no se sostiene, porque Q2b, apagada, dio 30,0 cuadros/s.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas (E104). Los registros se copian a `artifacts/S7-05p-20261201/consola-14/` (privado) y se borran de la SD.
