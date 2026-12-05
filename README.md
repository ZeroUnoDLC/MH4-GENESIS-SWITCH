# MH4 Genesis

Proyecto de port progresivo de Monster Hunter 4 Ultimate a Nintendo Switch 1. El objetivo inicial es ejecutar una cacería a 30 FPS estables, a resolución interna original y frecuencias normales. La revisión inicial de las fuentes se realizó el 19 de noviembre de 2026. El relevo para ejecución se preparó el 20 de noviembre.

**28 de noviembre: el sprint 5 cierra y la ruta pasa al runtime nativo** ([revisión de ADR 004](docs/decisions/ADR-004-ruta-hibrido-luego-nativo.md)). El estado final del híbrido y lo pendiente están en el [cierre del sprint 5](docs/roadmap/SPRINT-05.md#cierre-28-de-noviembre). **29 de noviembre:** el runtime nativo corre MH4 en la consola sin imagen, y G1 da las mismas trazas que la PC (E92). El [sprint 7](docs/roadmap/SPRINT-07.md) porta el *renderer* de 4u-native (N2, [ADR 005](docs/decisions/ADR-005-port-runtime-nativo-horizon.md)). Ese mismo día **el runtime nativo dibuja el título en la consola** con ese *renderer*, presentado sobre VI con NXVK (E97, E98). En la aldea a 3×, la GPU cuesta casi lo mismo que en el híbrido, y el juego va a 14–18 cuadros/s, limitado por la CPU (E102, E104). El [sprint 6](docs/roadmap/SPRINT-06.md) hizo la capa de plataforma, y [native en Horizon](docs/research/native-en-horizon.md) reúne lo que el runtime le pide a la Switch. Lo que sigue describe el híbrido.

**Sprint 5 ([fila de cada tarea](docs/roadmap/SPRINT-05.md)).** La ruta es **híbrida** ([ADR 001](docs/decisions/ADR-001-base-de-integracion.md), revisada el 26 de noviembre): Dekopon conserva su sistema y sólo cambia la CPU por el código del juego traducido por MH4UltimateDC. Este es el estado al 26 de noviembre de 2026:
- **El juego corre en la Switch:** arranque, aldea, menús, guardado y misiones. Lo hace con las 40 562 funciones traducidas y sin paradas del modo estricto (G08, E22; E41).
- **A 2×, 30 cuadros parejos** en la aldea quieta, en el punto fijo del mapa grande y peleando con un monstruo grande (E60, E61). Lo logran la multiplicación `fmulz` en los *shaders* de vértices (E56, E57) y la iluminación por fragmento sin *geometry shader* (E59). Caminando por la aldea, algunas vistas todavía se pasan.
- **Hacia 3×:** un cuadro de la aldea cuesta 57 ms de GPU, y 30 parejos piden 33. El costo es por píxel: geometría iluminada, postproceso y partículas (E62–E65). El sprint 5 compara los *renderers* y ataca ese costo.

<details><summary>Estado al 24 de noviembre</summary>

- **A 1×, tiempo real con 30 cuadros parejos** en la aldea y en el mapa grande. Lo logran la CPU emulada al 100 % y el tope de FPS del propio juego en 29,92, a través de sus puntos de enganche (E52, E53; [4u-native](docs/research/4u-native.md)). Jugando, el p99 es de 38 ms.
- **Hacia 3×:** a 3×, un cuadro del mapa grande cuesta ~65 ms de GPU, y buena parte no depende de la resolución (E51–E53).

</details>

<details><summary>Estado al 23 de noviembre</summary>

- **Rendimiento a 1×:** la aldea va a ~29–30 FPS a velocidad completa, gracias a la GPU asíncrona con su sincronización ([ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md)) y a los flags sólo donde se leen (S2-14). Las misiones van a velocidad completa la mayor parte del tiempo, y ya no hay congelamientos por shaders nuevos (S2-24).
- **Siguientes límites:** la CPU del juego en los mapas grandes (~84 % de velocidad, [ADR 003](docs/decisions/ADR-003-fastmem-codigo-traducido.md)), los congelamientos al cargar una zona, y medir cómo escala la GPU antes de subir la resolución.

</details>

El NRO se lanza desde el PC con [nxlink](docs/testing/lanzamiento-remoto.md). Lo que contiene código o datos del juego se queda en el equipo del director.

| Para qué | Documento |
|---|---|
| Decidir arquitectura, prioridades, riesgos y criterios de éxito | [Plan maestro en 20 secciones](docs/PLAN.md) |
| Asignar trabajo con el mínimo contexto | [Sprint y encargos copiables](docs/roadmap/SPRINT-07.md) |
| Revisar decisiones de arquitectura | [ADR 001](docs/decisions/ADR-001-base-de-integracion.md), [ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md), [ADR 003](docs/decisions/ADR-003-fastmem-codigo-traducido.md), [ADR 004](docs/decisions/ADR-004-ruta-hibrido-luego-nativo.md) y [ADR 005](docs/decisions/ADR-005-port-runtime-nativo-horizon.md) |
| Comparar rendimiento | [La aldea, escena de referencia](docs/performance/aldea.md) |
| Ver lo probado y lo pendiente | [Registro de experimentos](docs/EXPERIMENTOS.md) |
| Repetir los comandos o preparar un entorno | [Primeras 72 horas](docs/integration/arranque.md) y [sonda](docs/integration/sonda.md) |
| Inspeccionar hechos por revisión | [MH4UltimateDC](docs/research/mh4ultimatedc.md), [Dekopon/Azahar](docs/research/dekopon-azahar.md) y [native en Horizon](docs/research/native-en-horizon.md) |

`tools/` reúne el build del híbrido (`g06_hybrid.sh`), los generadores de los parches de `runtime/dekopon/patches` y las utilidades de análisis de los logs (`zone_report.py`, `wait_report.py`, `frame_times.py`). Siguen pendientes la ruta jugable completa con guardado recargable, el rendimiento medido por percentiles, la estabilidad en sesiones largas y la independencia de Azahar.

## Licencia

El código de este repositorio se distribuye bajo la GNU General Public License, versión 3 o cualquier versión posterior (GPL-3.0-or-later). El texto completo está en [LICENSE](LICENSE). Los parches de `runtime/` modifican proyectos de terceros, como MH4UltimateDC, Dekopon y NXVK, y respetan sus licencias y avisos. El detalle está en la sección 18 del [plan](docs/PLAN.md).

El repositorio no incluye código, datos ni recursos del juego. Cada usuario aporta su propia copia. Es un proyecto no oficial, sin relación con Nintendo ni con Capcom.
