# ADR 001 · Base de integración para Switch 1

**Estado:** aceptada por el director el 2026-11-22, al cerrar el sprint 1. Sustituye a la propuesta del 2026-11-20.

**Contexto.** MH4UltimateDC `main` ofrece un backend recompilado que se puede comprobar en PC. Dekopon ya aporta una plataforma Switch con Vulkan/NXVK, audio y controles. La rama `native` de MH4UltimateDC desarrolla un runtime independiente, con otras hipótesis de memoria y de plataforma. El sprint 1 tenía que comparar las dos rutas con el mismo programa, el mismo guion de servicios y una medida de memoria en hardware.

**Decisión.** La ruta de producción es la **híbrida**: Dekopon (`dfba28f5`) conserva su único `Core::System` (kernel, reloj, memoria paginada, servicios, GPU, audio y entrada) y sólo cambia el ejecutor de CPU, que pasa a ser el backend recompilado de MH4UltimateDC `main` (`68251476`). Se integra según el [diseño de G06](../architecture/g06-backend-recompilado.md): dos ganchos en el núcleo, el backend adaptado a Horizon y el código enlazado estáticamente. La rama `native` queda como fuente de componentes y pruebas (comparadores de IPC, servicios y casos sintéticos) que se incorporan uno a uno cuando superan una comparación A/B, como prevé el plan.

**Evidencia.**

| Experimento | Resultado |
|---|---|
| E10 (G04) | En PC, `svc_test` produce la misma salida con JIT y con recomp. `test_port.py`: 74 aprobadas y 1 omitida, la que necesita el juego. |
| E13 (G06) | En Switch, el backend recompilado dentro de Dekopon da la salida de PC. La traza de 73 SVC en 4 hilos (registros incluidos) es idéntica a la de Dynarmic, sin ninguna diferencia. |
| E14 (G06b) | Los accesos que cruzan una página dan el mismo resultado en las cuatro combinaciones: PC y Switch, cada una con JIT y con recomp. |
| E11 y E12 (G03) | El NRO de control de Dekopon compila de forma reproducible y arranca en la consola. |
| E15 (G07) | El modelo plano de `native` no cabe tal cual en un homebrew. Reservar 4 GiB es posible, pero comprometer bajo demanda (`svcMapPhysicalMemory`) falla con `InvalidState`. La alternativa es una ventana de 2 GiB con memoria del heap y comprobación de límites. El presupuesto exige modo aplicación (3189 MiB; en applet, 394). |

**Alternativas descartadas.**
- **`native` como base:** tendría que cambiar su contrato de memoria (E15) y portar presentación, audio y entrada a Horizon. Upstream no tiene soporte para Switch, y la capa de memoria sólo está probada en Linux.
- **Dekopon puro optimizado:** sirve de control físico, pero conserva la CPU emulada.
- **Rehacer kernel, audio y GPU en paralelo:** se perdería la referencia que permite localizar la primera divergencia.

**Consecuencias.**
- El runtime depende del núcleo de Azahar en la versión de Dekopon y de los dos parches de `runtime/dekopon/patches`.
- En el modo estricto (decisión A de G06), todas las funciones que ejecute el juego tienen que estar traducidas. Si no lo están, hay que volver a compilar un intérprete de respaldo.
- Para cargar el juego (G08) hacen falta un volcado descifrado del director y la actualización correspondiente (EUR v1.1.0 según upstream).

**Condiciones de revisión.** La decisión se reabre si ocurre alguno de estos casos:
1. `native` incorpora un modo paginado, o una ventana acotada de 2 GiB o menos, además de una presentación para Horizon, y reproduce la misma primera misión y el mismo guardado en PC.
2. El híbrido no alcanza el objetivo de rendimiento en la primera escena medida, y el perfil atribuye el déficit al coste fijo del núcleo de Azahar (riesgo «Rendimiento» del plan).
3. La integración exige más de dos planificadores, o cambiar la representación de memoria de Dekopon (riesgo «Acoplamiento Azahar»).

[Evidencia de MH4UltimateDC](../research/mh4ultimatedc.md) · [Evidencia de Dekopon](../research/dekopon-azahar.md) · [Experimentos](../EXPERIMENTOS.md)
