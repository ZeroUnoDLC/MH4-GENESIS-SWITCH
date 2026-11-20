# Sprint 1 · Del resultado de escritorio a una prueba en Switch 1

**Estado al 20 de noviembre de 2026.** G01 está verificada en esta máquina. Primera asignación: **G02a**. Mientras el director prepara la prueba física, otro ejecutor puede tomar **G04**. Con un solo agente, ejecutar G02a y luego G04. El objetivo de la semana es producir evidencia que permita decidir cómo integrar CPU y servicios. El resultado mínimo es el NRO sintético verificado o un fallo de empaquetado localizado con un comando reproducible.

## Encargo para copiar ahora

> Trabaja en D:\PERSONAL\MH4 GENESIS. Toma sólo G02a del archivo docs/roadmap/SPRINT-01.md. Lee docs/integration/sonda.md y CMakeLists.txt. Comprueba si ya está disponible el entorno de devkitPro o el motor Docker. Compila la sonda existente para Switch 1. Entrega el NRO, el SHA-256, las versiones del toolchain y el comando exacto. Si el enlace falla, conserva el primer error y el comando que lo reproduce. Registra el resultado en docs/EXPERIMENTOS.md. La sesión termina con esa entrega. El director se encargará de probarla en consola.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| G01 · verificada | Agente de pruebas | Ninguna | E01–E03 registran 14 comprobaciones, dos rutinas traducidas y diez pruebas upstream. Repetir al cambiar el contrato o el entorno. |
| **G02a · lista** | Agente económico de build | G01 | Aplicar el encargo anterior. Un ELF o EXE sin NRO deja la tarea abierta. |
| G02b · espera NRO | Director, 5–10 minutos por modo | G02a | Abrir el NRO en hbmenu, anotar hash, versión, modo de lanzamiento, resultado en portátil y dock. Debe informar 14 comprobaciones, cero fallos y salir con +. |
| **G04 · lista** | Agente económico de pruebas | G01, Linux con LLVM o equivalente | Seguir el apartado 3 de arranque.md en un checkout fijado. Entregar salida completa de los casos ejecutados de test_port.py, incluidos los comparadores JIT/recomp y los skips. Aceptar con salida svc_test idéntica en ambos backends y caso de fallback intencionado aprobado. |
| G03 · lista, secundaria | Agente de plataforma + director | Fuentes fijadas, NXVK y consola para parte física | Compilar Dekopon con LSFG deshabilitado. Registrar SHA del driver realmente enlazado, mapa y NRO. Ejecutar menú de equipo en el original con una copia privada compatible. Separar resultado del enlace y resultado físico. |
| G05 · espera | Integrador económico | G02a/b y E02 | Enlazar en el NRO el C emitido para las dos funciones y la tabla RHost existente. Registrar valores 42 y 45 y cero destinos ausentes en consola. Un destino deliberadamente ausente debe quedar visible en el contador de diagnóstico. |
| G06 · espera | Integrador + revisor independiente | G03, G04 y G05 | Adaptar la selección de CPU de Dekopon, dos fibras y SVC. Contrastar con el control PC, registrar primera diferencia y probar un acceso que cruce una página. |
| G07 · espera hardware | Agente de plataforma | G02b | Medir reserva virtual versus memoria comprometida para native y contrastar la semántica del guardado en una copia de prueba. Adjuntar cifras y primer contrato incompatible. |
| Decisión de fin de sprint | Director y arquitecto si procede | Evidencia de G06 y G07 | Completar ADR 001 con ruta elegida, evidencia y condición de reversión. Si queda una incógnita, asignar el experimento discriminante más pequeño. |

## Encargos posteriores

Asignar una sola fila cada vez. Las siguientes instrucciones pueden copiarse detrás de «Trabaja en la raíz del proyecto y toma sólo esta tarea».

- **G04.** «Lee docs/integration/arranque.md, apartado 3, y el archivo test_port.py del upstream fijado. Construye el runner y ejecuta el diferencial. Devuelve revisiones, comandos, casos ejecutados, omitidos y primera divergencia. Si pasan, registra el último mensaje de svc_test en ambos backends».
- **G03.** «Lee el apartado Qué compilar de docs/research/dekopon-azahar.md. Comprueba el gitlink ausente de NXVK y fija el checkout independiente. Entrega el primer enlace reproducible y el hash del NRO, o la dependencia exacta que lo bloquea. Prepara una ficha breve de prueba del menú de equipo para el director».
- **G05.** «Parte de tools/recomp_probe.py, tools/recomp_probe.c y el target NRO de G02a. Añade un target de fixture estático con el mismo contrato de upstream. Demuestra en la salida qué rutinas se despacharon y si hubo fallback. Mantén independiente la sonda básica».
- **G06.** «Lee la fila de ABI y fibras en los dos informes de investigación y los resultados G04/G05. Introduce sólo el cambio de integración necesario para svc_test. Devuelve traza por hilo, SVC, contadores de backend y primer desacuerdo reproducible».
- **G07.** «Lee docs/native/STATUS.md en el SHA fijado de native. Ejecuta un microensayo de reserva y compromiso en la consola y separa el resultado sintético del estado del guardado real. Devuelve una tabla breve con lo que cabe, lo que falla y el coste de adaptar cada contrato».

## Uso del presupuesto de modelos

El ejecutor económico recibe una tarea, las rutas relevantes y su aceptación. El revisor económico recibe el diff y la prueba que puede refutarlo. Usar el modelo de arquitectura para decidir entre dos diseños que cambien más de un módulo, o cuando persista una divergencia identificada después de dos hipótesis técnicamente distintas. El paquete de escalado contiene el caso mínimo, los dos resultados, el contrato afectado y la decisión solicitada. Una instalación fallida, una ruta mal resuelta o un log incompleto corresponde inicialmente al ejecutor.

Al cerrar cada encargo, actualizar su estado y una línea en EXPERIMENTOS.md. Para la siguiente sesión bastan esta tabla y la última entrada. [Comandos](../integration/arranque.md) · [Experimentos](../EXPERIMENTOS.md) · [Decisión abierta](../decisions/ADR-001-base-de-integracion.md) · [Plan maestro](../PLAN.md)
