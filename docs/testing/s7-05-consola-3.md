# S7-05, sesión de consola 3: las mediciones nuevas y las dos fallas abiertas

Estado: **hecha el 30 de noviembre ([E106](../EXPERIMENTOS.md)); los resultados, al final.** Usa las mediciones de `0062` y `0063` ([E105](../EXPERIMENTOS.md)) en la aldea a 3×. Son dos corridas, una por configuración, y buscan cuatro respuestas:
1. **¿Cuánto dura de verdad un *tick* de la GPU en la consola?** El factor 1,628 viene de E51, en el híbrido. En el nativo nunca se midió.
2. **¿De dónde vienen las repeticiones del audio?** Se graba el audio en dos puntos: como sale del juego y como sale de nuestro reproductor.
3. **¿Cómo es la falla de imagen** con `--screens-zero-copy on` y sin el hilo del *renderer*? El director la vio en la sesión 2, pero no se sabe qué era ni en qué pantalla.
4. **¿Se repite el resultado de C3** (E104)? Esa configuración tiene una sola corrida.

## Qué hay que tener

- **El NRO `view`** de `artifacts/S7-05b-20261130/view/send/dekopon-game.nro`: `c4d442c5…`, con la serie `0001`–`0063`.
- **En la SD,** lo de las sesiones 1 y 2: `playbase/` y la carpeta del juego. **Hacen falta unos 60 MB libres para las grabaciones,** que usan siempre los mismos nombres: la próxima grabación las pisa.
- **La GPU a 460,8 MHz con sys-clk.** Esta vez el registro guarda los relojes, así que no depende de la lectura a ojo.
- **Sin `--shots`** (E104).

## La sesión (~15 min, más la copia)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y** | — | 3 min |
| D1 | No toques nada. **Mirá y escuchá, y anotá la hora de cada falla** (ver abajo) | Las opciones de C2b más `--audio-record`: es la configuración con las dos fallas | ~5 min |
| D2 | Arranque en frío, **Y**. No toques nada | Las opciones de C3, sin grabar: ¿se repite lo bueno? | ~4 min |
| Fin | Volvé la GPU a su frecuencia normal, apagá el *hotspot* y copiá las grabaciones por MTP | — | 3 min |

**Lo que hay que anotar en D1:**
- **El audio:** cada corte o repetición, con los **minutos y segundos desde que apareció la primera imagen**. Un cronómetro del celular alcanza. Esa hora es aproximada: sirve para saber dónde buscar en la grabación.
- **La imagen:** qué se ve mal (parpadeo, cuadros que vuelven atrás, partes que faltan, o bordes y colores raros), **en qué pantalla** y si es constante o cada tanto. Si se puede, un video corto con el celular: es la mejor evidencia.

**Después de D1,** la consola tarda un poco más en cerrar, porque escribe las grabaciones en la SD (~60 MB; no se sabe cuánto tarda). **No la cierres ni la apagues** hasta que el agente confirme `EXIT`.

**Al final,** copiar por MTP estos tres archivos de `switch/mh4g/native/audio/` a `artifacts/S7-05b-20261130/audio-consola/` (privados): `village_game.wav`, `village_out.wav` y `village_index.txt`.

## Las líneas de `nxlink` (desde `artifacts/S7-05b-20261130/view/send/`)

Las dos comparten esto, con G2 en la línea, las mismas 13 pulsaciones de siempre:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --screens-zero-copy on
```

- **D1:** agrega `--audio-record switch/mh4g/native/audio/village`.
- **D2:** agrega `--render-thread on --render-queue 2`.

## Qué mira el agente

Primero, `tools/s7_console_summary.sh` sobre los dos registros. D1 y D2 difieren en el hilo del *renderer* y en la grabación, así que **no miden un solo cambio**: D2 se compara con C3, con las mismas opciones y otro NRO, y D1 con C2b, sumando la grabación. El script no compara `--audio-record`, porque no está entre sus opciones.

| Pregunta | Qué se mira |
|---|---|
| **El reloj de la GPU** | Las dos líneas `GPU clock check`. Si la medida es válida y está cerca de 1,6276, el factor queda confirmado en el nativo. Si se aparta más del 1 %, avisa, y se corrigen los tiempos publicados |
| **Los relojes** | `clk=`: si la GPU estuvo a 460,8 MHz en toda la ventana |
| **La CPU** | `sched_cpu=` y `render_cpu=` en la aldea, por segundo, en vez de un promedio de toda la corrida |
| **El audio** | Con las horas que anotó el director y el índice, **escuchar los dos WAV en esos lugares**. Si la repetición está en `game`, viene del juego o del DSP. Si sólo está en `out`, la agrega nuestro reproductor. Si no está en ninguno, pasa después, en el dispositivo. El detector y los contadores del DSP ayudan a buscar, pero **no reemplazan la escucha**: el detector puede no ver una sola fuente que se repite debajo de otros sonidos |
| **La imagen** | La descripción del director y, si hay, el video |
| **La repetición de C3** | El ritmo, la GPU y lo que vio y oyó el director, contra C3 |

**Lo que esta sesión no prueba:** que la grabación de D1 no altere lo que mide (reserva 157 MB y copia muestras), ni que las fallas aparezcan justo en esa corrida. Si D1 sale sin fallas de audio, la grabación no responde la pregunta 2.

## Resultados (30 de noviembre, [E106](../EXPERIMENTOS.md))

Las dos corridas terminaron con `EXIT status=0`. La consola estaba en otra IP del *hotspot*, y se buscó por la MAC, como siempre. D1 tardó unos segundos en escribir las grabaciones.

1. **El reloj de la GPU:** cuatro medidas, entre 1,6274 y 1,6277 ns por *tick*, con un error de 0,02 % como máximo. **El factor queda confirmado en el nativo.**
2. **Las repeticiones del audio:** el director las oyó en D1 y no en D2. **`out` coincide con `game` muestra por muestra** (con `tools/audio_align`, en el 99,9993 % de los cuadros), salvo 2 ms de silencio en una carga. **Nuestro *stream* no las agrega**: vienen del juego o del DSP, o de lo que pasa después del *stream*. `dsp_again` subió 4 veces en D1 y ninguna en D2. **Falta escuchar `village_game.wav`** en 1:13–1:15, 1:25–1:27, 1:45–1:55 y 2:10–2:12 para saber de qué lado está.
3. **La falla de imagen:** **no apareció.** D1 tiene las opciones de C2b, pero presentó 57,8 cuadros por segundo contra 19,7. No se sabe qué cambió: el NRO, la grabación o la variación entre corridas.
4. **C3 se repite:** D2 da 22,7 cuadros/s contra 23,1, sin fallas. **El límite es la CPU del hilo del *renderer***: 42 ms por cuadro, contra 29 ms de GPU.

**Siguiente (el director eligió A):** el hilo del *renderer* y `--screens-zero-copy on` por defecto en Horizon, y después perfilar la CPU del hilo del *renderer*.
