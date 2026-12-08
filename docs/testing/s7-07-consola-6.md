# S7-07, sesión de consola 6: ¿la GPU lee sin caché los datos del cómputo?

Estado: **hecha** (6 de diciembre; [E177](../EXPERIMENTOS.md)). **Sí: era la memoria.** Con los datos en memoria con caché, el cómputo baja de 13,1 a 1,4 ms por cuadro en la aldea, que pasa de 24,5 a 29,5 cuadros/s; ahora ahí limita la CPU. En el campo, de 24,4 a 28,4, y a 32,2 sin suavizado. El director no vio nada raro en la imagen. Alcanzó con R1. Guía del 6 de diciembre para la única sesión del sexto bloque de S7-07 ([E176](../EXPERIMENTOS.md)).

En E175, en la aldea a 3×, la GPU tardaba 40,5 ms por cuadro, y **13,1 eran cómputo**: el arreglo de iluminación que el *renderer* hace antes de dibujar. Para 30 cuadros/s hay que bajar de 33,3.

En E176 se vio que ese cómputo mueve pocos bytes, ~0,5 ms. La sospecha es dónde están sus datos: el *driver* de la consola mapea esa memoria **sin caché para la GPU**, y cada lectura va hasta la RAM. `MH4N_RING_MEMORY=host` los pone en memoria con caché.

La sesión tiene una pregunta: **¿baja el cómputo con los datos en memoria con caché?**

## Qué hay que tener

- **El NRO**, `artifacts/S7-07e-20261206/view/send/dekopon-game.nro`. Empieza por `db2291e0…`, lleva `0075`–`0118` sin `0111`, y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**, como en R2 de E175. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~10–20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La aldea**: 5 s quieto y 3 veces el ida y vuelta. **Mirá la imagen**: triángulos que parpadean, modelos rotos o luces raras. HOME → **Cerrar** | La línea **R1** | ~5 min |
| R2 | Sólo si el agente la pide. Arranque en frío. La aldea, igual. **La iluminación se va a ver mal: es a propósito** | La línea **R2** | ~5 min |
| R3 | Sólo si el agente la pide. Arranque en frío. La aldea, igual | La línea **R3** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-07e-20261206/view/send/`)

**R1**: la de la sesión 5, más `--env MH4N_RING_MEMORY=host`.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120 --env MH4N_GPU_WORK=120 --env MH4N_RING_MEMORY=host
```

**R2**: la misma, con `--env MH4N_FIXUP_ABLATE=q` en lugar de `--env MH4N_RING_MEMORY=host`. Cada despacho corre un solo grupo, y dice si el costo está en el despacho o en el trabajo que hace.

**R3**: la misma, con `--env MH4N_LIGHTING_FIXUP=gs` en lugar de `--env MH4N_RING_MEMORY=host`. Hace el arreglo en un *geometry shader*, sin cómputo. La imagen cambia en algunos píxeles.

No hace falta una corrida con todo por defecto: es R2 de E175, con el mismo recorrido y los mismos relojes. Los interruptores nuevos vienen apagados.

## Qué mirar

| Qué | Lo esperado | Contra qué (R2 de E175) |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual |
| **La línea de arranque** `GPU work: the rings' memory: …` | En R1, `host-cached` (tipo 0). En R2 y R3, `host-coherent` (tipo 1), que confirma lo leído en el *driver* | — |
| **`compute_ms` + `flip_ms`**, por cuadro (valor / (`vblanks`/2)) | En R1, bastante menos | 13,1 ms. Con `0116`, `compute_ms` solo ya no incluye el pase de giro |
| **`draw_ms`** | En R1, igual o menos: los dibujos leen los mismos vértices | 16,0 ms |
| **Cuadros/s y la GPU de punta a punta** (`wall_ms`) | Para 30 cuadros/s, 33,3 ms o menos | 24,5 cuadros/s y 40,5 ms |
| **`render_cpu`** | En R1 puede subir: vuelven los *flush*. Además, la sonda nueva recorre los índices en ese hilo | El de R2 de E175, con cuidado |
| **La imagen**, en R1 | Igual que siempre | Lo que veas vos: en la PC esto no se puede probar |

## Cómo se lee

| Resultado de R1 | Qué sigue |
|---|---|
| El cómputo baja a **6 ms o menos**, y la imagen está bien | Era la memoria. La sesión termina. El bloque siguiente lo deja ordenado y encendido: separa lo que escribe la GPU y junta los *flush* |
| Baja, pero queda **entre 6 y 11 ms** | La memoria es una parte. R2 dice qué es el resto |
| Queda en **11 ms o más** | No era la memoria. R2 dice si el costo es por despacho o por trabajo |
| La imagen se rompe o el juego se cierra | Falta algún *flush*. Se anota dónde y qué se vio. El número de R1 vale sólo si la escena está entera |

| Resultado de R2 (`compute_ms`, sin el pase de giro) | Qué sigue |
|---|---|
| Queda cerca del valor normal | El costo es por despacho. R3 dice si conviene un camino sin despachos |
| Cae a casi nada | El costo es el trabajo de los programas de vértices. La sesión termina, y el bloque siguiente lo reduce |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
