# S7-06, sesión de consola 12: FSR 1 a 2× (`0095`)

Estado: **hecha** (4 de diciembre, R1 libre, R1b, R2 y R3; [E155](../EXPERIMENTOS.md)). Para el director, 2× con FSR se ve más nítido, y con el suavizado (R3) es lo que mejor se siente. FSR casi no cambia la GPU del *renderer*: lo paga el presentador, que lo repite en cada imagen y baja de 60 a 42 imágenes por segundo (36 con el suavizado). El suavizado a 2× cuesta ~2 ms. La consola usa la imagen panorámica: la línea de arranque dice 848x480 a 1272x720, no 800x480 a 1200x720. R1 fue juego libre y se repitió con el recorrido fijo como R1b. Guía del 4 de diciembre.

La sesión tiene tres preguntas:

1. **¿A 2× con FSR 1 la imagen se ve bien?** Hay que comparar contra el 2× simple de la [sesión 11](s7-06-consola-11.md), que se veía borroso, y contra lo que recordás de 3×.
2. **¿Cuánto le cuesta FSR a la GPU de la consola?** A 2× la GPU bajó de ~31 a ~14 ms por cuadro en el campo ([E153](../EXPERIMENTOS.md)); FSR se come parte de esa ganancia.
3. **¿Cuánto cuesta el suavizado (`0093`) a 2×?** A 3× costaba ~4–6 ms ([E151](../EXPERIMENTOS.md)). A 2× trabaja sobre menos de la mitad de los píxeles.

De dónde salen las preguntas:

- En la sesión 11 la GPU trabajó la mitad a 2× y el campo pasó de ~25 a ~33 cuadros por segundo, pero se vio más borroso. **El director eligió A:** FSR 1 con 2× por defecto, y la resolución para ir ajustando.
- **`0095`** ([E154](../EXPERIMENTOS.md)) agranda la pantalla superior con FSR 1 de AMD: EASU agranda siguiendo los bordes y RCAS afila.
  - En la PC, contra el 2× actual de la consola (que agranda por el vecino más cercano), FSR sale mejor en todo: más nítido, más parecido a 3× y con menos titileo. No llega a 3×.
  - A 3× la imagen del juego no cambia ni un píxel.
- **2,5× no está.** La escala interna sólo admite números enteros; hacerla fraccionaria es un trabajo grande. Se decide después de esta sesión.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06q-20261204/view/send/dekopon-game.nro`. Empieza por `dd9b2232…`, lleva `0075`–`0095` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~30 min)

Las tres corridas hacen **el mismo recorrido** de la sesión 11, para que se puedan comparar:

1. **La aldea, ~2 min,** caminando siempre por el mismo circuito. En la aldea la cámara sigue al cazador y no se puede girar.
2. **La primera zona del campo, ~2 min,** girando la cámara siempre en el mismo lugar. Ahí la cámara sí gira y la GPU trabaja más.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| R1 | **A 2× con FSR, sin el suavizado.** El recorrido. Mirá la nitidez del suelo, los bordes del cazador y de los edificios, los textos y si aparecen halos claros alrededor de los bordes. Cerrá con HOME y **Cerrar** | La línea **R1** | ~7 min |
| R2 | **Arranque en frío. A 2× sin FSR**, como Q3 de la sesión 11. El mismo recorrido, para comparar | La línea **R2** | ~7 min |
| R3 | **Arranque en frío. A 2× con FSR y con el suavizado.** El mismo recorrido. Es como se jugaría | La línea **R3** | ~7 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06q-20261204/view/send/`)

**R1**: la de Q3 de la sesión 11 (a 2×, sin el suavizado).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_AA=0
```

**R2**: R1 más `--env MH4N_FSR=0`. **R3**: R1 sin `--env MH4N_AA=0`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque** | En R1 y R3, `FSR 1: on (…, sharpness 0.80)` y `FSR 1: on, the top screen 800x480 shown at 1200x720`. En R2, la línea Info de `MH4N_FSR=0` y `FSR 1: off`. En R3 además `Edge AA: on`, sobre 800x480 | E154 |
| **Los pases** (`fsr_passes` en los contadores) | En R1 y R3, 2 por imagen compuesta; en R2, 0 | E154 |
| **La imagen**, R1 contra R2 | Más nítida en R1, sin la escalera del 2× actual; menos detalle que 3× | Q3 (E153) |
| **GPU por cuadro**, R1 contra R2 | R1 algo más caro: el costo de FSR. Si pasa de ~6 ms, hay que optimizarlo | R2 |
| **Cuadros por segundo en el campo**, R1 contra R2 | Cerca de los ~33 de Q3 en los dos | Q3 (E153) |
| **GPU por cuadro**, R3 contra R1 | R3 más caro: el costo del suavizado a 2×. Esperado menos que los 4–6 ms de 3× | R1 y E151 |
| **Trabas y audio** | Nada nuevo; sin recompilaciones (los pases se crean con la primera imagen) | Q3 |

**Una advertencia sobre la GPU por cuadro:** se mide entre dos marcas que pone el *renderer*. FSR corre en el compositor, que usa la misma cola de la GPU, así que en general su costo cae entre esas dos marcas, pero no está garantizado. Por eso también se comparan los cuadros por segundo.

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| R1 se ve bien y el campo se mantiene cerca de 30 | 2× con FSR queda por defecto en la consola |
| R1 se ve demasiado afilado, con halos | Se baja `MH4N_FSR_SHARPNESS` (0,5 o 0,3) en otra corrida |
| R1 sigue viéndose peor que 3× de un modo que molesta | Opciones: 3× en la aldea y 2× en el campo, o la escala fraccionaria (trabajo grande) |
| FSR cuesta mucho (más de ~6 ms) | Se optimiza: aritmética de 16 bits, o los dos pases en uno |
| El suavizado a 2× cuesta poco (~2–3 ms) | Se puede dejar encendido con 2× |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
