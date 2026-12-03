# S7-06, sesión de consola 8: los *mipmaps* de las HD y la hoja de botones (`0090`–`0091`)

Estado: **hecha** (3 de diciembre, M1, M2 y C1; [E146](../EXPERIMENTOS.md)). Los *mipmaps* funcionan en la consola y la imagen coincide con la de la PC; la anisotropía 8× no se nota. El granulado mejoró pero sigue algo al mover la cámara, y se diagnostica en la PC. M3 y C2 no se hicieron. **Ojo:** C1 usa el guion G2 (`g2/G2.txt`, con `playbase`) y sin `--play`; G1 no llega a la aldea. Guía del 3 de diciembre.

La sesión tiene dos preguntas:

1. **¿Con `0091`, las superficies lejanas dejan de titilar sin quedar demasiado blandas?** En la PC ([E145](../EXPERIMENTOS.md)) el titileo baja de 0,48 a 0,30, pero la lejanía pierde algo de nitidez. La anisotropía es lo que lo compensa, y en la PC no se puede probar.
2. **¿Los íconos de los botones vuelven a la disposición de 3DS?** El archivo nuevo deja fuera la carpeta de Xbox, así que la hoja sale de la variante de 3DS.

De dónde salen las preguntas: en la [sesión 7](s7-06-consola-7.md) ([E144](../EXPERIMENTOS.md)) el paquete corrió sin fallos. El director vio una mejora notable, pero también granulado en superficies lejanas y los botones de Xbox.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06l-20261203/view/send/dekopon-game.nro`. Empieza por `d2258fae…`, lleva `0075`–`0091` y es privado.
- **El archivo nuevo en la SD.** El director copia `artifacts/hdpack/mh4u-hd-half-nx.hdpk` a `switch/mh4g/native/hdpack/` y **borra de esa carpeta el `mh4u-hd-half.hdpk` viejo**: con dos archivos, el primero gana y la hoja de Xbox podría volver. Se copia con un lector de tarjetas o por MTP. Queda privado, sólo en `artifacts/` y en la SD.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.

## La sesión (~25 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | Copiar el archivo y borrar el viejo. *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 5 min |
| M1 | **Con *mipmaps*.** El recorrido de K1: la aldea (la pagoda y los edificios del fondo, el suelo a lo lejos, tu cazador de cerca), una mirada a una pantalla con íconos de botones, y una cacería corta entrando a 2–3 zonas. Mirá el granulado lejano, si la lejanía quedó blanda, los botones, las trabas y el audio. Cerrá con HOME y **Cerrar** | La línea **M1** | ~10 min |
| M2 | **Arranque en frío. *Mipmaps* con anisotropía 8×.** El mismo recorrido de la aldea, mirando sobre todo el suelo y las paredes en ángulo. Cerrá igual | La línea **M2** | ~5 min |
| M3 | **Sólo si dudás.** Arranque en frío. Sin *mipmaps* (como K1), para comparar | La línea **M3** | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 1 min |

La primera vez que se entra a cada zona puede haber un tirón corto más: con *mipmaps*, 96 de los 103 *shaders* de la aldea cambian de texto y se compilan una vez. Después quedan en la caché.

## Las líneas de `nxlink` (desde `artifacts/S7-06l-20261203/view/send/`)

**M1**: la de K1, con el archivo nuevo (la carpeta es la misma).

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on
```

**M2**: M1 más `--env MH4N_HD_ANISO=8`. **M3**: M1 más `--env MH4N_HD_MIPS=0`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Las líneas de arranque** | El archivo `mh4u-hd-half-nx.hdpk`, 31.142 entradas con niveles; `mipmaps on`; en M2, `anisotropy 8x` | E145 |
| **El granulado lejano** | Menos que en K1 | K1 (E144) |
| **La nitidez lejana** | Algo más blanda en M1; M2 debería recuperarla en el suelo y las paredes en ángulo | M1 contra M2 |
| **Los botones** | La disposición de 3DS: A y B en su lugar | K1 |
| **GPU por cuadro y ritmo** | Cerca de K1 (19,3 ms en la mediana); la anisotropía puede costar algo | K1 |
| **Memoria** | Unos 4/3 de K1 en imágenes HD, sin esperas por presupuesto | K1 (37 MB) |
| **Trabas y audio** | Un tirón corto la primera vez en cada zona; nada nuevo después | K1 |

## Cómo se lee

| M1 | M2 | Qué sigue |
|---|---|---|
| Sin granulado, nitidez aceptable | Igual o mejor, sin costo visible | Se dejan los *mipmaps* y se decide la anisotropía por defecto |
| Sin granulado, blanda | Recupera nitidez | La anisotropía se enciende por defecto |
| Sin granulado, blanda | Sigue blanda | Un sesgo del nivel de detalle, detrás de un interruptor |
| Sigue el granulado | — | Se revisa el cálculo del nivel en la consola |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. El paquete, el archivo convertido y los registros se derivan del juego: se quedan en `artifacts/` y en la SD. No se sacan capturas en la consola.
