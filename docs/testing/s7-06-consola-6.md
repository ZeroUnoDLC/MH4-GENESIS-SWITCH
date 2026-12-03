# S7-06, sesión de consola 6: el paquete HD en un archivo (`0086`–`0087`)

Estado: **hecha en parte** (3 de diciembre; [E142](../EXPERIMENTOS.md)). H0 confirma `0085`. H1 se cae a los 9 s: con la primera textura HD de 2048×2048, el *driver* reporta un fallo de MMU y la GPU queda perdida. Se diagnostica en la PC, y H1 se repite con el arreglo. Guía del 3 de diciembre.

La sesión tiene una pregunta: **¿el paquete HD convertido a un archivo único mejora lo que ve el director sin costarle ritmo, memoria ni trabas a la consola?** De dónde sale la pregunta:

- El director pidió suavizar la imagen. Las capturas de [E139](../EXPERIMENTOS.md) mostraron que lo borroso es la resolución de las texturas, no el aliasing.
- Un paquete HD de la comunidad coincide con el juego ([E140](../EXPERIMENTOS.md)). Aporta detalle en objetos y armaduras, no en el suelo de la aldea, y en PNG cuesta memoria, CPU y un escaneo de ~31 mil archivos.
- El director eligió A1: convertirlo una vez en la PC, a la mitad de tamaño y en BC7. `0087` hace que el *renderer* lea ese archivo.
- **Los *mipmaps* no se usan:** se sube sólo el nivel 0. Esta sesión dice si hace falta usarlos.

De paso, la sesión verifica `0085`: **sin `--env`**, al arrancar tiene que salir `mh4n-switch: pipeline fallback on by default`.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06j-20261203/view/send/dekopon-game.nro`. Empieza por `6e3996c5…`, lleva `0075`–`0087` y es privado.
- **El archivo del paquete en la SD.** El director copia `artifacts/hdpack/mh4u-hd-half.hdpk` a la carpeta `switch/mh4g/native/hdpack/` de la SD, con un lector de tarjetas o por MTP: `nxlink` no sirve para 1,4 GiB. El archivo se deriva del juego, así que queda privado, sólo en `artifacts/` y en la SD.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~20 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | Copiar el archivo a la SD. *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 5 min |
| H0 | **Sin el paquete.** La aldea ~1 min: caminá cerca del emblema del búho, la herrería y la pagoda, y mirá de cerca a tu cazador. Cerrá con HOME y **Cerrar** | La línea **H0** | ~4 min |
| H1 | **Arranque en frío. Con el paquete.** El mismo recorrido de la aldea y después una cacería corta, entrando a 2–3 zonas. Mirá el detalle, el **granulado** (puntitos que titilan en armaduras o superficies lejanas), las texturas que cambian de borrosas a nítidas al aparecer, las trabas al entrar a zonas y el audio. Cerrá igual | La línea **H1** | ~10 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06j-20261203/view/send/`)

**H0**: sin el paquete y sin `--env MH4N_PIPELINE_FALLBACK`, porque el respaldo tiene que salir por defecto.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --layout single --set 0:single_screen=on
```

**H1**: lo mismo, con el paquete.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **La línea de `0085`**, H0 y H1 | `pipeline fallback on by default: MH4N_PIPELINE_FALLBACK=8` | — |
| **La línea del archivo**, H1 | El archivo se encuentra: 31.142 entradas, BC7 | E141 |
| **El detalle**, H1 | Más detalle en el emblema, la pagoda y las armaduras; el suelo, igual | H0 y los recortes de E141 |
| **El granulado**, H1 | Poco a 3×; si aparece, hay que decidir los *mipmaps* | H0 |
| **GPU por cuadro y ritmo**, aldea | Cerca de H0 (~20 ms, ~31–34 cuadros/s): BC7 no debería costar más | H0 |
| **Memoria y carga**, H1 | Texturas HD cargadas sin esperas por presupuesto; sin trabas nuevas al entrar a zonas | H0 y E137 |
| **El audio**, H1 | Sin cortes nuevos | H0 |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
