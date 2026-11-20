# MH4 Genesis

Proyecto de port progresivo de Monster Hunter 4 Ultimate a Nintendo Switch 1. El objetivo inicial es ejecutar una cacería a 30 FPS estables, a resolución interna original y frecuencias normales. La revisión inicial de las fuentes se realizó el 19 de noviembre de 2026. El relevo para ejecución se preparó el 20 de noviembre.

**Empieza por el [primer sprint](docs/roadmap/SPRINT-01.md).** G01 ya pasó en Windows. G02a produjo el NRO sintético por compilación cruzada (E05). El director lo prueba ahora en la consola (G02b). La siguiente tarea para un agente es G04.

| Para qué | Documento |
|---|---|
| Decidir arquitectura, prioridades, riesgos y criterios de éxito | [Plan maestro en 20 secciones](docs/PLAN.md) |
| Asignar trabajo con el mínimo contexto | [Sprint y encargos copiables](docs/roadmap/SPRINT-01.md) |
| Ver lo probado y lo pendiente | [Registro de experimentos](docs/EXPERIMENTOS.md) |
| Repetir los comandos o preparar un entorno | [Primeras 72 horas](docs/integration/arranque.md) y [sonda](docs/integration/sonda.md) |
| Inspeccionar hechos por revisión | [MH4UltimateDC](docs/research/mh4ultimatedc.md) y [Dekopon/Azahar](docs/research/dekopon-azahar.md) |

La carpeta contiene una sonda de ABI, un ensayo del emisor real y una utilidad para resumir tiempos de cuadro. La ejecución de MH4U en Switch, el rendimiento, la estabilidad y la independencia del intérprete siguen pendientes.
