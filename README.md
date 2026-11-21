# MH4 Genesis

Proyecto de port progresivo de Monster Hunter 4 Ultimate a Nintendo Switch 1. El objetivo inicial es ejecutar una cacería a 30 FPS estables, a resolución interna original y frecuencias normales. La revisión inicial de las fuentes se realizó el 19 de noviembre de 2026. El relevo para ejecución se preparó el 20 de noviembre.

**Empieza por el [primer sprint](docs/roadmap/SPRINT-01.md).** G01, G02 y G05 están verificadas. Hay una sonda de ABI y dos funciones traducidas por MH4UltimateDC que se ejecutan en Switch 1 con la misma salida que en PC (E06–E09). El NRO se lanza desde el PC con [nxlink](docs/testing/lanzamiento-remoto.md). G04 dejó en PC la referencia diferencial de `svc_test` (E10). El NRO de control de Dekopon compila de forma reproducible (E11). En G06 (E13 y E14), el backend recompilado corre dentro de Dekopon en Switch: hilos, llamadas al sistema, accesos que cruzan una página y salida son idénticos a los del JIT. G07 (E15) midió la memoria: modo aplicación con 3189 MiB, y el modelo plano de `native` no se puede usar tal cual. **Ruta elegida: híbrida** ([ADR 001](docs/decisions/ADR-001-base-de-integracion.md), 2026-11-22). El siguiente paso, cargar el juego, espera la copia descifrada del director.

| Para qué | Documento |
|---|---|
| Decidir arquitectura, prioridades, riesgos y criterios de éxito | [Plan maestro en 20 secciones](docs/PLAN.md) |
| Asignar trabajo con el mínimo contexto | [Sprint y encargos copiables](docs/roadmap/SPRINT-01.md) |
| Ver lo probado y lo pendiente | [Registro de experimentos](docs/EXPERIMENTOS.md) |
| Repetir los comandos o preparar un entorno | [Primeras 72 horas](docs/integration/arranque.md) y [sonda](docs/integration/sonda.md) |
| Inspeccionar hechos por revisión | [MH4UltimateDC](docs/research/mh4ultimatedc.md) y [Dekopon/Azahar](docs/research/dekopon-azahar.md) |

La carpeta contiene una sonda de ABI, un ensayo del emisor real, el fixture estático del recompilador y una utilidad para resumir tiempos de cuadro. Siguen pendientes la ejecución de MH4U en Switch, el rendimiento, la estabilidad y la independencia del intérprete.
