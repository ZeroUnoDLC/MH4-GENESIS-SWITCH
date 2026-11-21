# Sprint 2 · El código del juego dentro del híbrido

**Estado al 22 de noviembre de 2026.** El sprint 1 cerró con la ruta híbrida ([ADR 001](../decisions/ADR-001-base-de-integracion.md)): Dekopon conserva su sistema y sólo cambia la CPU por el backend recompilado. En Switch, E13 y E14 dieron la misma salida y la misma traza que Dynarmic. El objetivo de este sprint es G08 del plan: cargar la revisión privada del director, iniciar servicios, abrir la RomFS y llegar al primer cuadro, o al primer error reproducible, con el código del juego traducido. **El bloqueo es S2-01**: sin una copia descifrada y la actualización no se puede empezar S2-03. Mientras tanto avanzan S2-07 y S2-08, que no necesitan el juego.

## Encargo para copiar ahora

> **Director, S2-01.** Descifra en la consola de origen el juego base EUR y vuelca la actualización v1.1.0 (title `0004000E00126100`). Comprueba el `.3ds` con `.venv\Scripts\python.exe tools\rom_info.py <archivo>`: debe salir `"encrypted": false` y `"truncated": false`. Guarda los archivos fuera del repositorio. A Git sólo van la región, la versión y el resultado de la comprobación.
>
> **Agente, S2-07 y S2-08.** Trabaja en D:\PERSONAL\MH4 GENESIS y toma una sola tarea de la cola. Lee `docs/architecture/g06-backend-recompilado.md` y `docs/platform/memoria-horizon.md`. Cambia sólo `runtime/dekopon/`. Comprueba en hardware que `svc_test` sigue dando las 15 líneas de E10 con `--cpu recomp`. Registra el resultado en `docs/EXPERIMENTOS.md`.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S2-01 · hecha | Director | — | E17: par EUR completo de la propia consola, guardado fuera de Git. Base `0004000000126100` (`CTR-P-BFGP`): el primer volcado no arrancaba en Azahar; el segundo, de 4 GiB sin recortar, sí arranca. Hay que recortarlo si la SD es FAT32. Actualización `0004000E00126100` v1.1.0 (1040), un CIA de 2 contenidos, descifrado y completo, descargado en la 3DS del director y volcado desde ella. El primer CIA revisado era la actualización USA v1.3.0 y se descartó. |
| S2-02 · hecha (E19) | Director + agente | S2-01, E11 | G03 física según la [ficha](../testing/g03-control-dekopon.md): Dekopon original (`3ae817b7…`) con el juego, arranque, aldea y menú de equipo. Es el control con el que se comparará el híbrido. |
| **S2-03 · lista** | Agente | S2-01 | Traducir la revisión del director con `tools/recompile.py` de upstream (`68251476`) en `private/`. Registrar funciones, instrucciones, trampas y problemas del informe. El C generado no entra en Git. |
| S2-04 · espera S2-03 | Agente | S2-03 | Enlazar el código del juego en un NRO de `dekopon-g06`. Medir el tiempo de compilación, el tamaño del NRO y de sus secciones, la memoria al arrancar y los límites del enlazador (riesgo «Compilación cruzada»). |
| S2-05 · hecha; decisión tomada | Agente → decisión del director | S2-03, E10 | E20: del arranque a la creación de personaje se ejecutan 0 funciones no traducidas, y los logs de recomp y JIT son idénticos. **2026-11-22, el director decide mantener el modo estricto** (decisión A de G06) para S2-06. El intérprete de respaldo se reabre si una misión ejecuta código no traducido, cosa que se comprueba antes en el runner de PC. |
| S2-06 · espera S2-04 y S2-05 | Integrador + director | S2-02, S2-04, S2-05 | G08: el juego en el híbrido, en modo aplicación, hasta el primer cuadro o el primer error reproducible. Entregar la traza SVC por hilo y compararla con el control de S2-02. |
| S2-10 · lista | Agente | E19 | Medidor en `runtime/dekopon`, porque Dekopon sólo muestra FPS presentados (E19). Debe dar cada segundo la velocidad de emulación (tiempo emulado frente a tiempo real) y los cuadros que el juego entrega a GSP. Así, el mismo NRO con `--cpu jit` y con `--cpu recomp` permite comparar la velocidad y saber si el límite está en la CPU o en la GPU. Es la base para el objetivo de 30 FPS a 1× (sección 19 del plan) antes de cualquier aumento de resolución. |
| S2-07 · verificada en hardware | Agente | E13 | E16: con `--exit`, Dekopon sale por su cierre normal cuando el invitado llama a `svcExitProcess`, vuelve solo a hbmenu sin error y nxlink termina por sí mismo. |
| S2-08 · verificada en hardware | Agente | E15 | E16: las pilas de fibra tienen una página de guarda (`rc=0x0`) y `svc_test` sigue dando la salida de E10. No se provocó ningún desbordamiento real. |
| S2-09 · espera S2-01 | Director | S2-01 | La parte de guardado de G07: copia desechable de la partida, recarga en Dekopon y comparación de la carpeta de guardado y de extdata antes y después. |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 1](SPRINT-01.md) · [Plan maestro](../PLAN.md)
