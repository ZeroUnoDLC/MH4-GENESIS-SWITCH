# S7-06, sesión de consola 4: la línea de arriba (`0083`)

Estado: **hecha** (2 de diciembre, L1 y L2; [E135](../EXPERIMENTOS.md)). El director confirma que la línea desapareció de las dos pantallas y que el tacto cae bien. Guía del 2 de diciembre. El revisor repitió las pruebas de `0083` y la medida de filas en las capturas de la PC ([E134](../EXPERIMENTOS.md)); en la consola no se probó todavía.

Hay una sola pregunta: **¿desapareció la línea fina de arriba, en las dos pantallas?** De dónde sale la pregunta:

- En la [sesión 3](s7-06-consola-3.md) (E133), el director vio una línea fina arriba de la imagen, con y sin la pantalla ancha.
- La causa es la lectura que 4u-native copió del *renderer* por software de Azahar: cada columna se leía corrida un píxel. Por eso la fila 0 mostraba la base de la columna vecina, y toda la imagen quedaba una fila más abajo ([ADR 006](../decisions/ADR-006-lectura-de-pantalla-desde-arriba.md)).
- `0083` lee cada columna desde arriba. En la PC la imagen sube exactamente 3 píxeles a 3× y ya no hay salto entre las filas de arriba.

`0083` **no agrega ninguna línea** al registro. Lo que se verifica es lo que ve el director, y que el ritmo no cambie.

## Qué hay que tener

- **El NRO nuevo**, `artifacts/S7-06e-20261202/view/send/dekopon-game.nro`. El SHA-256 completo está en `artifacts/S7-06e-20261202/view/SHA256SUMS` y empieza por `8508b16b…`. Es privado, porque lleva código generado a partir del juego. Lleva `0075` a `0083`.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones anteriores.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~10 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| L1 | La pantalla única con la pantalla ancha: el título ~10 s, «Elegir personaje», la aldea ~20 s quieto. Mirá **el borde de arriba** de la imagen. Cerrá con HOME y **Cerrar** | La línea **L1** | ~4 min |
| L2 | **Arranque en frío.** La disposición de todos los días (la grande arriba y la chica abajo): la aldea ~20 s. Mirá **el borde de arriba de las dos pantallas**. Cerrá igual | La línea **L2** | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06e-20261202/view/send/`)

**L1**: la de W1 de la sesión 3.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4U_WIDESCREEN=16:9 --env MH4U_WIDE_RENDER=1 --layout single --set 0:single_screen=on
```

**L2**: la disposición por defecto, sin la pantalla única y sin la pantalla ancha.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **El borde de arriba**, L1 | Sin la tira fina del color del suelo | La sesión 3 |
| **El borde de arriba de las dos pantallas**, L2 | Sin la tira, ni en la grande ni en la chica | — |
| **El borde de abajo** | La última fila de verdad, que antes faltaba (casi no se nota) | — |
| **El ritmo de la aldea**, L1 | ~31 cuadros/s, con la GPU cerca de 18,2 ms | W1 de la sesión 3 |
| **El tacto**, L2 | Cae donde se ve en la pantalla chica: `0083` no lo toca | La sesión 2 |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas en la consola. Los registros se copian a `artifacts/S7-06e-20261202/consola-4/`, privado.
