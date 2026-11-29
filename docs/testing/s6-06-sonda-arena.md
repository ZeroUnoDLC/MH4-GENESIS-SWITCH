# S6-06: la sonda de la arena (`memory_probe` v3)

Estado: NRO compilado y la lógica comprobada en la PC. **Nada se ejecutó todavía en la consola.**

## Qué mide

El contrato de memoria de `native` (`Reserve` 4 GiB + 64 KiB, `Commit` en cero, `Decommit` que vuelve a leer cero) sobre la técnica de la arena de Dekopon, porque `svcMapPhysicalMemory` falla con `0xfa01` (E15, [memoria-horizon](../platform/memoria-horizon.md)):

| Pieza | Llamada | Notas |
|---|---|---|
| Respaldo | `aligned_alloc` + `svcMapProcessCodeMemory` + `svcSetProcessMemoryPermission(Rw)` | 384 MiB `AliasCodeData`; se anotan el código y el tiempo de cada paso |
| Ventana | `virtmemFindAslr(4 GiB + 64 KiB)` + `virtmemAddReservation` | sólo espacio de direcciones |
| `Commit` | `svcMapProcessMemory(ventana + va, respaldo + desplazamiento(va))` | una llamada por tramo contiguo no comprometido |
| `Decommit` | `svcUnmapProcessMemory` + `memset` del respaldo | así el siguiente `Commit` lee cero |

El desplazamiento es una función fija de la dirección del invitado (`tests/arena_logic.c`, mapa de `mh4n/memory.h`): imagen `0x00100000` 32 MiB, heap `0x08000000` 128 MiB, linear `0x30000000` 160 MiB, VRAM `0x1F000000` 6 MiB, DSP `0x1FF00000` 512 KiB y los últimos 64 KiB `0x3FFF0000`. Suman 326,6 MiB. Con un respaldo menor, las tres regiones grandes se reducen en proporción. No hay asignador.

Pruebas (cada una imprime `PASS` o `FAIL` con números):

* **T1a**: 8 MiB sucios, `Decommit`, `Commit`: todas las palabras leen cero.
* **T1**: 20 000 `Commit`/`Decommit` aleatorios de 4 KiB a 8 MiB (semilla fija, se imprime). Tras cada `Commit` se comprueba que la primera y la última palabra de cada página nueva valen cero, y cada 64 `Commit` se recorre entero el tramo. Se escribe un patrón por página y se verifica por muestreo que otros `Commit` no lo borran. Tras cada `Decommit` se mira el respaldo por su propia vista (debe estar en cero). Se imprimen µs por llamada (mín., mediana, p99, máx.), el total y el máximo de tramos vivos.
* **T2**: tramos aislados de una página, con hueco en origen y destino, hasta 4000. Anota en qué número falla `svcMapProcessMemory` y con qué código. Pasa con 2000 o más; después desmapea todo.
  - Los bloques salen de un recurso del kernel que comparte todo el sistema, porque el proceso tiene `SystemResourceSize = 0`. Si se agotan, puede fallar un servicio del sistema.
  - Por eso el tope por defecto (revisión del 28 de noviembre) es diez veces lo que necesita el invitado de `native`, que son cientos de tramos vivos, y no se sale a buscar el límite en la consola del director.
  - `blocks=<n>` lo sube a propósito.
* **T3**: lectura y escritura en `ventana + 0x3FFFFFFC`, y con `svcQueryMemory` se comprueba que `ventana + 4 GiB` (64 KiB) y `ventana + 0x40000000` no están mapeados. No se tocan.
* **T4** (sólo con el argumento `guard`): escribe a propósito en `ventana + 4 GiB` y un manejador (`__libnx_exception_handler`) anota `far` y sale con `longjmp`. Ver riesgos.
* **Liberación**: `Decommit` de todo, `svcUnmapProcessCodeMemory`, reservas fuera, `free`, y la memoria usada vuelve a la inicial.

Al inicio imprime `appletGetAppletType()`, los totales de memoria y las regiones. **Exige modo aplicación** (3189 MiB); en modo applet el respaldo de 384 MiB no entra.

## Compilación

Desde la raíz, en Git Bash (contenedor de E05; el respaldo se cambia con `-DMH4G_ARENA_BACKING_MIB=`):

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src" -w /src \
  devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282 \
  bash -lc 'cmake -S . -B build/switch-s606 -G Ninja -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release -DMH4G_ARENA_BACKING_MIB=384 && cmake --build build/switch-s606 --target arena_probe_nro'
mkdir -p artifacts/S6-06-20261128/send
cp build/switch-s606/arena_probe.nro artifacts/S6-06-20261128/arena_probe.nro
cp build/switch-s606/arena_probe.nro artifacts/S6-06-20261128/send/dekopon-game.nro
sha256sum artifacts/S6-06-20261128/arena_probe.nro
```

Resultado: 0 avisos con `-Wall -Wextra -Wpedantic`. `arena_probe.nro` mide 243 909 bytes, con SHA-256 `1ed55b987a8ad143c98590a6cc5c6a1016db5e9477cb8b5e4d8863db15be5953`. Es el NRO con el tope de T2 en 4000 y con el respaldo puesto en cero al crearlo, el que pasó en la consola (E90).

**Lo que encontró la primera corrida en la consola** (NRO `ba9e6908`, 29 de noviembre). T1 falló, con 10 580 páginas que no leían cero después de un `Commit` y 335 sin limpiar después de un `Decommit`; las demás pruebas pasaron.
- **La causa:** `aligned_alloc` no pone la memoria en cero, y hbloader reutiliza el mismo *heap* entre un NRO y otro, así que el respaldo arrancaba con restos de hbmenu. `Decommit` sólo limpia lo que llegó a estar comprometido.
- **Por qué la PC no lo vio:** la prueba de la lógica usaba un respaldo de `calloc`.
- **El arreglo:** un `memset` del respaldo entero al crearlo, que tarda 66 ms para 384 MiB, en la sonda y en el anfitrión de S6-09 (`0031`). La copia que se envía es `artifacts/S6-06-20261128/send/dekopon-game.nro`, con el mismo hash (todo NRO que llega a la consola se llama así para pisar el anterior en la SD).

La lógica pura (mapa de desplazamientos, tramos, secuencia aleatoria, estadísticas y `Commit`/`Decommit` contra un respaldo falso que aplica las reglas del kernel) se prueba en la PC, sin Horizon:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src:ro" -w /src mh4g-nxvk:a5841f80 bash -lc \
  'cmake -S . -B /tmp/h -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc && cmake --build /tmp/h --target arena_logic_test && ctest --test-dir /tmp/h -R arena_logic --output-on-failure'
```

Da 20 294 998 comprobaciones y 0 fallos, también con `-fsanitize=address,undefined`. Eso dice que el código de `Commit`/`Decommit` es correcto; **no dice nada sobre `svcMapProcessMemory`**.

## Protocolo de consola (para el director)

La sonda dura ~10 min en total, y la sesión sigue con la de S6-10. El *hotspot* va encendido sólo durante la sesión, porque corta la VPN.

| Paso | Qué hacés | Cuánto tiempo |
|---|---|---|
| 1 | Encendé el *hotspot* de la PC y conectá la Switch, en portátil. El reposo automático en "Nunca". | 2 min |
| 2 | Abrí hbmenu **en modo aplicación**: mantené **R** mientras abrís un juego desde el menú HOME. El Álbum no sirve, porque abre el modo *applet*, con 394 MiB. | 1 min |
| 3 | Pulsá **Y** (netloader) y avisale al agente. | — |
| 4 | El agente manda el NRO. No toques nada mientras corre: al terminar, la consola vuelve sola a hbmenu y el agente lee la salida. | ~1–2 min |
| 5 | Si salió bien, se repite **dos veces más desde cero**: cerrá el juego desde HOME, volvé a abrirlo con R y pulsá Y. El criterio de S6-06 son tres arranques en frío sin errores. | ~5 min |
| 6 | Seguís con la sonda de S6-10, en la misma sesión. Al terminar todo, **apagá el *hotspot***. | — |

La prueba T4 (el argumento `guard`) no se corre en esta sesión: puede terminar con un fallo de Atmosphère.

## Cómo se ve el éxito

Líneas `PASS` en todo, ninguna `FAIL`, y al final:

```
PASS mode applet_type=0 ...   (0 = aplicación; 2 = applet, y no sirve)
PASS setup.MapProcessCodeMemory rc=0x0 ms=...
PASS setup.Reserve(4GiB+64KiB) addr=0x...
PASS T1a recommit_zero 8MiB ... nonzero_words=0
PASS T1 random_commit_decommit ops=20000 failed_calls=0 first_rc=0x0 nonzero_after_commit=0 stamp_lost=0 backing_not_zeroed=0
PASS T2 block_limit isolated_ranges_mapped=4000 limit_hit=no (cap reached) first_rc=0x0
PASS T3 read/write window+0x3FFFFFFC ...
PASS T3 guard window+4GiB..+64KiB unmapped ...
PASS release.memory used_mib_start=... used_mib_end=...
{"probe":"memory-v3-arena","checks":N,"failures":0}
arena_probe: done
```

También hay líneas `INFO` con los µs por llamada (`T1 commit`, `T1 decommit`), el máximo de tramos vivos y el punto de fallo de T2 si lo hay. Eso es lo que se anota en el sprint. Un fallo de T2 antes de 4000 tramos no invalida la arena (el invitado de `native` necesita cientos), pero hay que registrar el código.

## Riesgos conocidos

* `aligned_alloc` de 384 MiB y `svcMapProcessCodeMemory` están probados en Dekopon, pero no con este tamaño en una sonda mínima. Si falla, se reintenta con `backing=256` como argumento.
* T2 consume bloques del kernel, que se comparten con todo el sistema; por eso el tope y el desmapeo inmediato.
* T4 sale del manejador con `longjmp`, lo que supone que el *stub* de libnx ya devolvió el hilo al modo normal. Si no, el proceso muere con un fallo de Atmosphère. Dekopon usa otra entrada (`horizon_exception_entry.S`) justamente porque la de libnx no puede reanudar la instrucción; para S6-09 hará falta la de Dekopon.
