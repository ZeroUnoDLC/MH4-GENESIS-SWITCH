# S7-05, sesión de consola 13: la pantalla de abajo a 1× por defecto

Estado: **hecha el 1 de diciembre ([E124](../EXPERIMENTOS.md)):** sin argumentos, el NRO pone la pantalla de abajo a 1× y la aldea a 3× va a 29,4 cuadros/s.

Una sola pregunta: **sin ningún argumento de `--gpu-bottom-1x`, ¿el NRO decide solo dibujar la pantalla de abajo a 1× y la aldea a 3× va a ~29,5 cuadros/s, como N1 y N1b?** Lo que se sabe:

- En la aldea a 3× la pantalla de abajo a 1× subió el juego de 23,0 a 29,1 y 29,6 cuadros/s, y la GPU bajó de 28,1 a 18,4 ms por cuadro (E122). El director miró la pantalla de abajo y la vio bien.
- En la disposición del director («large», `0053` y `0054`) la pantalla de abajo se ve a **0,67×** de lo que mide en la 3DS: sus píxeles por encima de 1× no se ven nunca.
- El híbrido hizo lo mismo por defecto desde 3× (E75).

**Lo que hace el parche `0071`.** En Horizon, si no se da `--gpu-bottom-1x`, la opción queda **encendida** cuando la pantalla de abajo se muestra a **1× o menos** de su tamaño en la 3DS (320×240, en las dos direcciones) **y** la escala interna llegó a `--gpu-bottom-1x-from` (3 por defecto). Así el 1× nunca muestra una imagen más blanda que la que el panel ya muestra. Con la disposición por defecto (`large`) la pantalla de abajo sale a 0,67× y la opción queda encendida. En las otras disposiciones:

| `--layout` (opciones por defecto) | Pantalla de abajo | `--gpu-bottom-1x` por defecto, a 3× |
|---|---|---|
| `large` (la del director) | 0,67× | **encendida** |
| `overlay` | 0,67× | **encendida** |
| `stacked` | 1,50× | apagada |
| `side` | 1,78× | apagada |
| `single` | no se muestra | apagada (su turno ya se deja fuera, como con la pantalla oculta) |

Un `--gpu-bottom-1x on` o `off` explícito **gana siempre**, en cualquier disposición. En la PC (todo lo que no es Horizon) sigue apagada.

**Es una prueba de rendimiento y de que el NRO decide bien por sí mismo.** La imagen ya la miró el director en N1; aquí sólo se confirma que es la misma.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05n-20261201/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-05n-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 8 a 12.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**: la corrida es de ritmo, no de traza.
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.

## La sesión (~8 min)

Una sola corrida, **con arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**).

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío.** Pasale al agente la IP que muestra el cargador | — | 3 min |
| N3 | **Mirá la pantalla de abajo**, como en N1 | La línea de **N3**, **sin** `--gpu-bottom-1x` | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot*. El agente copia el registro y lo borra de la SD | — | 1 min |

## Qué mirar en la pantalla de abajo (N3)

Lo mismo que en N1: el mapa entero y en su lugar, los iconos de la lista y de la barra, el texto legible (un poco más blando que a 3× es lo esperado), que no parpadee, que no se vea nunca la pantalla de arriba en chiquito ahí abajo, y que la de arriba se vea como siempre. **Si ves algo distinto de N1, anotá cuándo** y decile al agente.

## La línea de `nxlink` (desde `artifacts/S7-05n-20261201/view/send/`)

La G2 de las sesiones 8 a 12, sin traza y **sin** `--gpu-bottom-1x`:

**N3**:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

- **El registro de texto (`nxlink`) de N3 debe traer, al arrancar, esta línea** (la que dice qué valor se usó y por qué):
  - `gpu bottom 1x: on (the default on Horizon: the bottom screen is shown at 0.67x)`;
  - después, la de siempre de la opción encendida: `--gpu-bottom-1x on, from 3x: the touch screen's turn is drawn at 1x (the internal scale has reached it)`;
  - al empezar el turno de abajo: `the touch screen's draws into <dirección> go to its own 1x image (--gpu-bottom-1x)`.
- **Si la línea dice `off (...)`** el parche no aplicó la regla como se esperaba: el agente mira el motivo que trae la línea (la escala interna, el tamaño de la pantalla de abajo que dijo la disposición, que no hubiera `--display`) antes de seguir. No hace falta repetir la corrida con la opción.
- **En los contadores** (`MH4N_GPU_COUNTERS=60`), como en N1: `touch1x_draws` y `touch1x_pictures` mayores que 0 en cada cuadro del juego, `touch1x_self_sampled` ~1 por cuadro, `touch1x_loads` ~0, y `writebacks` sin subir.
- **`tools/s7_console_summary.sh`** muestra `bottom-1x=on` en la línea de opciones de N3, aunque el `args:` del registro no diga nada de la opción (lo toma de la línea de arriba).

## Qué confirma

| Qué | N3 (sin argumento) | Referencia (N1 y N1b, con `--gpu-bottom-1x on`) | Qué quiere decir |
|---|---|---|---|
| **La línea del registro** | `on (the default on Horizon: ... 0.67x)` | — | La regla decidió sola |
| **Cuadros/s** (la línea final de `view:`) | **~29,5** | 29,1 y 29,6 | Es el mismo camino que N1 |
| **GPU por cuadro** (`GPU .. ms/frame`) | ~18 ms | 18,4 | Igual que N1 |
| **La pantalla de abajo** | se ve como en N1 | se ve bien | El director ya la aprobó a 1× |

- **Confirma el parche:** la línea dice `on`, y los cuadros/s y la GPU quedan donde estaban N1 y N1b.
- **Si dice `on` y los cuadros/s no son los de N1**, el agente compara los contadores y las líneas de CPU y GPU de N3 con las de N1 antes de seguir (puede haber una diferencia de arranque en frío o de caché de *pipelines*).
- **Lo que no se sabe todavía:** si la regla falla en otra disposición con el panel de la consola (`--layout` distinto del por defecto). No se mide en esta sesión.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con la línea de contadores de N3 y la del registro.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas (E104). El registro se copia a `artifacts/S7-05n-20261201/consola-13/` (privado) y se borra de la SD.
