# Registro de experimentos

## Línea base entregada al sprint 1

| ID | Entrada y entorno | Resultado observado | Qué queda por validar |
|---|---|---|---|
| E01 | Sonda propia de C11 en Windows x64, CMake 3.31.6, Ninja 1.11.1 y Zig 0.14.1. Build Release. | CTest 1/1. La sonda informó 14 comprobaciones y cero fallos. SHA-256 del ejecutable local: `6068a95c68e5aa600e140d015fe81e7cd8ca9f48cc28c87e512a0dc2a6d432d4`. | Repetición en NRO portátil y dock. |
| E02 | Dos funciones originales de suma ARM y Thumb, emisor MH4UltimateDC `68251476`, RHost/RCtx y tabla de upstream, compilador host Zig. | `recomp_probe PASS arm=42 thumb=45 fallback=0`. El C generado enlazó con el despacho real y ambas funciones retornaron al PC esperado. | Código AArch64 en Horizon, SVC, fibras y juego completo. |
| E03 | pytest sobre `test_build_function_table.py`, `test_codebin2elf.py` y `test_compare_svc_traces.py` del mismo upstream. Python 3.13.9. | 10 pruebas aprobadas. La ejecución usó un directorio temporal propio para pytest. | Runner diferencial de Azahar y programa multihilo de G04. |
| E04 | Intervalos sintéticos 20, 40 y 60 ms en `tools/frame_times.py`. | Media 25 FPS, p95 60 ms y un intervalo mayor de 50 ms. | Captura de una escena real en Switch 1. |

Los [comandos reproducibles](integration/arranque.md) usan un checkout dentro de `upstream/`. La investigación anterior utilizó copias temporales fuera del proyecto. La revisión automática interrumpió un intento adicional de clonación en la carpeta por límite de uso. El checkout temporal permitió completar E02 y E03. Docker Desktop recibió una orden de inicio al preparar el relevo. Quedan pendientes la comprobación del motor y del toolchain, el empaquetado del NRO y la prueba física.

## Formato de la próxima entrada

Indicar tarea, fecha, responsable, SHA de las fuentes, build/configuración, aparato o entorno, comando exacto, entrada, salida esperada, salida observada, ubicación de los artefactos privados y siguiente decisión. Para un fallo de hardware registrar también el último evento, la posibilidad de repetirlo y el hash del NRO que recibió el operador.
