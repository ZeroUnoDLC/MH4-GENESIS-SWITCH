# Sprint 4 · 2× a 30 FPS parejos

**Estado al 24 de noviembre de 2026.** El [sprint 3](SPRINT-03.md) cerró con el juego a tiempo real a 1× y 30 cuadros parejos en la aldea y en el mapa grande: CPU emulada al 100 % y tope del propio juego en 29,92 FPS (E52, E53). Lo que se sabe de la GPU al subir la resolución:
- **GPU real por cuadro en el punto fijo del mapa grande:** ~20 ms a 1×, ~36 a 2× y ~65 a 3×. La aldea pesa más: ~27, ~44 y ~71 (E51, E52).
- **La pantalla de arriba** se lleva el ~80 % a 3×. De su tiempo, ~24 ms en la aldea (~14 en el punto fijo) no dependen de la resolución (E52).
- **El *geometry shader* de cuaterniones** explica un tercio de esa parte fija, pero quitarlo cambia el sombreado del arma, así que queda encendido (E53).
- **La pantalla de abajo** se dibuja a la misma escala que la de arriba y cuesta ~8–9 ms por cuadro a 3× (E52).

**Objetivo del sprint:**
- **2× a 30 FPS parejos**, a tiempo real, en la aldea y en el mapa grande, sin cambios visibles en la pantalla de arriba. Es el paso intermedio hacia 3×, la meta del director.
- **Lo pendiente de 1×:** la tercera pasada de nivel 7, G09 y los modelos que aparecen tarde.
- **Al final**, el NRO de producción, que se lanza sin la PC.

## Encargo para copiar ahora

> **Director + agente.** S4-01 con el NRO del perfilador de S4-01 y `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100 --ab 30 --ab-states 100/29.92/1/1/0,100/29.92/1/1/1`. Cada 30 s, la pantalla de abajo alterna entre la escala de la de arriba y la escala 1 (`b1=` en la línea `perf`). El director, quieto y mirando hacia el mismo lado:
> 1. **Aldea:** 2 min a 2× y 2 min a 3×; vuelve a "Native (1x)".
> 2. **Punto fijo** del mapa grande: 2 min a 2× y 2 min a 3×; "Native (1x)" antes de salir.
>
> El director anota si la pantalla de abajo se ve peor cuando está a escala 1, y si la de arriba cambia.
>
> **Director.** Mientras tanto, se juega y se mide con el NRO de S3-12: `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100`. Esas sesiones dan la tercera pasada de nivel 7 (aldea y una misión) y la lista de G09 (S3-04).
>
> Cada NRO que se le envía al director trae las últimas mejoras y los instrumentos; el de producción se arma al final. Las mediciones de GPU usan el NRO del perfilador (`PROF=1`): `mh4g-gpu` y `mh4g-gpu-rt`, cada 10 s, ya en la escala de 614,4 MHz. A 2× y 3×, la GPU es el límite, así que los FPS también miden su costo.
>
> **Envío.** `nxlink -a <IP> -s --args "<ruta del .3ds> --cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100" dekopon-game.nro` ([lanzamiento](../testing/lanzamiento-remoto.md)). El NRO siempre se llama `dekopon-game.nro`, así que pisa al anterior en la SD.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S4-01 · en curso | Agente + director | E52 | **La pantalla de abajo a escala 1.** A 2× y 3×, Dekopon escala todos los destinos de dibujo: `GetFramebufferSurfaces` les da a todos `resolution_scale_factor`. `0006` les da escala 1 a los de la pantalla de abajo, que se reconocen por su tamaño (240×320, y 248×328 en las pasadas con borde), con `VideoCore::mh4g_bottom_1x` (`--bottom-1x`, y un quinto campo en `--ab-states`). Las superficies ya tienen su propia escala, y la copia a la pantalla toma la de su origen. Criterio: en `mh4g-gpu-rt`, la pantalla de abajo vuelve a ~1 ms por cuadro a 2× y 3×; la de arriba no cambia, y la de abajo se ve bien en el tamaño en que Dekopon la muestra. |
| S4-02 · pendiente | Agente + director | E52, E53 | **El resto del costo fijo de la pantalla de arriba**: ~16 ms en la aldea y ~9 en el punto fijo, sin contar el *geometry shader*. Son ~7,5 pasadas y ~850 dibujos por cuadro. Medir con el perfilador qué parte es cambiar de pasada, qué parte vértices y qué parte estado, antes de proponer un cambio. |
| S4-03 · pendiente | Agente | S3-12 | **Un *geometry shader* más barato que conserve el sombreado.** Revisar qué genera `GenerateFixedGeometryShader` (qué variables copia, el recorte) y si se puede adelgazar sin perder la corrección de signo de los cuaterniones. Criterio: el sombreado del arma igual que con el actual y menos ms a 3×. |
| S4-04 · pendiente | Agente + director | S4-01 | **2× a 30 parejos.** Sesión a 2× en la aldea, en el punto fijo y jugando, con el ritmo de E52. Criterio: ≥ 99 % de velocidad, ≥ 95 % de cuadros de 2 VBlanks y p99 ≤ 40 ms, sin cambios visibles en la pantalla de arriba. |
| S3-03 · falta una pasada | Director | — | **Nivel 7, tercera pasada:** la aldea y una misión, jugando con el NRO vigente. Las dos primeras están en E50 y E53. |
| S3-04 · lista | Director | — | **G09 y nivel 5:** menú → aldea → equipo → cacería con un monstruo → recompensa → guardado → reinicio, conservando el inventario y el avance; además, una derrota, un cambio de área, el modo TV y el audio. Guardar antes una copia de la partida y de extdata fuera de la consola. |
| S3-08 · pendiente | Agente + director | — | **Modelos invisibles y parpadeos** con shaders asíncronos (E50, E53). Reproducir con la caché de pipelines vacía en una escena conocida y medir cuánto tardan esos pipelines. Una alternativa a evaluar es esperar el pipeline hasta un tope. |
| S3-07 · palancas | Agente | — | **Cargas de zona** (E50), cuando importen: una caché del listado de carpetas para `OpenDirectory`, y decodificar texturas en paralelo. |
| S3-05 · al final | Agente | Todo lo demás | **NRO de producción:** el ritmo de E52, la GPU y los shaders asíncronos por defecto, para lanzarlo desde hbmenu. El rendimiento se guarda en un archivo de la SD. |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 3](SPRINT-03.md) · [Plan maestro](../PLAN.md)
