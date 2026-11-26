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

**Revisión del 2026-11-26** (el director preguntó si convenía pasar ya al desarrollo nativo). La decisión se mantiene; ninguna condición se cumple:
1. `native` no tiene commits desde el 6 de noviembre: ni ventana de memoria acotada ni presentación para Horizon.
2. Lo que hoy limita 2× y 3× es trabajo propio de la PICA (E62, E63): iluminación por fragmento, postproceso a pantalla completa y partículas. `native` también lo paga, porque su generador de *fragment shaders* es un port del de Azahar. Lo que sí era una decisión de diseño de Azahar, como el GS de cuaterniones, se resolvió dentro del híbrido (E59, E60). La sombra `Shadow2D` leída como imagen de almacenamiento es S4-06.
3. No hacen falta más planificadores ni otra representación de memoria.

**Lo que se conserva si algún día se migra:** el conocimiento del costo en la X1 y NVK, las optimizaciones de *shaders* (trasladables al generador de `native`), el código recompilado (el mismo recompilador) y las herramientas. Se pierde el pegamento con Dekopon (`runtime/dekopon/`).

**Señal pendiente:** según su CHANGELOG, 4u-native corre la aldea a 2× a 47–56 FPS en un teléfono con una GPU más débil que la X1. No es comparable: la GPU de mosaicos abarata las pasadas a pantalla completa, y su modo de una pantalla no dibuja la de abajo. Aun así, sugiere que su *renderer* tiene menos costo fijo. La tarea S4-07 lo mide en el mismo hardware. Si el *renderer* nativo cuesta claramente menos por cuadro (1,5× o más) en la misma escena y resolución, se reabre la condición 2.

**Resultado de S4-07** (E66 y E67, 26 de noviembre). Se midió en la laptop del director (RTX 5070 Laptop), con la misma escena, resolución y partida. Azahar 2126.1.1 y 4u-native 1.0.2 cuestan parecido:
- al mismo ritmo de cuadros, Azahar gasta lo mismo o menos GPU por cuadro en 4 de 5 escenas;
- el mejor caso del nativo (1,44×) lo favorece con más reloj.

No hay una ventaja estable de 1,5×, así que la condición 2 no se cumple y **la ruta híbrida queda confirmada**. El director cerró la prueba así. La medición tiene dos límites: el reloj de la GPU no estaba fijo, y Azahar no llega a cargar la GPU porque su CPU emulada ya va al máximo a velocidad normal. Si hiciera falta más certeza, el paso siguiente es fijar el reloj (`nvidia-smi -lgc`) y repetir la aldea a 6×.

[Evidencia de MH4UltimateDC](../research/mh4ultimatedc.md) · [Evidencia de Dekopon](../research/dekopon-azahar.md) · [Experimentos](../EXPERIMENTOS.md)
