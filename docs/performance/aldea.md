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

| | E33 | E34 |
|---|---:|---:|
| Interruptores | `--async-gpu --flush-no-wait` | los mismos más `--dup-flush` |
| Cuadros del juego por segundo | 19,9 | **31,0** |
| Velocidad de emulación | 99 % | 105 % |
| GPU real (marcas de tiempo) | ~15 ms | ~15 ms |
| Hilo de GPU: trabajo | 24,7 ms | 24,5 ms |
| Hilo de GPU: espera a la GPU real | 25,4 ms | 0,18 ms |
| Hilo de emulación: espera en `SwapBuffers` | 30,9 ms | 4,9 ms |

Con los tres interruptores, el juego entrega un cuadro cada dos VBlanks, que es su ritmo de 30 FPS.

Los tres interruptores son experimentos del build del perfilador. `--flush-no-wait` es incorrecto en general, porque una lectura de algo que escribió la GPU vería datos viejos. Los arreglos definitivos quedan pendientes de un ADR.

## Para más resolución

La GPU real gasta ~15 ms por cuadro a 1×, la mitad del presupuesto de 33 ms de un juego a 30 FPS. Antes de subir la resolución hay que saber qué parte de ese tiempo crece con los píxeles.
