# S7-06, sesión de consola 13: FSR una sola vez por cuadro nuevo (`0096`)

Estado: **hecha** (4 de diciembre, S1 y S2; [E157](../EXPERIMENTOS.md)). `0096` gana poco: aun sin él, FSR corría ~2 veces por cuadro nuevo. El límite es lo que cuesta cada FSR: con él, el presentador no pasa de ~35–40 imágenes por segundo. En S1 hubo un parpadeo azul, una sola vez, al cargar la aldea; en S2, no. Guía del 4 de diciembre.

La sesión tiene una pregunta: **¿con `0096` el presentador vuelve a mostrar ~60 imágenes por segundo con FSR y el suavizado, sin que la pantalla de arriba se congele?**

De dónde sale la pregunta:

- En la [sesión 12](s7-06-consola-12.md) ([E155](../EXPERIMENTOS.md)), 2× con FSR y el suavizado (R3) fue lo que mejor se sintió. Pero el presentador repetía FSR en cada imagen que mostraba, también cuando el juego no había dibujado nada nuevo: bajó de 60 a 36 imágenes por segundo y descartó ~25.
- **`0096`** ([E156](../EXPERIMENTOS.md)) guarda el resultado de FSR y lo vuelve a mostrar mientras la imagen del juego no cambie. Se da cuenta de que cambió por el número que el *renderer* le pone a cada imagen nueva.
  - En la PC, las imágenes repetidas salen idénticas byte a byte a las que daría FSR otra vez, y a 3× nada cambia.
  - `MH4N_FSR_REUSE=0` vuelve exactamente a `0095`.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06r-20261204/view/send/dekopon-game.nro`. Empieza por `bc74be91…`, lleva `0075`–`0096` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~15 min)

Las dos corridas hacen **el recorrido de la sesión 12**:

1. **La aldea, ~2 min:** quieto 5 segundos, y después el mismo ida y vuelta hasta el mismo punto, 3 veces.
2. **La primera zona del campo, ~2 min:** quieto en el mismo lugar, girando la cámara en círculo, despacio y siempre para el mismo lado.
3. HOME → **Cerrar**.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| S1 | **Con `0096`** (FSR, el suavizado y la reutilización). El recorrido. Mirá si al girar la cámara se siente más fluido que R3 y si la pantalla de arriba **se congela** en algún momento | La línea **S1** | ~6 min |
| S2 | **Arranque en frío. Sin la reutilización** (como R3 de la sesión 12). El mismo recorrido | La línea **S2** | ~6 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

**Si la pantalla de arriba se congela** (la imagen quieta mientras el juego sigue, se oye el sonido o responde el control), cerrá con HOME → **Cerrar** y avisá: es justo el error que `0096` no puede tener.

## Las líneas de `nxlink` (desde `artifacts/S7-06r-20261204/view/send/`)

**S1**: la de R3 de la sesión 12 (2×, FSR y el suavizado).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**S2**: S1 más `--env MH4N_FSR_REUSE=0`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque** | En S1, `FSR 1: reuse on (…)`; en S2, la línea Info de `MH4N_FSR_REUSE=0` y `FSR 1: reuse off` | E156 |
| **Los pases** (`fsr_passes` y `fsr_reused` en los contadores) | En S1, `fsr_passes` cerca de 2 por cuadro nuevo del juego y `fsr_reused` el resto de las imágenes; en S2, `fsr_reused` 0 | S2 |
| **Imágenes presentadas por segundo** (`presented` en las líneas `view:`) | En S1, cerca de 60 y casi nada descartado; en S2, ~36 como R3 | R3 (E155) |
| **Cuadros del juego por segundo y GPU del *renderer*** | Parecidos en las dos, ~32 en el campo | R3 (E155) |
| **La fluidez al girar la cámara** | Mejor en S1 | S2 |
| **La pantalla de arriba** | Nunca congelada | — |

## Cómo se lee

| S1 contra S2 | Qué sigue |
|---|---|
| S1 presenta ~60 por segundo, se siente más fluido y nunca se congela | `0096` queda por defecto, y 2× con FSR y el suavizado pasa a ser la configuración de la consola |
| S1 presenta más, pero no llega a ~60 | Se mira cuánto cuesta el resto de la composición; un FSR más liviano (la opción B) |
| La pantalla de arriba se congela | `MH4N_FSR_REUSE=0` hasta encontrar el caso en el registro |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
