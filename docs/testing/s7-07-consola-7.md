# S7-07, sesión de consola 7: los anillos con caché por defecto, ¿bien y con menos CPU?

Estado: **hecha** (6 de diciembre; [E179](../EXPERIMENTOS.md)). **La imagen, bien; la aldea a 3×, a 33,4 cuadros/s, nunca por debajo de 29,5**, con `render_cpu` de vuelta en 27,5 ms. `MH4N_UPRIGHT_FAST=1` baja el pase de enderezar de 4,0 a 1,3 ms con la misma imagen. El campo con suavizado sigue en 28,4, limitado por la GPU, y 2× en el campo va a 35,3, limitado por la CPU (26,8 ms). R3 a R5 no hicieron falta. Guía del 6 de diciembre para la única sesión del séptimo bloque de S7-07 ([E178](../EXPERIMENTOS.md)).

En E177, con los anillos en memoria con caché, la aldea pasó de 24,5 a 29,5 cuadros/s y el campo de 24,4 a 28,4. Quedaron dos límites:

- **en la aldea, la CPU:** `render_cpu` 31,7 ms, con la sonda de trabajo encendida;
- **en el campo con suavizado, la GPU:** 34,7 ms, 1,4 más de los 33,3 que entran en 30 cuadros/s.

El NRO nuevo deja los anillos con caché **por defecto**. Lo que escribe la CPU se vacía una vez por envío: en la PC, 120 llamadas por cuadro en vez de 623. Lo que escribe la GPU queda separado. Trae además, apagada, una versión liviana del pase de enderezar.

La sesión tiene tres preguntas:

1. **¿La imagen sigue bien con lo nuevo por defecto?**
2. **¿Cuánta CPU queda en la aldea sin la sonda, y llega a 30?**
3. **¿Baja el pase de enderezar con `MH4N_UPRIGHT_FAST=1`?**

## Qué hay que tener

- **El NRO**, `artifacts/S7-07f-20261206/view/send/dekopon-game.nro`. Empieza por `d2d4d60b…`, lleva `0075`–`0121` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E177. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~15–20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea**: 5 s quieto y 3 veces el ida y vuelta. Después **el campo**, con el suavizado, girando la cámara ~30 s. Al final, **2× desde el menú** (L3; sin FSR, con el suavizado) y otros ~30 s girando en el campo. **Mirá la imagen todo el tiempo**: triángulos que parpadean, modelos rotos o luces raras. HOME → **Cerrar** | La línea **R1** | ~8 min |
| R2 | Arranque en frío. **La aldea**: 5 s quieto y una vez el ida y vuelta. HOME → **Cerrar** | La línea **R2** | ~4 min |
| R3–R5 | **Sólo si en R1 viste algo raro**, en este orden. Cada una con arranque en frío y la aldea como en R1. Se para en la primera que se vea bien | Las líneas **R3**, **R4** y **R5** | ~5 min cada una |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

Con argumentos en la línea, el juego no lee `settings.ini`: lo que cambies en el menú no afecta a la corrida siguiente.

## Las líneas de `nxlink` (desde `artifacts/S7-07f-20261206/view/send/`)

**R1**: la de la sesión 6, sin `--env MH4N_RING_MEMORY=host`, que ahora es lo normal, y sin `--env MH4N_GPU_WORK=120`, para medir la CPU sin la sonda.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120
```

**R2**: R1 más `--env MH4N_UPRIGHT_FAST=1`. El pase de enderezar usa el *shader* hecho para los formatos del juego.

**R3**: R1 más `--env MH4N_RING_FLUSH=each`. Un *flush* por escritura, como en E177.

**R4**: R1 más `--env MH4N_RING_ISOLATE=0`. Lo que escribe la GPU, sin separar.

**R5**: R1 más `--env MH4N_RING_MEMORY=device`. Los anillos donde estaban antes de E177: el cómputo vuelve a costar ~13 ms.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual |
| **La línea de arranque** `RHI: rings: …` | `GPU-cached host memory (the default on Horizon)`, un *flush* por envío, lo de la GPU en líneas propias; el tipo de memoria 0, `host-cached`, `atom 64 bytes` | — |
| **La imagen** | Igual que siempre | Lo que veas vos: en la PC esto no se puede probar |
| **Cuadros/s en la aldea**, a 3× | 30 o más, parejo | 29,5 (E177) |
| **`render_cpu`** y, en el desglose, **`compose`** y **`map`**, en la aldea | Menos que en E177 | E177, con la sonda: 31,7, 10,2 y 1,35 ms. E175, sin la caché: 27,7, 6,6 y 0,43 |
| **`ringflush_*_calls`**, sumados, por cuadro del juego | ~120, como en la PC | ~807 *flush* en E177 |
| **El campo con suavizado**, a 3× | La GPU, 33,3 ms o menos | 28,4 cuadros/s y 34,7 ms (E177) |
| **2× en el campo** | Cuadros/s y `render_cpu`: para 60 hace falta 16,7 ms | No se midió desde que los anillos tienen caché |
| **`upright_ms`**, en R2 | Bastante menos | 4,0 ms (R1) |
| **Las líneas `GPU passes:` de las imágenes**, en R1 | Formato, *tiling* y memoria de cada imagen del pase de enderezar | — |

## Cómo se lee

| Resultado de R1 | Qué sigue |
|---|---|
| **La imagen se rompe** o el juego se cierra | Falta algo en `0119`. Se anota dónde y qué se vio. R3, R4 y R5 dicen qué parte es: el *flush* por envío, la separación o la memoria con caché. Los números de R1 no valen |
| La imagen está bien, y la aldea llega a **30 o más** | Queda encendido. El bloque siguiente va por el campo con suavizado o por 2× a 60, según R1 y R2 |
| La imagen está bien, pero la aldea sigue **debajo de 30** | El desglose dice dónde está la CPU: si `map` y `compose` siguen altos, en los *flush* y su registro; si no, en otra parte del *renderer* |

| Resultado de R2 | Qué sigue |
|---|---|
| `upright_ms` baja a **~2 ms o menos**, con la imagen igual | Era el cálculo por píxel. El bloque siguiente lo deja encendido |
| Queda **cerca de 4,0** | El costo está en leer la imagen, no en el cálculo. Las líneas de las imágenes dicen por dónde seguir |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
