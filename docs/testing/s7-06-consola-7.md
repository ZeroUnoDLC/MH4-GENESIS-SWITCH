# S7-06, sesión de consola 7: el paquete HD con el arreglo (`0088`–`0089`)

Estado: **hecha** (3 de diciembre, K1; [E144](../EXPERIMENTOS.md)). K1 pasa sin fallos, así que `0088` alcanza; K2 y K3 no hicieron falta. El director ve una mejora notable, pero también granulado en superficies lejanas (faltan los *mipmaps*) y los íconos de botones de Xbox del paquete. Guía del 3 de diciembre.

Hay una sola pregunta: **¿con `0088`, la corrida con el paquete HD pasa de la textura de 2048×2048 sin perder la GPU?** Si no pasa, ¿es BC7 o el tamaño de la copia? De dónde sale la pregunta:

- En la [sesión 6](s7-06-consola-6.md) ([E142](../EXPERIMENTOS.md)), H1 se cayó a los 9 s: con la primera textura HD de 2048×2048, el *driver* reportó un fallo de MMU.
- En la PC no se reproduce, ni con las capas de validación. La copia es legal.
- **`0088`** cierra un error real. Cuando una textura del juego se cambiaba por la HD, la imagen vieja podía liberarse antes de que la GPU la leyera. Que esa sea la causa no está probado.
- **`0089`** trae dos interruptores para separar las otras causas:
  - `MH4N_HD_BC7=0` sube las HD en RGBA8;
  - `MH4N_HD_BAND_KB=1024` copia en tramos de 1 MB.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06k-20261203/view/send/dekopon-game.nro`. Empieza por `15583c98…`, lleva `0075`–`0089` y es privado.
- **El archivo del paquete en la SD**, el mismo de la sesión 6, en `switch/mh4g/native/hdpack/mh4u-hd-half.hdpk`. No hace falta copiar nada nuevo.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (10–25 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| K1 | **Con el paquete y el arreglo.** El recorrido de H1: la aldea (el emblema del búho, la herrería, la pagoda, tu cazador de cerca) y una cacería corta, entrando a 2–3 zonas. Mirá el detalle, el granulado, las texturas que pasan de borrosas a nítidas, las trabas y el audio. Cerrá con HOME y **Cerrar** | La línea **K1** | ~10 min |
| K2 | **Sólo si K1 se cae.** Arranque en frío. Lo mismo, con las HD en RGBA8 | La línea **K2** | ~4 min |
| K3 | **Sólo si K1 se cae.** Arranque en frío. Lo mismo, con tramos de 1 MB | La línea **K3** | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06k-20261203/view/send/`)

**K1**: la de H1.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**K2**: K1 más `--env MH4N_HD_BC7=0`. **K3**: K1 más `--env MH4N_HD_BAND_KB=1024`.

## Cómo se lee

| K1 | K2 | K3 | Qué quiere decir |
|---|---|---|---|
| Pasa | — | — | `0088` era la causa, o al menos alcanza. Se mide la cacería contra H0 de E142 |
| Se cae | Pasa | — | El *driver* de la consola falla con BC7 grande. Hay que bajar el tope de BC7 o subir esas texturas en RGBA8 |
| Se cae | — | Pasa | Falla la copia de 4 MB de una vez. Hay que bajar el tramo por defecto |
| Se cae | Se cae | Se cae | Ninguna de las tres. Se vuelve al registro del *driver* (la dirección del fallo) |

En cada corrida, el agente lee la línea del archivo, las texturas HD dibujadas, la GPU por cuadro, la memoria y, si aparece, el fallo de MMU. El resultado se anota como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
