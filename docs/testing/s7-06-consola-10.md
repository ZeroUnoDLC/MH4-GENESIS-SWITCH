# S7-06, sesión de consola 10: el suavizado de bordes (`0093`)

Estado: **hecha** (3 de diciembre, P1 y P2; [E151](../EXPERIMENTOS.md)). Para el director el suavizado se ve «indiscutiblemente» mucho mejor, pero en la misma ventana de la aldea cuesta ~4–6 ms de GPU por cuadro (28,5 contra 22,7 ms en la mediana), no ~1 ms. Guía del 3 de diciembre.

La sesión tiene dos preguntas:

1. **¿Con `0093` los bordes dejan de titilar sin que la imagen quede demasiado blanda?**
2. **¿Cuánto le cuesta el pase a la GPU de la consola?**

De dónde salen las preguntas:

- En la [sesión 9](s7-06-consola-9.md) ([E149](../EXPERIMENTOS.md)), con `0092`, el director vio la imagen mucho mejor. Lo que más titila ahora son los bordes de la geometría.
- **`0093`** ([E150](../EXPERIMENTOS.md)) agrega un pase de suavizado de bordes, al estilo de FXAA, sobre la pantalla superior.
  - En la PC el titileo baja un 23 % sin claves nuevas, pero la imagen queda algo más blanda: FXAA también toca las texturas.
  - `MH4N_AA=0` vuelve exactamente a `0092`.
- El costo del pase no tiene un contador propio. Se mide comparando la GPU por cuadro de las dos corridas, **por eso esta vez las dos corridas hacen falta**.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06o-20261203/view/send/dekopon-game.nro`. Empieza por `02570835…`, lleva `0075`–`0093` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de siempre. No hay que copiar nada.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~20 min)

Para que la GPU por cuadro se pueda comparar, P1 y P2 hacen **el mismo recorrido**: la aldea, ~3 minutos, girando la cámara en el mismo lugar.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| P1 | **Con `0093`.** La aldea ~3 min: girá la cámara mirando el borde de los techos, los postes y la silueta del cazador; mirá también el suelo cercano y los textos de la interfaz. Si querés, seguí con una cacería corta. Cerrá con HOME y **Cerrar** | La línea **P1** | ~5–10 min |
| P2 | **Arranque en frío. Sin el suavizado** (como en la sesión 9). El mismo recorrido de la aldea, ~3 min. Cerrá igual | La línea **P2** | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06o-20261203/view/send/`)

**P1**: la de N1.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**P2**: P1 más `--env MH4N_AA=0`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **La línea de arranque** | En P1, `Edge AA: on, FXAA quality 1 … 1200x720`; en P2, la línea Info de `MH4N_AA=0` | E150 |
| **Los bordes al mover la cámara** | Menos dentados y menos titileo en P1 | P2 |
| **La blandura** | Algo más blanda en P1, sobre todo el suelo cercano y las texturas finas | P2 |
| **Los textos de la interfaz** | Legibles en P1 | P2 |
| **GPU por cuadro** | P1 hasta ~1 ms por encima de P2 en la mediana | P2 |
| **Trabas y audio** | Nada nuevo; sin recompilaciones (el pase se crea al arrancar) | N1 (E149) |

## Cómo se lee

| P1 contra P2 | Qué sigue |
|---|---|
| Bordes mejor, nitidez aceptable, costo ≤ ~1 ms | `0093` queda encendido por defecto |
| Bordes mejor, pero blando | Se prueba otro *preset* o un umbral más alto, que toque menos las texturas |
| Bordes mejor, pero cuesta mucho más de 1 ms | Se baja el costo (menos pasos de búsqueda) o se lo deja apagado por defecto |
| Sin diferencia visible | Se revisa en el registro que el pase corra (contadores `aa_passes`) |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
