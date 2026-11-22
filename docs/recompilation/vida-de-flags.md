# Vida de los flags NZCV en el código traducido

S2-14, etapa 1 de la optimización del código traducido, aprobada por el director el 2026-11-22. Es un cambio del traductor de MH4UltimateDC `68251476`, en `runtime/dekopon/patches/0004-recomp-nzcv-liveness.patch` (sobre `tools/recompile.py`, `tools/recomp/emit.py`, `tools/recomp/gametest.py` y `tools/recomp/runtime/recomp.h`). Viene de E25: una función ARM de 5 instrucciones ejecutaba ~45 en AArch64, y 14 de ellas eran para calcular y guardar flags que nadie leía.

## Problema

Upstream guarda N, Z, C y V en variables locales y los escribe en el `RCtx` en cada llamada, retorno y punto de *yield*. Así quedan siempre vivos, y el compilador de C tiene que calcular los cuatro flags de cada instrucción que los modifica, aunque luego sólo se lea uno o ninguno.

## Diseño

**Análisis de vida por función** (`FunctionEmitter._liveness`). Hacia atrás sobre el grafo de instrucciones de la función, con máscaras N=8, Z=4, C=2 y V=1. De cada instrucción se toman los flags que lee (su condición, los `C_XX` de su cuerpo, `RC_F*` leídos y `RC_CPSR`) y los que sobrescribe siempre (`rc_adds`/`rc_subs`, `RC_NZ` y asignaciones `RC_F* =`, sólo si la instrucción es incondicional y no tiene un `if` interno). Hay dos casos particulares:
- `RC_SET_CPSR` lee todos los flags y no sobrescribe ninguno.
- El acarreo que sólo pasa por el desplazador (`rc_lsl_rc(x, s, RC_FC)` → `RC_FC = sc`) es transparente: está vivo antes si y sólo si está vivo después.

**Qué se escribe y dónde.** Las funciones que no devuelven flags dejan NZCV fuera de `RC_FLUSH`/`RC_RELOAD`:
- **Llamadas:** se guardan antes los flags vivos después de la llamada más los que el destino lee al entrar, y después se recargan los vivos.
- **SVC:** se guardan y recargan sólo los vivos, porque el kernel únicamente los aparca.
- **Puntos de *yield*:** `RC_TICKF(n, guardar, recargar)` con los vivos en ese punto.
- **Llamadas de cola:** se pasan los flags que el destino lee al entrar.
- **Retornos:** nada (AAPCS).

Las funciones que devuelven flags se emiten exactamente como antes.

**Punto fijo de programa completo** (`analyze_flags`), que crece desde vacío hasta estabilizarse:
- Una función devuelve flags si algún llamador los lee después de llamarla (por ejemplo, los `__aeabi_cfcmp*` de RVCT).
- Las colas de una función que devuelve flags también los devuelven.
- Lo que una función lee al entrar se lo pasan sus llamadores directos y el código que cae en ella.
- Una llamada indirecta no pasa flags: un llamador indirecto no puede saber que tiene que prepararlos, así que ningún código compilado lo espera. Es la misma convención que permite no guardarlos al retornar. Las funciones con dirección tomada que leen flags al entrar se listan en el log.
- Si un llamador leyera flags tras una llamada indirecta, o una función que devuelve flags hiciera una cola a un destino desconocido, el análisis vuelve al comportamiento de upstream para todo el programa.

**Saltos calculados de código escrito a mano.** Una rutina triplicada (`f_00113a20`, `f_0011a020` y `f_00120620`) devuelve flags y salta con `add rB, pc, #imm; ldr rT, [rB, rI, lsl #2]; add rB, rB, rT; mov pc, rB`. Sus destinos se resuelven leyendo la tabla de desplazamientos relativos (19 entradas, todas entradas de función conocidas), y pasan a devolver flags. Los manejadores de esa tabla cuyos propios saltos calculados no se resuelven se consideran dentro de la misma máquina de estados. `gametest` compara los flags de retorno de todas estas funciones.

**`recomp.h`.**
- `RC_PAGES`: los accesos a memoria leen la tabla de páginas desde una copia local que `RC_ENTRY` toma al entrar. Sin ella, el compilador vuelve a leer `ctx->pages` después de cada escritura a memoria del juego, porque podría solaparse.
- `RC_COLD` y `RC_LIKELY` en los caminos lentos y en los ticks.
- `RC_TICKF`.

`rd*`/`wr*`/`rds*` pasan a ser macros sobre funciones con la tabla como parámetro. El `recomp.h` nuevo compila también C emitido sin el parche.

## Resultados del análisis (EUR v1.1.0, 40 562 funciones)

4 rondas y 56 s:
- **64 funciones devuelven flags** (66 con las de retorno múltiple).
- 82 leen flags al entrar, de las que 1 tiene la dirección tomada (`f_00746e64`, que cae desde la función anterior).
- La biblioteca de PC con arnés pasa de 186 a 152 MB.

## Verificación

E26 en el [registro](../EXPERIMENTOS.md). El protocolo es el de [equivalencia de CPU en PC](../testing/equivalencia-cpu-pc.md).

- **`gametest`, las 40 562 funciones, 2 estados cada una** (`--abi-flags flags_return.txt`: no se comparan NZCV al retornar ni en las SVC de las funciones que no devuelven flags). Ninguna función devuelve un estado distinto del modelo ARM11. A `-O1`, 38 funciones cambian la dirección en que fallan con punteros aleatorios, en los dos sentidos. A `-O0`, base y parche dan **los mismos veredictos en las 40 562 funciones**. El cambio a `-O1` es el orden en que el compilador emite dos lecturas independientes en el modo plano del arnés: con `-O0`, los «fail-fault» de la propia base bajan de 123 a 2.
- **El juego en el runner de PC** (`tools/pc_game_check.sh`, 60 s): el log normalizado es idéntico al de JIT, con 0 funciones interpretadas y 0 fallos.
- **Trazas de SVC** (`--trace-svc`, 3 corridas de la biblioteca nueva y 2 de la vieja). El C nuevo cobra exactamente los mismos ticks que el viejo: 446 932 `RC_TICK` con los mismos valores, en el mismo orden. Las trazas no se repiten ni con la misma biblioteca: la vieja contra sí misma se separa a los 8,5 s. Entre los 30 y los 45 s, una de las dos corridas viejas cae en otro ritmo de espera del cuadro, y la otra coincide con las tres nuevas. Ninguna diferencia entre bibliotecas supera la que hay entre corridas de una misma biblioteca.

## Tamaño del código en AArch64

Tres ficheros calientes, compilados con el GCC 15.2 de devkitA64 y las opciones del NRO (`-O1`, `RC_PAGED`):

| Fichero | Antes | Después |
|---|---|---|
| `f00640000.c` | 1 033 884 | 886 372 (−14 %) |
| `f00680000.c` | 1 212 672 | 1 026 400 (−15 %) |
| `f00dc0000.c` | 1 222 488 | 1 030 076 (−16 %) |

Bytes de `.text`. El `recomp.h` nuevo, con el C viejo, añade un 0,3–1 %.

La función más llamada de E25, `f_0068fbd0`, mejora en su camino rápido:
- **Instrucciones:** pasa de 48 a 39 y ya no tiene saltos tomados.
- **Registros guardados:** guarda 3 registros del host en vez de 6.
- **Escrituras al `RCtx` al salir:** escribe 2 valores (r0 y r14) en vez de 6.

En x86 con clang, la biblioteca de código de PC crece de 283,5 a 291,0 MB de `.text`, y el arnés baja de 182,9 a 148,3 MB. Eso no afecta al NRO, que compila GCC.

## En la consola (E27)

El NRO completo tiene un 12 % menos de `.text`. Medias por VBlank en la escena quieta de E23 (60 ventanas):

| | `cpu_ms` | GPU | FPS | Velocidad |
|---|---|---|---|---|
| Recomp de E23 | 20,13 | 9,55 | 31,0 | 52 % |
| Dynarmic (E23) | 14,16 | 9,38 | 35,7 | 60 % |
| **Recomp con `0004`** | **11,85** | 9,45 | **42,0** | **70 %** |

En el video inicial, `cpu_ms` baja de 25,7 a 17,1 ms y el juego pasa de 15,8 a 19,7 FPS.
