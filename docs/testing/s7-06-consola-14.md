# S7-06, sesión de consola 14: FSR dentro del *renderer* (`0096`) y el menú (`0097`)

Estado: **hecha** (4 de diciembre; [E161](../EXPERIMENTOS.md)).
- **T1–T3:** con FSR dentro del *renderer* casi todos los cuadros nuevos llegan a la pantalla. Pero FSR cuesta ~6 ms de GPU por cuadro, y en el campo la pantalla queda en ~40 imágenes por segundo, contra 60 sin FSR. 3× se ve mejor, pero se traba. El director eligió **2× sin FSR, con el suavizado,** por defecto.
- **M1:** el menú abrió, pausó y guardó, pero el juego se cerró con un error tras «Guardar y reiniciar».
- **M2:** el arranque sin argumentos terminó solo a los 10 s de tiempo de juego, y se cerró con el mismo error.
- **La causa del error:** un bug anterior al menú. Cuando el NRO termina por su cuenta, deja dos hilos vivos.
- **Lo que no se probó**, a repetir en la sesión 15: B con un botón todavía apretado, HOME con el menú abierto, el sonido y la lectura del menú.

Guía del 4 de diciembre. El director pidió juntar la prueba del menú con la de FSR: el mismo NRO lleva los dos.

La sesión tiene cuatro preguntas:

1. **¿Con FSR dentro del *renderer*, la pantalla vuelve a mostrar ~60 imágenes por segundo**, y cada cuadro nuevo del juego llega a la pantalla?
2. **¿Cuánto cuestan los dos pases de FSR en la GPU de la consola?** Ahora entran en la GPU por cuadro del *renderer*, así que se pueden medir.
3. **¿Qué conviene por defecto en el menú: 2× con FSR o 3×?** Es la que va a elegir el [menú](../decisions/ADR-007-menu-dentro-del-juego.md) la primera vez.
4. **¿El menú funciona en la consola?** Se abre y se cierra con L3, pausa el juego, no deja pasar botones, se lee en portátil, guarda el archivo y relanza el juego.

De dónde salen las preguntas:

- En la [sesión 13](s7-06-consola-13.md) ([E157](../EXPERIMENTOS.md)), con FSR en el presentador, la pantalla no pasaba de ~35–40 imágenes por segundo, y cuando el juego hacía más, algunos cuadros no llegaban a la pantalla.
- **El `0096` nuevo** ([E158](../EXPERIMENTOS.md)) hace FSR en el *renderer*, una vez por cuadro nuevo, y publica la imagen ya agrandada. El presentador sólo la copia, como en R2 de la sesión 12, que mostraba 61 por segundo. En la PC, la imagen mostrada es la misma de `0095`, píxel por píxel.
- **`0097`** ([E159](../EXPERIMENTOS.md)) agrega el menú. En la PC, con el menú cerrado la imagen no cambia. Lo que la PC no puede probar es L3, HOME y el relanzamiento con `envSetNextLoad`.
- **Con argumentos, el archivo del menú no se lee** (el ajuste del director al [ADR-007](../decisions/ADR-007-menu-dentro-del-juego.md)). Las corridas T1–T3 dependen sólo de su línea, aunque el menú haya guardado otra cosa en la SD.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06u-20261205/view/send/dekopon-game.nro`. Empieza por `4890f198…`, lleva `0075`–`0097` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~35 min)

Las corridas T1–T3 hacen **el recorrido de la sesión 12**:

1. **La aldea, ~2 min:** quieto 5 segundos, y después el mismo ida y vuelta hasta el mismo punto, 3 veces.
2. **La primera zona del campo, ~2 min:** quieto en el mismo lugar, girando la cámara en círculo, despacio y siempre para el mismo lado.
3. HOME → **Cerrar**.

En T1–T3 **no se abre el menú**: son las corridas que se miden.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| T1 | **2× con FSR y el suavizado** (la configuración que eligió el director). El recorrido. Mirá la fluidez al girar la cámara y si aparece el parpadeo azul al cargar la aldea | La línea **T1** | ~6 min |
| T2 | **Arranque en frío. 2× sin FSR**, con el suavizado. El mismo recorrido | La línea **T2** | ~6 min |
| T3 | **Arranque en frío. 3× con el suavizado** (sin FSR: a 3× no aplica). El mismo recorrido. Compará cómo se ve y cómo se siente contra T1 | La línea **T3** | ~6 min |
| M1 | **Arranque en frío. El menú, con `nxlink`.** Los pasos de M1, abajo | La línea **M1** | ~4 min |
| M2 | **Arranque en frío, pero en lugar de Y elegí «MH4 Genesis (modified)» en la lista del cargador** (sin `nxlink`). Los pasos de M2, abajo | — (no hay registro) | ~5 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

### M1: el menú con `nxlink` (hay registro)

En la aldea, con el personaje quieto:

1. **Apretá L3** (hundí la palanca izquierda). Se abre el menú y el juego se detiene. Anotá qué pasa con el sonido.
2. **Movete por las opciones** con la cruceta o la palanca (arriba y abajo cambian de fila, izquierda y derecha cambian el valor) y cambiá la nitidez. Mirá si el texto se lee bien en portátil, con los acentos.
3. **Cerralo con B**, que cierra sin guardar. Al cerrar, el personaje no tiene que saltar, atacar ni moverse solo.
4. **Abrilo otra vez con L3**, apretá HOME, volvé al juego. El menú sigue abierto y el juego sigue en pausa.
5. **Cambiá la resolución a 3×, bajá hasta «Guardar» y apretá A.** El menú dice «Guardado: se usa al abrir desde el menú HOME». Cerralo con L3.
6. Caminá unos segundos: la resolución **no cambia** (con `nxlink` el archivo no se lee). HOME → **Cerrar**.

### M2: el juego sin `nxlink` (no hay registro)

1. **Abrí «MH4 Genesis (modified)» desde la lista del cargador.** Es el NRO que dejó `nxlink` en la SD. Tiene que arrancar sin la PC, con tu partida (la primera vez se copia de `playbase` a `user-play`), y **a 3×**, por lo que guardaste en M1.
2. En la aldea, **apretá L3**, poné la resolución en **2×**, bajá hasta **«Guardar y reiniciar»** y apretá A. El juego se cierra y vuelve a arrancar solo, a 2×.
   - Si en cambio aparece «Vuelve a abrir el juego para aplicar», cerrá con HOME → **Cerrar**, volvé a abrirlo desde la lista del cargador y avisá.
3. Caminá unos segundos y cerrá con HOME → **Cerrar**. La SD queda con 2×, el valor por defecto.

## Las líneas de `nxlink` (desde `artifacts/S7-06u-20261205/view/send/`)

**T1**: la de S1 de la sesión 13 (2×, FSR y el suavizado).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**T2**: T1 más `--env MH4N_FSR=0`. **T3**: T1 con `--scale 3` en lugar de `--scale 2`. **M1**: T1 tal cual.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **De dónde sale la configuración** | En T1–T3 y M1, `mh4n-switch: settings: command line only, settings.ini not read: …`, con la escala de la línea | ADR-007 |
| **Las líneas de arranque** | En T1, `FSR 1: on (…), in the renderer, … 3.00 times larger …` y, con la primera imagen, la línea con 848x480 a 1272x720. En T2, la línea Info de `MH4N_FSR=0`. En T3, FSR no se usa | E158 |
| **Los pases** (`fsr_passes` en los contadores) | En T1, ~2 por cuadro nuevo; en T2 y T3, 0 | E158 |
| **Imágenes presentadas por segundo** (`presented` en las líneas `view:`) | En T1 y T2, ~60, y ningún segundo con menos imágenes que cuadros nuevos | S1 y S2 (E157) |
| **GPU por cuadro**, T1 contra T2 | T1 más caro: es el costo de FSR, ahora visible | T2 |
| **Cuadros del juego por segundo en el campo** | T1 y T2 parecidos (~32–37); T3 más bajo (~25, como en E153) | E153, E155 |
| **La imagen y la fluidez**, T1 contra T3 | Lo decide el director: con eso se elige el valor por defecto del menú | — |
| **El parpadeo azul al cargar la aldea** | No aparece | S1 (E157) |
| **El menú en M1** | Abre y cierra con L3, cierra con B, el juego queda en pausa, ningún botón se cuela al cerrar, se lee en portátil, sobrevive a HOME | E159 |
| **El archivo y el relanzamiento en M2** | Arranca sin la PC a 3×; «Guardar y reiniciar» relanza solo a 2× | ADR-007 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| T1 presenta ~60 y FSR cuesta poco | 2× con FSR queda por defecto; el menú ofrece 3× para quien prefiera más detalle |
| T1 presenta ~60, pero FSR cuesta mucho (más de ~6 ms) | Se aligera FSR (cuentas de 16 bits, o un solo pase) |
| T1 sigue sin llegar a ~60 | Se mide dónde espera el presentador |
| El director prefiere T3 | 3× por defecto, con 2× y FSR como modo fluido |
| Vuelve el parpadeo azul | Se busca en el registro el momento de la carga de la aldea |
| Algún botón se cuela al cerrar el menú, o la pausa falla | Se corrige en `0097` con el caso del registro de M1 |
| M2 no arranca sin la PC, o no toma el 3× | Se busca con un registro en la SD |
| «Guardar y reiniciar» no relanza | Se cumple la condición 2 del ADR-007: queda sólo «Guardar» |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido, la partida y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
