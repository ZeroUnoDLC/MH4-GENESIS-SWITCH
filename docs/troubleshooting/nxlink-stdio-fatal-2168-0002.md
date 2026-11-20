# Fatal 2168-0002 al salir de una app con nxlinkStdio

**Síntoma (2026-11-20, E07).** Una app libnx lanzada con `nxlink -s` envía su salida al PC y termina, pero en lugar de volver a hbmenu Atmosphère muestra `2168-0002 (0x4a8)`. El fallo se repite con el mismo binario. Si la app se lanza a mano, sin nxlink, no ocurre.

**Secuencia que lo provoca.** `socketInitializeDefault()` → `nxlinkStdio()` → `printf` → `fflush` → `close(sock)` → `socketExit()` → `return` de `main`.

## Diagnóstico

1. `2168` es el módulo 168 (Creport) y `0002` es DataAbort: un acceso a memoria inválido.
2. Atmosphère guarda el informe en `sdmc:/atmosphere/crash_reports/<unix_ts>_<program_id>.log`. hbloader aparece como `010000000000100d`. El nombre del fichero lleva la fecha Unix: descartar los informes de otras fechas o de otros procesos.
3. Comprobar que el informe corresponde al binario: su `Module Id` debe coincidir con el build-id GNU del ELF (`aarch64-none-elf-readelf -n`). Por eso hay que conservar el ELF de cada NRO probado; al recompilar cambian las direcciones.
4. Simbolizar los desplazamientos `abi_probe + 0x…` del informe con `aarch64-none-elf-addr2line -f -i -C -p -e <elf> <dirs>`. Verificar con `nm -n` y `objdump -d` las direcciones bajas: addr2line puede atribuirlas a funciones que `--gc-sections` descartó.

## Causa

- `nxlinkStdio()` hace `dup2(sock, STDOUT_FILENO)` y `dup2(sock, STDERR_FILENO)`. Los tres descriptores comparten un handle de libsysbase con contador de referencias.
- `close(sock)` resta una referencia. `socketExit()` llama a `RemoveDevice`, y la entrada del dispositivo de sockets queda nula.
- Al volver de `main`, `exit()` cierra los streams de stdio (`_fwalk_sglue` → `_fclose_r` → `_close_r`). El último cierre llega a cero referencias y lee `close_r` (desplazamiento 0x18 de `devoptab_t`) de un puntero nulo. El informe lo confirma: dirección del fallo 0x18 y `X[02] = 0`.

El ejemplo oficial `switch-examples/network/nxlink_stdio` no hace `close(sock)`. El contador nunca llega a cero al salir y el fallo no aparece, pero el handle queda sin liberar.

## Arreglo

Guardar `dup(STDOUT_FILENO)` y `dup(STDERR_FILENO)` antes de `nxlinkStdio()`. Al terminar, ejecutar `fflush`, restaurar ambos con `dup2`, cerrar las copias, después `close(sock)` y por último `socketExit()`. Ver `open_nxlink_stdio` y `close_nxlink_stdio` en `app/main.c`.
