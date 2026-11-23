# MH4 Genesis

Proyecto de port progresivo de Monster Hunter 4 Ultimate a Nintendo Switch 1. El objetivo inicial es ejecutar una cacería a 30 FPS estables, a resolución interna original y frecuencias normales. La revisión inicial de las fuentes se realizó el 19 de noviembre de 2026. El relevo para ejecución se preparó el 20 de noviembre.

**Empieza por el [sprint 3](docs/roadmap/SPRINT-03.md).** La ruta es **híbrida** ([ADR 001](docs/decisions/ADR-001-base-de-integracion.md)): Dekopon conserva su sistema y sólo cambia la CPU por el código del juego traducido por MH4UltimateDC. Este es el estado al 23 de noviembre de 2026:
- **El juego corre en la Switch:** arranque, aldea, menús, guardado y misiones. Lo hace con las 40 562 funciones traducidas y sin paradas del modo estricto (G08, E22; E41).
- **Rendimiento a 1×:** la aldea va a ~29–30 FPS a velocidad completa, gracias a la GPU asíncrona con su sincronización ([ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md)) y a los flags sólo donde se leen (S2-14). Las misiones van a velocidad completa la mayor parte del tiempo, y ya no hay congelamientos por shaders nuevos (S2-24).
- **Siguientes límites:** la CPU del juego en los mapas grandes (~84 % de velocidad, [ADR 003](docs/decisions/ADR-003-fastmem-codigo-traducido.md)), los congelamientos al cargar una zona, y medir cómo escala la GPU antes de subir la resolución.

El NRO se lanza desde el PC con [nxlink](docs/testing/lanzamiento-remoto.md). Lo que contiene código o datos del juego se queda en el equipo del director.

| Para qué | Documento |
|---|---|
| Decidir arquitectura, prioridades, riesgos y criterios de éxito | [Plan maestro en 20 secciones](docs/PLAN.md) |
| Asignar trabajo con el mínimo contexto | [Sprint y encargos copiables](docs/roadmap/SPRINT-03.md) |
| Revisar decisiones de arquitectura | [ADR 001](docs/decisions/ADR-001-base-de-integracion.md), [ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md) y [ADR 003](docs/decisions/ADR-003-fastmem-codigo-traducido.md) |
| Comparar rendimiento | [La aldea, escena de referencia](docs/performance/aldea.md) |
| Ver lo probado y lo pendiente | [Registro de experimentos](docs/EXPERIMENTOS.md) |
| Repetir los comandos o preparar un entorno | [Primeras 72 horas](docs/integration/arranque.md) y [sonda](docs/integration/sonda.md) |
| Inspeccionar hechos por revisión | [MH4UltimateDC](docs/research/mh4ultimatedc.md) y [Dekopon/Azahar](docs/research/dekopon-azahar.md) |

`tools/` reúne el build del híbrido (`g06_hybrid.sh`), los generadores de los parches de `runtime/dekopon/patches` y las utilidades de análisis de los logs (`zone_report.py`, `wait_report.py`, `frame_times.py`). Siguen pendientes la ruta jugable completa con guardado recargable, el rendimiento medido por percentiles, la estabilidad en sesiones largas y la independencia de Azahar.
