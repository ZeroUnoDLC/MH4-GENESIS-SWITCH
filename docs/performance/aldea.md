# La aldea, escena de referencia

Desde S2-21 (2026-11-22, decisión del director), las corridas de rendimiento se comparan en la aldea. Sustituye al punto quieto del barco de E23 por dos motivos: el juego ya no vuelve a ese punto, y la aldea es más representativa, con 750 dibujos por cuadro frente a ~353. El reparto del punto del barco sigue en [reparto-escena-quieta.md](reparto-escena-quieta.md).

## Recorrido

Video inicial, título y selección de personaje. Después viene la cinemática que sigue al barco, si el juego la pone, y al final unos 3 minutos quieto en la aldea, sin mover la cámara. Se sale con HOME → cerrar.

El NRO del perfilador se compila con `PROF=1 NAME=game-prof tools/g06_hybrid.sh zones build` y se lanza con `--cpu recomp --perf` más los interruptores de cada corrida. Para leer los resultados:

- `python tools/zone_report.py <log> <primer> <último>` resume el reparto por hilo.
- `python tools/wait_report.py <log> <syms.txt> <primer> <último>` resume las esperas. `syms.txt` sale de `aarch64-none-elf-nm -C -n --defined-only` del ELF del mismo build.
- Las líneas `mh4g-gpu` dan el tiempo real de GPU.

## Resultados

Todas las cifras están medidas por cuadro del juego.

| | E33 | E34 | E35 | E36 |
|---|---:|---:|---:|---:|
| Interruptores | `--async-gpu --flush-no-wait` | E33 más `--dup-flush` | `--async-gpu --dup-flush` | `--dup-flush` (GPU síncrona) |
| Cuadros del juego por segundo | 19,9 | **31,0** | 26,0 | 27,6 |
| Velocidad de emulación | 99 % | 105 % | 44 % | 46 % |
| GPU real (marcas de tiempo) | ~15 ms | ~15 ms | ~15 ms | ~15 ms |
| Trabajo de GPU emulada | 24,7 ms (hilo `GPU`) | 24,5 ms (hilo `GPU`) | 23,4 ms (hilo `GPU`) | 20,2 ms por VBlank (hilo de emulación) |
| Espera a la GPU real | 25,4 ms | 0,18 ms | 0,18 ms | 0,18 ms |
| Hilo de emulación: espera al hilo de GPU | 30,9 ms (`SwapBuffers`) | 4,9 ms (`SwapBuffers`) | 22,8 ms (lecturas) | — |

Con los tres interruptores (E34), el juego entrega un cuadro cada dos VBlanks a velocidad completa. Sin `--flush-no-wait` (E35), vuelven las esperas en las lecturas de la CPU y el juego se ve en cámara lenta. Con la GPU síncrona y `--dup-flush` (E36), el juego va a 27,6 FPS con la emulación al 46 %, porque cada VBlank gasta 20,2 ms de emulación de GPU en el hilo de emulación. En ese modo dibuja un cuadro por VBlank. El ritmo de un cuadro cada dos VBlanks de E34 viene de la demora de la GPU asíncrona en tiempo emulado. En ninguna corrida se descargan superficies de la GPU.

**Tras el ADR 002** (E39), la configuración por defecto del híbrido, sin interruptores, da 28,8 FPS a velocidad completa con 773 dibujos por cuadro. El hilo de GPU cuesta 33,2 µs por dibujo (E37: 33,0) y no hay ninguna espera de lectura. Como el número de dibujos de la aldea varía ~3 % entre corridas, conviene comparar el coste por dibujo. Con `--sync-gpu` (E40), el resultado es el de E36.

Los tres interruptores de E33–E35 eran experimentos del build del perfilador. `--flush-no-wait` es incorrecto en general, porque una lectura de algo que escribió la GPU vería datos viejos. Los arreglos definitivos quedan pendientes de un ADR.

## Para más resolución

La GPU real gasta ~15 ms por cuadro a 1×, la mitad del presupuesto de 33 ms de un juego a 30 FPS. Antes de subir la resolución hay que saber qué parte de ese tiempo crece con los píxeles.
