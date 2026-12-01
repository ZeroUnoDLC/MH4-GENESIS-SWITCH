# S7-05, sesión de consola 12: la pantalla de abajo a 1× en la aldea a 3×

Estado: **hecha el 1 de diciembre ([E122](../EXPERIMENTOS.md)):** con la pantalla de abajo a 1×, la aldea a 3× va a ~29,5 cuadros/s contra 23, y el director la ve bien.

Una sola pregunta, la que dejó abierta [E120](../EXPERIMENTOS.md): **en la aldea a 3×, ¿dibujar la pantalla de abajo a 1× en vez de 3× devuelve los ~11 ms por cuadro que cuesta (de 22,8 a ~30 cuadros/s), y la pantalla de abajo se ve bien?** Lo que se sabe:

- Sin dibujar la pantalla de abajo (`MH4N_TOUCH_HIDDEN=1`) la aldea a 3× fue a **30,8 cuadros/s contra 22,8** (E120). Dibujarla a 3× cuesta ~11 ms de GPU por cuadro.
- En la disposición del director («large», parche `0053`) la pantalla de abajo se ve a 0,67×: sus píxeles por encima de 1× no se ven nunca.
- En el híbrido el equivalente (`mh4g_bottom_1x`, E73 a E75) bajó la pasada de abajo de 9,04 a 1,19 ms.

**Lo que hace el parche `0070`** (opción `--gpu-bottom-1x on`, apagada por defecto; `--gpu-bottom-1x-from N` dice desde qué escala se aplica, por defecto 3): el turno de la pantalla táctil se dibuja en una **imagen propia de 1×**, que no está entre los *targets* del *renderer*. La pantalla de arriba no se toca. La imagen de la pantalla de abajo que sale de ahí es de 320×240 y el presentador la estira al mismo rectángulo que ocuparía la de 960×720.

**Es una prueba de rendimiento y de imagen a la vez.** Lo que cuenta es lo que **vos ves** en la pantalla de abajo en N1.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05m-20261201/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-05m-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 8 a 11.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**: las dos corridas son de ritmo, no de traza.
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.

## La sesión (~12 min)

Las dos corridas con el mismo NRO, una después de la otra, **con arranque en frío cada una** (HOME, **X**, **Cerrar**, **R**, **Y**).

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío.** Pasale al agente la IP que muestra el cargador | — | 3 min |
| N1 | **Mirá la pantalla de abajo todo el tiempo** (la lista de abajo) | La línea de **N1** (`--gpu-bottom-1x on`) | ~4 min |
| N2 | No toques nada. **Arranque en frío** otra vez | La línea de **N2** (el control, sin la opción) | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot*. El agente copia los registros y los borra de la SD | — | 1 min |

## Qué mirar en la pantalla de abajo (N1)

Se dibuja a 1× (320×240) y el presentador la estira hasta el rectángulo de siempre, a **0,67× de lo que mide en la 3DS**, así que la reducción es 1,5 veces y no 4,5. Puede verse **un poco más blanda** que en N2. Eso es lo esperado. Lo que **no** es esperado:

1. **El mapa:** que esté entero, en su lugar, sin partes de otro color ni cortado. Que el cursor y los puntos se vean donde estaban.
2. **Los iconos:** los de la lista de abajo y los de la barra (objetos rápidos, el menú). Que no falte ninguno ni se vea mezclado con la imagen de arriba.
3. **El texto:** que se lea. Un texto más blando que en N2 es esperable; un texto cortado, repetido o roto, no.
4. **Parpadeo:** que no parpadee ni desaparezca por cuadros (en E120 la prueba que dibujaba la pantalla un cuadro sí y otro no parpadeaba). Que no se vea **nunca la pantalla de arriba en chiquito** ahí abajo.
5. **El resto:** que **la pantalla de arriba se vea igual que en N2.** No debería cambiar en nada.

**Si ves algo de esto, anotá cuándo** (al principio, al tocar, al mover) y decile al agente; no hace falta que lo describas bien.

## Las líneas de `nxlink` (desde `artifacts/S7-05m-20261201/view/send/`)

La G2 de las sesiones 8 a 11, sin traza:

**N1**, con la opción:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --gpu-bottom-1x on --env MH4N_GPU_COUNTERS=60
```

**N2**, el control (sin la opción; es la configuración de L1 y de M1):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

- **`MH4N_GPU_COUNTERS=60`** va en las dos: da la línea de contadores cada 60 VBlanks y el tiempo de GPU por cuadro.
- **El registro de texto (`nxlink`) de N1 debe traer:**
  - al arrancar: `--gpu-bottom-1x on, from 3x: the touch screen's turn is drawn at 1x (the internal scale has reached it)`;
  - al empezar el turno de abajo: `the touch screen's draws into <dirección> go to its own 1x image (--gpu-bottom-1x)` y `the touch screen's 1x colour target <dirección> ... made` (y lo mismo de profundidad si el turno la usa);
  - en los contadores: **`touch1x_draws` mayor que 0 y `touch1x_pictures` mayor que 0 en cada cuadro del juego** (los dibujos del turno, ~56 por cuadro en la PC, y la imagen de la pantalla de abajo hecha desde la imagen de 1×). **`touch1x_self_sampled` vale ~1 por cuadro del juego** (el dibujo del turno que se lee a sí mismo, un *ping-pong*; en la PC dio exactamente 1 por cuadro) **y `touch1x_loads` ~0**, y **`writebacks` no debe subir** respecto de N2. Si no, hay un costo de CPU o una espera de GPU que el agente tiene que mirar.
- **En N2** esos contadores no aparecen (valen 0) y no hay ninguna de esas líneas.

## Qué confirma

| Qué | N1 (con la opción) | N2 (control) | Qué quiere decir |
|---|---|---|---|
| **Cuadros/s** (la línea final de `view:`) | **~30** | ~22,8 | Se recuperan los ~11 ms de E120: el 94 % de los cuadros dura 2 VBlanks |
| **GPU por cuadro** (`GPU .. ms/frame`) | ~17-20 ms | ~28 ms | La pasada de abajo ya no cuesta ~11 ms |
| **La pantalla de abajo** | **se ve bien** (arriba) | se ve bien | **Sin esto, lo demás no vale** |
| **La pantalla de arriba** | igual | igual | La opción no la toca |

- **Confirma el parche:** unos 30 cuadros/s **y** la pantalla de abajo correcta, según vos.
- **Si los cuadros/s suben pero la pantalla de abajo se ve mal** (partes que faltan, la de arriba en chiquito, parpadeo), el agente mira el registro y los contadores antes de tocar nada: el parche queda apagado por defecto.
- **Si la pantalla de abajo se ve bien y los cuadros/s no suben** (~23 o poco más), el costo de la pantalla de abajo no estaba en sus píxeles: el agente compara las líneas de GPU y de CPU de N1 con las de N2 antes de seguir.

**Lo que no se sabe todavía** (por eso hay que mirar): cómo se ve de verdad la pantalla de abajo a 1× en la consola, si los cuadros del turno táctil que el juego deja a medias (partes sin redibujar) se ven distintos de como se veían a 3×, y si el costo de CPU de la corrida cambia.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con las líneas de contadores de N1 y de N2.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas (E104). Los registros se copian a `artifacts/S7-05m-20261201/consola-12/` (privado) y se borran de la SD.
