# S7-06, sesión de consola 14: FSR dentro del *renderer* (`0096`)

Estado: **guía**, del 5 de diciembre.

La sesión tiene tres preguntas:

1. **¿Con FSR dentro del *renderer*, la pantalla vuelve a mostrar ~60 imágenes por segundo**, y cada cuadro nuevo del juego llega a la pantalla?
2. **¿Cuánto cuestan los dos pases de FSR en la GPU de la consola?** Ahora entran en la GPU por cuadro del *renderer*, así que se pueden medir.
3. **¿Qué conviene por defecto en el menú: 2× con FSR o 3×?** Es la que va a elegir el [menú](../decisions/ADR-007-menu-dentro-del-juego.md) la primera vez.

De dónde salen las preguntas:

- En la [sesión 13](s7-06-consola-13.md) ([E157](../EXPERIMENTOS.md)), con FSR en el presentador, la pantalla no pasaba de ~35–40 imágenes por segundo, y cuando el juego hacía más, algunos cuadros no llegaban a la pantalla.
- **El `0096` nuevo** ([E158](../EXPERIMENTOS.md)) hace FSR en el *renderer*, una vez por cuadro nuevo, y publica la imagen ya agrandada. El presentador sólo la copia, como en R2 de la sesión 12, que mostraba 61 por segundo. En la PC, la imagen mostrada es la misma de `0095`, píxel por píxel.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06s-20261205/view/send/dekopon-game.nro`. Empieza por `c8e8253c…`, lleva `0075`–`0096` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~20 min)

Las corridas hacen **el recorrido de la sesión 12**:

1. **La aldea, ~2 min:** quieto 5 segundos, y después el mismo ida y vuelta hasta el mismo punto, 3 veces.
2. **La primera zona del campo, ~2 min:** quieto en el mismo lugar, girando la cámara en círculo, despacio y siempre para el mismo lado.
3. HOME → **Cerrar**.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| T1 | **2× con FSR y el suavizado** (la configuración que eligió el director). El recorrido. Mirá la fluidez al girar la cámara y si aparece el parpadeo azul al cargar la aldea | La línea **T1** | ~6 min |
| T2 | **Arranque en frío. 2× sin FSR**, con el suavizado. El mismo recorrido | La línea **T2** | ~6 min |
| T3 | **Arranque en frío. 3× con el suavizado** (sin FSR: a 3× no aplica). El mismo recorrido. Compará cómo se ve y cómo se siente contra T1 | La línea **T3** | ~6 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06s-20261205/view/send/`)

**T1**: la de S1 de la sesión 13 (2×, FSR y el suavizado).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**T2**: T1 más `--env MH4N_FSR=0`. **T3**: T1 con `--scale 3` en lugar de `--scale 2`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque** | En T1, `FSR 1: on (…), in the renderer, … 3.00 times larger …` y, con la primera imagen, la línea con 848x480 a 1272x720. En T2, la línea Info de `MH4N_FSR=0`. En T3, FSR no se usa | E158 |
| **Los pases** (`fsr_passes` en los contadores) | En T1, ~2 por cuadro nuevo; en T2 y T3, 0 | E158 |
| **Imágenes presentadas por segundo** (`presented` en las líneas `view:`) | En T1 y T2, ~60, y ningún segundo con menos imágenes que cuadros nuevos | S1 y S2 (E157) |
| **GPU por cuadro**, T1 contra T2 | T1 más caro: es el costo de FSR, ahora visible | T2 |
| **Cuadros del juego por segundo en el campo** | T1 y T2 parecidos (~32–37); T3 más bajo (~25, como en E153) | E153, E155 |
| **La imagen y la fluidez**, T1 contra T3 | Lo decide el director: con eso se elige el valor por defecto del menú | — |
| **El parpadeo azul al cargar la aldea** | No aparece | S1 (E157) |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| T1 presenta ~60 y FSR cuesta poco | 2× con FSR queda por defecto; el menú ofrece 3× para quien prefiera más detalle |
| T1 presenta ~60, pero FSR cuesta mucho (más de ~6 ms) | Se aligera FSR (cuentas de 16 bits, o un solo pase) |
| T1 sigue sin llegar a ~60 | Se mide dónde espera el presentador |
| El director prefiere T3 | 3× por defecto, con 2× y FSR como modo fluido |
| Vuelve el parpadeo azul | Se busca en el registro el momento de la carga de la aldea |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
