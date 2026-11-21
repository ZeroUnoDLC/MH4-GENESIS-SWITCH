# Sprint 1 · Del resultado de escritorio a una prueba en Switch 1

**Estado al 20 de noviembre de 2026.** G01 está verificada en esta máquina. G02a está verificada por compilación cruzada (E05). G02b está verificada en hardware en portátil (E06). G02c (E07) permite lanzar el NRO desde el PC y leer su salida allí mismo. G05 (E09) ejecutó en Switch código emitido por MH4UltimateDC, sin intérprete. G04 (E10) dejó la referencia de PC para `svc_test`. La compilación de G03 está verificada (E11). G06 está verificada (E13 y E14): el código traducido corre dentro de Dekopon en Switch con la misma salida y la misma traza de SVC que el JIT, también en accesos que cruzan una página. G07 (E15) midió la memoria: el modelo plano de `native` no cabe tal cual en un homebrew de Switch. Quedan la decisión de fin de sprint, el guardado de G07 y la parte física de G03, que necesita la copia descifrada del director. El objetivo de la semana es producir evidencia que permita decidir cómo integrar CPU y servicios.

## Encargo para copiar ahora

> **Director, G03 física.** Sigue docs/testing/g03-control-dekopon.md con tu copia de MH4U: NRO `3ae817b7…`, hbmenu abierto con R desde un juego y modo portátil. Trae el resultado de cada paso y, si hay un crash, el informe de Atmosphère.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| G01 · verificada | Agente de pruebas | Ninguna | E01–E03 registran 14 comprobaciones, dos rutinas traducidas y diez pruebas upstream. E08 lo repitió con `.local/tools`, `.venv` y `upstream/` dentro del proyecto. Repetir al cambiar el contrato o el entorno. |
| G02a · verificada (compilación cruzada) | Agente económico de build | G01 | E05: NRO de 215 237 bytes con SHA-256 `bfccc891…0d7bf9`, devkitA64 r29.2 y libnx 4.12.0 en un contenedor fijado por digest. Un build limpio en la misma ruta es idéntico byte a byte. |
| G02b · verificada en portátil, dock diferido | Director, 5–10 minutos por modo | G02a | E06: Switch OLED con hbmenu 3.6.0 abierto desde el Álbum. 14 comprobaciones y cero fallos en portátil, lanzado con nxlink, y + vuelve a hbmenu. El dock queda para la primera prueba gráfica o de rendimiento, porque la sonda no ejercita GPU ni salida de vídeo. |
| G02c · verificada en hardware | Agente económico de build + director | G02b | E07: con `nxlink -s` la línea JSON 14/0 llega al PC y la app vuelve sola a hbmenu. El lanzamiento manual no cambia. Se corrigió un fatal 2168-0002 al salir, localizado con el crash report simbolizado. |
| G04 · verificada en PC | Agente económico de pruebas | G01, Linux con LLVM o equivalente | E10: `test_port.py` con 74 aprobadas y 1 omitida, que necesita el juego. `svc_test` da la misma salida con JIT y con recomp (15 líneas, mismo SHA-256), el fallback intencionado pasa y las trazas SVC coinciden hilo por hilo. Registros en `artifacts/G04-20261120/`. |
| **G03 · compilación verificada, prueba física bloqueada** | Agente de plataforma + director | Fuentes fijadas, NXVK y consola para parte física | E11: NXVK `a5841f80` (`libnvk.a` `684b8d8d…`) y Dekopon `dfba28f5` con LSFG desactivado. NRO reproducible `3ae817b7…d442`, con mapa de enlace. E12: el NRO arranca en la consola, pero el volcado del director (EUR) está cifrado y Dekopon no lo lista. Falta un volcado descifrado para seguir la [ficha](../testing/g03-control-dekopon.md). |
| G05 · verificada en hardware | Integrador económico | G02a/b y E02 | E09: el C emitido y `rc_dll.c` enlazados estáticamente dan 42 y 45 en PC y en Switch, con salida idéntica. Cada función traducida corre una vez según `RC_CALL_COUNTS`, el fallback queda en 0 y el destino ausente a propósito suma 1 al contador. [Fixture](../recompilation/fixture-estatico.md) |
| G06 · verificada en hardware | Integrador + revisor independiente | G03, G04 y G05 | E13: el backend recompilado de upstream corre dentro de Dekopon en Switch (CPU factory, 4 hilos en fibras, SVC). La salida de `svc_test` es idéntica a la de PC, y la traza de 73 SVC es idéntica a la de Dynarmic, hilo por hilo, sin ninguna diferencia. E14 (G06b): `page_test` cruza páginas con LDR/STR, LDRH/STRH, LDRD/STRD, LDM/STM y VLDR/VSTR, y da la misma salida en PC y en Switch con los dos backends. [Diseño](../architecture/g06-backend-recompilado.md) |
| G07 · memoria verificada en hardware; falta el guardado | Agente de plataforma | G02b | E15: la reserva de 4 GiB cabe, pero comprometer bajo demanda (`svcMapPhysicalMemory`) falla con `InvalidState` en los dos modos. Ese es el primer contrato incompatible del modelo plano de `native`. La alternativa es una ventana de 2 GiB con memoria del heap. Modo aplicación: 3189 MiB; applet: 394 MiB. El guardado espera una partida de prueba. [Tabla](../platform/memoria-horizon.md) |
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
