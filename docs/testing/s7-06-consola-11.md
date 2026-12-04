# S7-06, sesión de consola 11: la reutilización de vértices (`0094`) y la escala 2

Estado: **hecha** (4 de diciembre, Q1, Q2 y Q3; [E153](../EXPERIMENTOS.md)). `0094` ayuda poco (~1 ms de CPU del *renderer* en la aldea). A 2× la GPU trabaja la mitad (~14 contra ~31 ms en el campo), pero se ve más borroso. Guía del 4 de diciembre.

La sesión tiene dos preguntas:

1. **¿Cuánto alivia `0094` a la CPU del *renderer* en la consola?** En la PC ([E152](../EXPERIMENTOS.md)) deja de copiar ~1,4 MB de vértices por cuadro en la aldea, con la imagen idéntica.
2. **¿Cuánto baja la GPU si se dibuja a 2× en vez de 3×?** Con esa respuesta se decide si vale la pena portar FSR 1 (la opción B). Con el *renderer* viejo, el costo casi no dependía de la resolución ([E52](../EXPERIMENTOS.md)); con el nativo nunca se midió.

De dónde salen las preguntas: en la [sesión 10](s7-06-consola-10.md) ([E151](../EXPERIMENTOS.md)), lo que frena en los momentos pesados es la GPU (~31 ms por cuadro) y después la CPU del *renderer* (~24 ms). El director eligió el orden C (`0094`), B (FSR 1) y el suavizado al final.

**Las tres corridas van sin el suavizado** (`MH4N_AA=0`). Su costo ya se midió en E151, y así los números aíslan lo que se mide ahora.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06p-20261203/view/send/dekopon-game.nro`. Empieza por `8239e2ee…`, lleva `0075`–`0094` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~30 min)

Las tres corridas hacen **el mismo recorrido**, para que se puedan comparar:

1. **La aldea, ~2 min,** caminando siempre por el mismo circuito. En la aldea la cámara sigue al cazador y no se puede girar.
2. **La primera zona del campo, ~2 min,** girando la cámara siempre en el mismo lugar. Ahí la cámara sí gira, y la GPU trabaja más.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| Q1 | **Con `0094`.** El recorrido: la aldea por el circuito y la primera zona del campo girando la cámara. Cerrá con HOME y **Cerrar** | La línea **Q1** | ~7 min |
| Q2 | **Arranque en frío. Sin la reutilización.** El mismo recorrido. Cerrá igual | La línea **Q2** | ~7 min |
| Q3 | **Arranque en frío. A 2×.** El mismo recorrido; mirá también cuánto se nota la menor resolución. Cerrá igual | La línea **Q3** | ~7 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06p-20261203/view/send/`)

**Q1**: la de P2 de la sesión 10 (sin el suavizado).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_AA=0
```

**Q2**: Q1 más `--env MH4N_VTX_REUSE=0`. **Q3**: Q1 con `--scale 2` en lugar de `--scale 3`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque** | En Q1 y Q3, `Vertex reuse: on, 24 MB …`; en Q2, la línea Info de `MH4N_VTX_REUSE=0` | E152 |
| **Las copias** (`vtx_copied_kb` y `vtx_saved_kb` en los contadores) | En Q1, unas decenas de KB copiados por cuadro; en Q2, ~1,4 MB | E152 |
| **La CPU del *renderer*** (`render_cpu`) | Más baja en Q1 que en Q2 | Q2 |
| **GPU por cuadro**, Q3 contra Q1 | Si el costo sigue a los píxeles, 2× tiene el 44 % de los píxeles de 3×: varios ms menos | Q1 |
| **Vaciados de la zona** (`vcache_resets`) | Ninguno o muy pocos | E152 |
| **La imagen**, Q1 y Q2 | Idéntica | — |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| `render_cpu` baja con `0094` | `0094` queda encendido por defecto |
| `render_cpu` no baja | `0094` se deja igual (no cambia la imagen); la CPU del *renderer* se ataca por otro lado |
| Q3 baja mucho la GPU (varios ms) | B: portar FSR 1 con una escala interna menor |
| Q3 casi no baja la GPU | FSR no vale la pena; se busca dónde se va el tiempo de GPU que no depende de los píxeles |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
