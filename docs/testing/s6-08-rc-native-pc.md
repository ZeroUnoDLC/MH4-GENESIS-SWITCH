# S6-08: el código del juego en `RC_NATIVE`, comprobado en la PC

Todo corrió en la PC, en Docker (`tools/s6_rc_native.sh`, volumen `mh4g-s608`). Nada corrió en la consola. El C del juego, los objetos y las trazas quedan en volúmenes de Docker; este documento sólo lleva números.

## Qué se compara

- **Referencia:** el `recomp.h` y el `rc_dll.c` de `native` (4115c4e) como biblioteca de código con `dlopen`.
- **Fundido:** esos dos ficheros con los parches `runtime/switch_native/patches/0010` a `0012`. Mantiene el contrato de `0004` (`RC_PAGES`, `RC_TICKF`, la base local), con `RC_HOST_VERSION` 6 y `RCtx` sin cambios.
- **Estático:** el mismo código enlazado en el *runner* con `0013` a `0015` (sin `dlopen`; se conservan la comprobación de modo, la de versión y tamaño de `RCtx`, y el CRC del `.text` en `Matches`), con la bandera de preempción como palabra propia del código (`rc_preempt_word`).
- El `svc_test` se emite con el traductor de la rama principal (68251476) más `0004`, el mismo que emitió el C del juego (E26). Se corre con el *runner* de `native`, compilado sin imagen (`MH4N_APP=OFF`, sólo `mh4u_native_runner`).
- Se aplican también `0001` a `0005` de S6-07 antes de los míos: la serie completa aplica sobre 4115c4e.

## Comandos

```
JOBS=16 tools/s6_rc_native.sh prepare      # árboles en /w; aplica los parches
JOBS=16 tools/s6_rc_native.sh runner-up    # runner de native tal cual (373 pasos)
JOBS=16 tools/s6_rc_native.sh svc          # (a) referencia y (b) fundido, dos corridas cada uno
JOBS=8  tools/s6_rc_native.sh static       # (s) estático, dos corridas, comparado con (a) y (b)
JOBS=14 tools/s6_rc_native.sh game-size    # el C del juego con devkitA64 y -DRC_NATIVE
tools/s6_rc_native.sh access               # instrucciones por acceso, sólo recuentos
```

## Resultados (`svc_test`, PC, `rc_build_mode` 1)

| Prueba | Resultado |
|---|---|
| Salida de `OutputDebugString` | 15 líneas, SHA-256 `e8b7c47b…`, igual a `port/tests/expected/svc_test.txt`, en las 6 corridas (a×2, b×2, s×2) |
| Traza de SVC | 73 SVC en 4 hilos en las 6 corridas; `compare_svc_traces.py --normalize --ignore-regs config/native/svc_unused_registers.txt` da «idéntica por hilo» de cada corrida contra a-1 |

Dos advertencias:

- **Sin `--ignore-regs`, la traza de la referencia contra sí misma ya difiere.** Cambian r1–r3 de `ReleaseMutex` (0x14): `svc_test` deja ahí una suma parcial que depende del orden de los hilos. Es la excepción documentada por upstream, no un efecto del cambio.
- **`svc_test` no ejerce `RC_TICKF`** (el C emitido no lo usa; el del juego lo usa 3654 veces). Ese macro sólo está comprobado por compilación (abajo).

## Resultados (el C del juego con `-DRC_NATIVE`, devkitA64 GCC 15.2)

Flags de G06: `-O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv` más los del *toolchain* de Switch (`-march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -ffunction-sections`). Las 208 unidades de C compilan con 0 errores en las tres variantes. Se mide la suma de `.text*` de los objetos del juego (`aarch64-none-elf-size -A`).

| Variante | `.text` del juego | Compilación |
|---|---|---|
| Paginada con `0004` (la del híbrido, sin arena) | 196 586 716 B | 599 s |
| `RC_NATIVE`, `0010` (sin copia local de la base, bandera por puntero) | 118 002 504 B (−40,0 %) | 357 s |
| **`RC_NATIVE`, fundido (`0010`–`0012`)** | **112 974 464 B (−42,5 %)** | 413 s |

Referencias del ELF completo del híbrido (incluye el núcleo de Dekopon): 216 258 320 B con `0004` (E27) y 220,4 MB con la arena (`0008`). Con el mismo código ajeno al juego, el `.text` del ELF de la etapa 1 quedaría en **~133 MB** (216,26 − 196,59 + 112,97; es una inferencia, no se enlazó un ELF). El tamaño del NRO no se midió.

Instrucciones en `f00680000.c` (sólo recuentos):

| Variante | Instrucciones | Accesos con la forma `[xBase, wDir, uxtw]` |
|---|---|---|
| Paginada | 252 932 | 8246 (carga de la tabla de páginas) |
| `RC_NATIVE`, `0010` | 138 145 | 7971 |
| `RC_NATIVE`, fundido | 130 975 | 7964 |

Una función de muestra (`f_0068fbd0`): 49 instrucciones y 7 saltos en la paginada, 36 y 4 con `0010`, 35 y 4 con el fundido. El acceso pasa a ser una sola carga o escritura del estilo `ldr w, [xBase, wDir, uxtw]`, sin comprobaciones.

## Qué falta

- Hardware: nada de esto corrió en la consola. El host de Horizon (S6-09) tiene que usar `rc_preempt_word` como bandera (`0014`) y pasar un `--code` cualquiera.
- El camino de las funciones no recompiladas (intérprete) con el ABI de flags de `0004` no se probó.
- `RC_STAT` (`0003`) no se portó: sólo afecta a las compilaciones de diagnóstico.
- Cada corrida del *runner* es corta; la equivalencia en el juego completo (`gametest`, 40 562 funciones) queda para el CPU del host real.
