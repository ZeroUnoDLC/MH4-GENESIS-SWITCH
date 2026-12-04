# S7-06, sesión de consola 15: el menú, después de corregir la salida (`0097` y `0098`)

Estado: **hecha** (4 de diciembre; [E163](../EXPERIMENTOS.md)). No queda ningún hilo al salir, el relanzamiento ocurre, y el arranque desde la lista juega sin cortarse. Pero el programa relanzado se cierra con un error cerca de la pantalla de título, sin informe de Atmosphère: se cumple la condición 2 del ADR-007. B apretado y HOME con el menú abierto quedaron sin probar. Guía del 5 de diciembre.

La sesión tiene una pregunta: **¿el menú funciona entero en la consola?** Se abre y se cierra con L3, pausa el juego, no deja pasar botones, se lee en portátil, sobrevive a HOME, y «Guardar y reiniciar» relanza el juego sin error, con o sin la PC.

De dónde sale la pregunta:

- En la [sesión 14](s7-06-consola-14.md) ([E161](../EXPERIMENTOS.md)), el menú abrió, pausó y guardó. Pero:
  - después de «Guardar y reiniciar» la consola dijo «el programa se ha cerrado por un error»;
  - el arranque desde la lista del cargador terminó solo a los 10 s de tiempo de juego, y se cerró con el mismo error.
- **La causa del error** era un bug anterior al menú: cuando el NRO termina por su cuenta, en vez de con HOME → Cerrar, deja hilos vivos, y esos hilos fallan cuando el cargador descarga el programa.
- **[E162](../EXPERIMENTOS.md) corrige las dos cosas en la PC**:
  - `0098` detiene y espera a todos los hilos antes de salir, y escribe cuántos quedan;
  - `0097` le pone a la línea por defecto un límite de cuadros que nunca se alcanza.
  - El menú trae ahora, por defecto, **2× sin FSR, con el suavizado** (la decisión del director en E161).

## Qué hay que tener

- **El NRO**, `artifacts/S7-06v-20261205/view/send/dekopon-game.nro`. Empieza por `4349d88b…`, lleva `0075`–`0098` y es privado. Su ELF está al lado, para leer cualquier informe de falla.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~15 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| M1 | **El menú con `nxlink`.** Los pasos de M1, abajo | La línea **M1** | ~5 min |
| M2 | **Arranque en frío, pero en lugar de Y elegí «MH4 Genesis (modified)» en la lista del cargador** (sin `nxlink`). Los pasos de M2, abajo | — (no hay registro) | ~5 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

### M1: el menú con `nxlink` (hay registro)

En la aldea, con el personaje quieto:

1. **Apretá L3** (hundí la palanca izquierda). Se abre el menú y el juego se detiene. **Anotá qué pasa con el sonido.**
2. **Movete por las opciones** con la cruceta o la palanca (arriba y abajo cambian de fila, izquierda y derecha cambian el valor). **Mirá si el texto se lee bien** en portátil, con los acentos.
3. **Cerralo con B, y dejá B apretado un segundo antes de soltarlo.** El personaje no tiene que hacer nada: ni saltar, ni atacar, ni moverse.
4. **Abrilo otra vez con L3**, apretá HOME y volvé al juego. El menú sigue abierto y el juego sigue en pausa.
5. **Poné la resolución en 3×, bajá hasta «Guardar y reiniciar» y apretá A.** El juego se cierra y **vuelve a arrancar solo, a 3×, sin el aviso de error**. El registro se corta ahí: el juego relanzado ya no tiene `nxlink`.
6. En el juego relanzado, caminá unos segundos y cerrá con HOME → **Cerrar**.

### M2: el juego sin `nxlink` (no hay registro)

1. **Abrí «MH4 Genesis (modified)» desde la lista del cargador.** Tiene que arrancar a 3×, por lo que guardaste en M1, con tu partida de `user-play`.
2. **Jugá al menos un minuto.** En la sesión 14 se cerraba solo a los ~19 s.
3. En la aldea, **apretá L3**, poné la resolución en **2×**, dejá FSR en **No**, bajá hasta **«Guardar y reiniciar»** y apretá A. El juego se cierra y **vuelve a arrancar solo, a 2×, sin el aviso de error**.
4. Caminá unos segundos y cerrá con HOME → **Cerrar**. La SD queda con 2× sin FSR, el valor por defecto.

**Si aparece el aviso de error en cualquier paso**, anotá en cuál y copiá a la carpeta `crash_reports` del repo el archivo más nuevo de `/atmosphere/crash_reports/` y `switch/mh4g/native/logs/run.txt`.

## La línea de `nxlink` (desde `artifacts/S7-06v-20261205/view/send/`)

**M1**: la de T1 de la sesión 14.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **El menú se abre y pausa** | `HorizonMenu: menu open (the game is paused)` y, en ese segundo, 0 cuadros del juego | E161 |
| **El sonido y la lectura** | Lo dice el director | — |
| **B apretado al cerrar** | El personaje no reacciona | E159 |
| **HOME con el menú abierto** | Al volver, el menú sigue abierto y el juego en pausa | — |
| **La salida en M1** | `threads alive at exit: 1 (expected 1); of the program's own: 0 not returned, 0 detached not exited`, `restart: envSetNextLoad(…): ok` y `EXIT status=0` | E161 |
| **El relanzamiento en M1** | El juego vuelve a arrancar solo, a 3×, sin el aviso de error | E161 |
| **El arranque sin argumentos (M2)** | Arranca a 3× y no se cierra solo después del minuto | E161 |
| **El relanzamiento en M2** | Vuelve a arrancar solo, a 2×, sin el aviso de error | — |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| Todo como se espera | El menú queda listo en su fase 1. Lo siguiente: aligerar FSR, y después el paso B del ADR-007 (cambiar en el momento) |
| La línea dice más de 1 hilo | Las direcciones de la línea, con el ELF, dicen qué hilo quedó; se corrige en `0098` |
| La línea dice 1 hilo, pero aparece el aviso de error | Se lee el informe de Atmosphère con el ELF: el problema está en el arranque del programa relanzado |
| Algún botón se cuela al cerrar, o HOME rompe la pausa | Se corrige en `0097` |
| M2 se cierra solo | Se lee `run.txt`: dice por qué terminó |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, `run.txt` y los informes de falla se derivan del juego o de la consola: se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. Los nombres de los informes llevan identificadores de programa: no se copian a ningún documento. No se sacan capturas en la consola.
