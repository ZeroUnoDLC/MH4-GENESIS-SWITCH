# Memoria en Horizon para un homebrew

Resultado de G07 (E15). Mide `tests/memory_probe.c` en Switch 1 OLED, firmware 20.5.0 y Atmosphère 1.9.5, con el NRO lanzado desde hbmenu con nxlink. Compara lo que pide la capa de memoria del runtime `native` de MH4UltimateDC (`native/src/memory/host.h`, `4115c4ec`) con lo que Horizon le da a un homebrew.

## Presupuesto según cómo se abre hbmenu

| | Aplicación (R al abrir un juego) | Applet (Álbum) |
|---|---|---|
| `appletGetAppletType()` | 0, `Application` | 2, `LibraryApplet` |
| Memoria total del proceso | 3189 MiB | 394 MiB |
| Heap que entrega hbloader (*heap override*) | 3183 MiB | 255 MiB |
| Libre fuera del heap | 3 MiB | 137 MiB |
| `SystemResourceSizeTotal` | 0 | 0 |
| Regiones: heap / alias / stack / ASLR | 8 / 64 / 2 / 511,9 GiB | igual |

hbloader entrega al NRO un heap ya reservado, y libnx lo usa en lugar de `__nx_heap_size`: el NRO no puede pedir otro tamaño. Dekopon, el port y cualquier prueba que reproduzca el juego tienen que abrirse en **modo aplicación**. En modo applet, 30 hilos invitados con pilas de 8 MiB (decisión B de G06) ya ocupan 240 de los 255 MiB.

## El contrato de `native` en Horizon

| Contrato (`host.h`) | En Linux | En Horizon como homebrew | Resultado | Coste de adaptarlo |
|---|---|---|---|---|
| `Reserve(4 GiB + 64 KiB)` sin comprometer | `mmap(PROT_NONE, MAP_NORESERVE)` | Rango libre de la región alias (64 GiB) registrado en `virtmem`, que es sólo contabilidad | ✅ Cabe en los dos modos | Ninguno, pero sin `Commit` no sirve de nada |
| `Commit` por rangos, bajo demanda | `mprotect(RW)` | `svcMapPhysicalMemory` dentro de la reserva | ❌ `0xfa01` (`KernelError_InvalidState`) en los dos modos, también con 137 MiB libres fuera del heap | No hay alternativa con memoria nueva. Coincide con `SystemResourceSizeTotal = 0`: el proceso no tiene recurso de sistema para tablas de páginas. Es la explicación más probable; la regla del kernel no se ha leído en su fuente |
| `Commit` con memoria ya comprometida | — | `svcMapMemory` desde el heap a la región stack | ✅ `0x0`, y la vista comparte los datos con el origen | La ventana plana cabe en **2 GiB** (región stack), no en 4. Sin la garantía de que cualquier dirección de 32 bits cae dentro, cada acceso debe comprobar límites, o un puntero invitado de 2 GiB o más falla en el host sin informe. Toda la memoria del invitado sale del heap, ya comprometida |
| `Decommit`, y que después se lea cero | `mmap(MAP_FIXED, PROT_NONE)` | `svcUnmapMemory` más borrar a mano el bloque del heap | No medido: el compromiso bajo demanda no existe | Un `memset` por rango; el bloque sigue contando en el heap |
| Manejador de fallos (diagnóstico) | `SIGSEGV`, `SIGBUS` y `sigaltstack` | No hay señales POSIX. libnx ofrece `__libnx_exception_handler` | No medido | Reescribir `fault.cpp` para Horizon. En `native` sólo informa y termina; no forma parte del funcionamiento normal |
| Páginas de guarda | `mprotect(PROT_NONE)` | `svcSetMemoryPermission(Perm_None)` sobre páginas del heap | ✅ `0x0` al quitar el acceso y al devolverlo | También permite añadir guardas a las pilas de fibra del híbrido (revisión de la decisión B de G06) |

## Consecuencia

El modelo plano de `native` (4 GiB reservados y comprometidos por partes) no se puede reproducir tal cual en un homebrew de Switch. El camino paginado del híbrido (`RC_PAGED`, la memoria de Dekopon) no necesita ninguna de esas operaciones, y funciona en E13 y E14. Hay dos opciones para que `native` llegue a la Switch: una ventana de 2 GiB con comprobación de límites sobre memoria del heap, o el modo paginado. La parte de **guardado** de G07 sigue bloqueada: necesita una partida de prueba del director, y el cotejo G3 de `native` también está pendiente en upstream.

**Acotado el 28 de noviembre** ([native en Horizon](../research/native-en-horizon.md)). Lo que no se puede reproducir es el compromiso bajo demanda con memoria nueva. Hay una tercera opción, mejor que las dos de arriba: la arena de Dekopon (ADR-003, E46). Duplica memoria `AliasCodeData` con `svcMapProcessMemory` en una ventana de 4 GiB, así que cumple el contrato `Reserve`/`Commit`/`Decommit` con la ventana entera y sin comprobar límites en cada acceso. El precio es respaldar cada región del invitado con memoria del heap.
