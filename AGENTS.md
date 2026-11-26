# Trabajo en MH4 Genesis

1. Lee la fila activa en el [sprint vigente](docs/roadmap/SPRINT-05.md) y el último [experimento](docs/EXPERIMENTOS.md). Abre únicamente la sección técnica vinculada a tu tarea. Usa el plan completo para decisiones que afecten a más de un módulo.
2. Toma una tarea desbloqueada, declara el identificador y trabaja en una rama corta. Los encargos son independientes de la marca del modelo. Usa por defecto el modelo económico que tenga acceso al código y al compilador.
3. Fija revisión, configuración y entrada. Conserva los cambios de otros agentes. Ejecuta la prueba de aceptación y anota si se ejecutó en PC, en una compilación cruzada o en hardware. Un test omitido queda pendiente.
4. Entrega una nota de cinco líneas con tarea y estado, cambio, comando, resultado y siguiente dependencia. Si un fallo persiste, incluye primer error reproducible, versión y la hipótesis ya descartada. El revisor repite la prueba que distingue el cambio de la referencia.
5. Conserva en privado copias del título, actualizaciones, guardados, código generado del título, binarios privados y volcados. Usa datos sintéticos en pruebas compartidas. Consulta la sección 18 del [plan](docs/PLAN.md).
6. El director maneja la consola y aprueba cambios de arquitectura. Escala al arquitecto cuando cambiar la representación de memoria, el propietario de un servicio o el ABI altere a otros consumidores. Adjunta alternativas concretas, coste observado y prueba discriminante.

## Contexto persistente

El README es la puerta de entrada. El sprint contiene dependencias y estado. El registro de experimentos conserva comandos, resultados y fallos. Los informes de investigación citan revisión y fichero. Las decisiones usan `docs/decisions/ADR-NNN-<tema>.md` con estado, alternativas, evidencia, decisión y condición de revisión. El CHANGELOG conserva sólo cambios verificables.

Al aparecer entregables nuevos, colocar contratos en `docs/architecture/`, adaptaciones de hardware en `docs/platform/`, cambios del traductor en `docs/recompilation/` y casos de render en `docs/graphics/`. Usar `docs/performance/` para resúmenes con escena y percentiles, `docs/testing/` para protocolos y `docs/troubleshooting/` para fallos reproducibles. Crear cada documento cuando haya una decisión, prueba o incidencia que otro agente pueda reutilizar.
