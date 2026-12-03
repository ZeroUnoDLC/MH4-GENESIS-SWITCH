# S7-06, sesión de consola 9: los *mipmaps* de las texturas del juego (`0092`)

Estado: **hecha** (3 de diciembre, sólo N1; [E149](../EXPERIMENTOS.md)). Los *mipmaps* del juego funcionan en la consola y el director ve la imagen mucho mejor. Sin recompilaciones ni errores, con ~1,6 ms más de GPU en la mediana. N2 no se hizo. Guía del 3 de diciembre.

La sesión tiene una pregunta: **¿con `0092` el granulado que queda al mover la cámara baja sin que el suelo cercano quede demasiado blando?** De dónde sale la pregunta:

- En la [sesión 8](s7-06-consola-8.md) ([E146](../EXPERIMENTOS.md)), con `0091`, el granulado mejoró pero siguió algo al mover la cámara.
- En la PC ([E147](../EXPERIMENTOS.md)), lo que queda sale sobre todo de las texturas del propio juego, que no tienen *mipmaps*; el suelo de la aldea es una de ellas.
- **`0092`** ([E148](../EXPERIMENTOS.md)) les da *mipmaps* hechos en la GPU. En la PC el titileo baja un 32 % sin claves nuevas, pero el suelo cercano pierde algo de nitidez. `MH4N_GAME_MIPS=0` vuelve exactamente a `0091`.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06n-20261203/view/send/dekopon-game.nro`. Empieza por `d4744ebc…`, lleva `0075`–`0092` y es privado.
- **El archivo `mh4u-hd-half-nx.hdpk` en la SD**, el de la sesión 8. No hay que copiar nada nuevo.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| N1 | **Con `0092`.** El recorrido de M1: la aldea (girá la cámara mirando el suelo delante del cazador y los edificios del fondo) y una cacería corta, entrando a 2–3 zonas. Mirá el granulado al mover la cámara, si el suelo cercano quedó blando, las trabas y el audio. Cerrá con HOME y **Cerrar** | La línea **N1** | ~10 min |
| N2 | **Arranque en frío. Sin los *mipmaps* del juego** (como en la sesión 8). La misma vuelta por la aldea, para comparar | La línea **N2** | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

Con el archivo cargado, `0092` no cambia el texto de ningún *shader*. No debería haber tirones de compilación nuevos: la caché de la sesión 8 sirve.

## Las líneas de `nxlink` (desde `artifacts/S7-06n-20261203/view/send/`)

**N1**: la de M1.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**N2**: N1 más `--env MH4N_GAME_MIPS=0`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque y `[mem]`** | En N1, `Game textures: mipmaps on` con unas pocas imágenes con cadena (en la PC, 14 en la aldea con el archivo). En N2, la línea Info de `MH4N_GAME_MIPS=0` | E148 |
| **El granulado al mover la cámara** | Menos en N1 que en N2, sobre todo en el suelo | N2 y M1 (E146) |
| **La nitidez cercana** | Algo más blanda en N1 en el suelo delante del cazador | N2 |
| **GPU por cuadro y ritmo** | Cerca de M2 (20,1 ms en la mediana); los *blits* sólo se pagan al subir una textura | M2 (E146) |
| **Trabas y audio** | Nada nuevo; sin recompilaciones | M2 |

## Cómo se lee

| N1 contra N2 | Qué sigue |
|---|---|
| Menos granulado, nitidez aceptable | `0092` queda encendido por defecto; se sigue con los bordes (antialiasing por posproceso) |
| Menos granulado, pero blando | Anisotropía para las imágenes del juego, o un sesgo negativo del nivel, detrás de un interruptor |
| Sin diferencia | Se revisa en el registro que las cadenas existan en la consola (las líneas `[mem]`) |
| Trabas o caída | Se lee el registro: el costo de los *blits* en cada subida |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
