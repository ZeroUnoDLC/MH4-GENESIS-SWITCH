# Fixture estático del recompilador

Lo verificó E09 (G05): el código que emite MH4UltimateDC se enlaza estáticamente en un NRO y se despacha con el contrato de upstream `rc_code_init`/`rc_call` (`RHost` v6), sin biblioteca dinámica y sin intérprete. La salida es idéntica en PC y en Switch 1.

## Piezas

| Pieza | Papel |
|---|---|
| `tools/recomp_probe.py --emit-only --out <dir>` | Traduce dos funciones propias, ARM `add r0, r0, #7; bx lr` y Thumb `adds r0, #3; bx lr`, con el emisor de upstream. Escribe `<dir>/src/funcs.h`, `f00100000.c`, `table.c` y `<dir>/report.txt`. Sin `--out`, se comporta como en E02. |
| CMake `-DMH4G_RECOMP_OUT=<dir>` | Activa el target `recomp_fixture`. `MH4G_UPSTREAM` (por defecto `upstream/MH4UltimateDC`) aporta `tools/recomp/runtime/recomp.h` y `rc_dll.c`. Si falta alguna de las dos cosas, la configuración se detiene con un mensaje. |
| `recomp_fixture_code` | Biblioteca OBJECT con el C emitido y `rc_dll.c`. Usa `RC_PAGED`, `RC_CALL_COUNTS` y gnu11, con los flags semánticos de upstream: `-fno-strict-aliasing -fwrapv -ffp-contract=off -frounding-math`. No lleva los avisos del proyecto. |
| `tests/recomp_fixture.c` | Host `RHost` v6. `call` cuenta los destinos ausentes. El resto de callbacks cuenta eventos que no deberían ocurrir. |
| `app/platform.c` | Runner compartido con la sonda ABI: nxlink, pantalla o PC. |

Para regenerar el C emitido hace falta el checkout fijado de upstream. Ese C queda en `build/` y no se versiona.

## Comprobaciones

`abi-version-rejected` (un host con `RC_HOST_VERSION - 1` es rechazado; se comprueba antes de la inicialización real, que llena la tabla), `code-init`, `table-size` (2), `arm-result` (42, y `r15` vuelve a LR), `thumb-result` (45), `arm-dispatched-once` y `thumb-dispatched-once` (con `rc_call_counts`), `no-fallback`, `missing-target-counted` (un destino ausente a propósito llega a `host.call`) y `no-unexpected-callbacks`.

## Límites

- No ejercita memoria invitada, SVC, presupuesto agotado ni fibras. Eso corresponde a G06 con `svc_test`.
- `RC_CALL_COUNTS` es el build de diagnóstico de upstream. Un build de producción lo omite.
- `rc_dll.c` reserva una tabla de despacho de 2^17 entradas: 2 MiB de BSS fijos (`slot_storage`), sea cual sea el número de funciones. Va a G07 como coste de memoria.
- Con el código del juego, el C emitido es derivado del título y se queda en el build privado. Ver la sección 18 del [plan](../PLAN.md).
