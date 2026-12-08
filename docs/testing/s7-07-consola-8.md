# S7-07, sesión de consola 8: ¿3× a 30 también en el campo, y qué necesita 2× a 60?

Estado: **hecha** (7 de diciembre; [E181](../EXPERIMENTOS.md)). **El campo a 3× con suavizado va a 34,3 cuadros/s de mediana, pero su entrada queda en 28–29, limitada por la GPU.** Sin grabar los dibujos, el *renderer* tarda un 27 % menos (−8 ms en la aldea), y entre los núcleos 0 y 1 queda casi un núcleo libre. A 2× en el campo, la ruta de la CPU cuesta 3,5 ms. El tramo sin grabar no puso la pantalla negra: el director estaba quieto y no notó nada. Guía del 7 de diciembre para la única sesión del octavo bloque de S7-07 ([E180](../EXPERIMENTOS.md)).

En E179, la aldea a 3× llegó a 30 parejos. Quedaron dos cosas:

- **el campo a 3× con suavizado**, en 28,4 cuadros/s, frenado por la GPU. El pase de enderezar liviano ahorra 2,7 ms de GPU y ahora viene encendido por defecto;
- **2× en el campo**, en 35,3 cuadros/s, frenado por la CPU del *renderer*: 26,8 ms, contra los 16,7 que pide 60.

Para 2× a 60 hay dos caminos: un **segundo hilo** que grabe los dibujos mientras el primero prepara los siguientes, o **recortar trabajo** del *renderer*. En la PC, el techo del segundo hilo parece de ~4–5 ms, y eso no alcanza solo. La consola lo confirma o no.

La sesión tiene cuatro preguntas:

1. **¿El campo a 3× con suavizado llega a 30?**
2. **¿Cuánto bajaría la CPU con un segundo hilo?** Durante ~25 s los dibujos se preparan pero no se graban, y la pantalla se pone negra.
3. **¿Queda un núcleo libre para ese hilo?**
4. **¿En qué se van los 7,7 ms de vértices a 2×?**

## Qué hay que tener

- **El NRO**, `artifacts/S7-07g-20261207/view/send/dekopon-game.nro`. Empieza por `1d80d2d1…`, lleva `0075`–`0125` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en E179. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~15–20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea, a 3×:** al llegar, **quedate quieto**. En algún momento la pantalla se pone **negra** unos 25 s y después vuelve: **es a propósito**. Seguí quieto hasta que vuelva, y recién ahí hacé 3 veces el ida y vuelta. Después **el campo**, con el suavizado, girando la cámara ~30 s. Al final, **2× desde el menú** (L3; sin FSR, con el suavizado) y otros ~30 s girando. **Mirá la imagen** fuera del tramo negro. HOME → **Cerrar** | La línea **R1** | ~9 min |
| R2 | Arranque en frío, **a 2×**. **La aldea:** una ida y vuelta. Después **el campo**, girando ~30 s. HOME → **Cerrar** | La línea **R2** | ~6 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

Si la pantalla negra aparece antes de que llegues a la aldea, o mientras caminás, avisale al agente: se repite R1 con el tramo corrido.

## Las líneas de `nxlink` (desde `artifacts/S7-07g-20261207/view/send/`)

**R1**: la de R1 de la sesión 7, más la sonda de núcleos y el tramo sin grabar (cuadros del juego 2200 a 3000; se llega a la aldea cerca del 1500).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120 --env MH4N_CORE_PROBE=120 --env MH4N_DRAW_ABLATE=2200-3000
```

**R2**: la misma con `--scale 2` en lugar de `--scale 3`, sin `--env MH4N_DRAW_ABLATE=2200-3000`, y con `--env MH4N_VTX_PROBE=1`. La sonda de vértices agrega unas lecturas del reloj por dibujo: los números de cuadros/s de R2 no se comparan con los de R1.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual |
| **El pase liviano**: la línea de arranque y `upright_ms` | Sin `MH4N_UPRIGHT_FAST`, la línea dice que el pase usa el *shader* de sus formatos; ~1,3 ms por cuadro a 3× | 4,0 ms (R1 de E179) |
| **El campo a 3× con suavizado** | La GPU en los pases, 33,3 ms o menos; cuadros/s, 30 o más | 28,4 cuadros/s y 33,2 ms (E179) |
| **La aldea a 3×** | Como en E179 | 33,4 cuadros/s |
| **`render_cpu` dentro del tramo negro** (`draw ablate: on` / `off`) contra los segundos quietos de antes | Baja ~4–5 ms, lo que cuesta grabar | — |
| **Las líneas `core probe:`** | Qué hilos van en cada núcleo, y cuánto está ocupado cada uno | — |
| **El *renderer* en la línea de ventana** | Su CPU por núcleo y sus llamadas al *driver* (`ioctl`) | — |
| **2× en el campo**, en R1 | Cuadros/s y `render_cpu` | 35,3 y 26,8 ms (E179) |
| **Los tramos de `vtx`**, en R2 (`vtxp_*`) | En qué se van los 7,7 ms | — |
| **La imagen** | Igual que siempre, fuera del tramo negro | Lo que veas vos |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| El campo a 3× con suavizado llega a **30 o más** | **3× a 30, cumplido.** Queda 2× a 60 |
| Queda **debajo de 30** | Se mira qué pase sobra: escena, suavizado o enderezar |
| En el tramo negro `render_cpu` baja **~5 ms o más**, y la sonda muestra un núcleo con lugar | El segundo hilo tiene techo y lugar. Se decide entre construirlo, recortar trabajo, o las dos |
| Baja **poco**, o no hay núcleo con lugar | El segundo hilo no alcanza: el camino es recortar trabajo |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
