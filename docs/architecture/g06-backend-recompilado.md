# G06 · Backend recompilado dentro de Dekopon

Diseño aprobado por el director el 2026-11-20. Es la ruta que propone el [ADR 001](../decisions/ADR-001-base-de-integracion.md): un único `Core::System` de Dekopon en el que sólo cambia el ejecutor de CPU. El kernel, el reloj, la memoria paginada, los servicios y la GPU siguen siendo los de Dekopon.

## Piezas

| Pieza | Origen | Papel |
|---|---|---|
| `runtime/dekopon/patches/0001-dekopon-mh4g-hooks.patch` | Propio, sobre Dekopon `dfba28f5` (91 líneas) | `System::SetCPUFactory`: si hay una fábrica, `System::Init` crea los núcleos con ella en lugar de Dynarmic. `Kernel::SetSVCObserver`: un observador de cada SVC antes de ejecutarla. Se añaden al frontend `MH4G::ParseArgs` y `MH4G::BeforeLoad`, y el bucle de emulación llama a `MH4G::AfterRunLoop` tras cada `RunLoop` y sale cuando el invitado termina (S2-07). `PerfStats` cronometra cada tramo de `Run()`/`Step()` y le resta las SVC (`time_cpu`, S2-11). El CMake incorpora este módulo si se define `MH4G_RUNTIME_DIR`. Los dos ganchos replican los de upstream en `port/azahar/azahar.patch`. |
| `runtime/dekopon/patches/0002-mh4u-port-switch.patch` | Propio, sobre `port/src` de MH4UltimateDC `68251476` | Adapta `ARM_Recomp` y las fibras a Horizon. No hay `dlopen` ni hooks del juego: el código se registra con `InitStaticCode` → `rc_code_init` → `SetCode`. Los callbacks del backend pasan a llamarse `mh4g_host_rc_*` para no chocar con los `rc_*` de `rc_dll.c`, enlazado en el mismo ejecutable. El modo es estricto y las fibras reutilizan la rutina AArch64 de Android con pilas del heap. |
| `runtime/dekopon/mh4g_runtime.{h,cpp}`, `CMakeLists.txt` | Propio | `--cpu recomp|jit`, `--trace`, `--exit` y `--perf` después de la ruta del programa (`argv[1]`). El observador imprime en stdout `OutputDebugString: …` y, con `--trace`, la traza en el formato de `mh4u_runner --svc-trace`. Con `--perf`, una línea por segundo con la velocidad de emulación y el reparto de cada VBlank (S2-10). El código emitido y `rc_dll.c` se compilan con los flags de upstream para bibliotecas de código (`RC_PAGED`, `-O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv`). |
| `tools/g06_hybrid.sh` | Propio | `prepare` aplica los parches sobre árboles limpios; `build` compila `dekopon-g06.nro` con la configuración del control de E11. |

La arquitectura es la del upstream: código emitido y pegamento por un lado, callbacks del host por el otro, conectados por `RHost`. Upstream separa las dos mitades en una biblioteca dinámica; aquí se enlazan estáticamente, como en G05.

## Decisiones

| | Decisión | Motivo | Revisar cuando |
|---|---|---|---|
| A | **Modo estricto.** Un destino sin traducir detiene el programa con `mh4g: recompiled code: strict mode: <dirección>`. | Dekopon no compila DynCom (`if (NOT DEKOPON)` en `src/core/CMakeLists.txt`), que es el intérprete de respaldo de upstream. El plan prevé el modo estricto, y `svc_test` está traducido entero. | Haya que repetir en Switch `test_interpreter_fallback_matches_jit`, o el juego tenga código sin traducir. Alternativas: volver a compilar DynCom en Dekopon, o usar Dynarmic como respaldo. Confirmada para el juego el 2026-11-22 (S2-05, E20): del arranque a la creación de personaje se ejecutan 0 funciones no traducidas. |
| B | **Pilas de 8 MiB por hilo invitado,** con `aligned_alloc` y sin página de guarda. | Horizon no tiene `mmap` ni `mprotect`. Para `svc_test` son unos 32 MiB. | G07 (E15): en modo aplicación hay 3183 MiB de heap; en applet, 255 MiB. `svcSetMemoryPermission(Perm_None)` funciona sobre páginas del heap, así que se pueden añadir guardas a las pilas cuando el juego necesite diagnosticarlas. |
| C | **Parches sobre los commits fijados** de Dekopon y MH4UltimateDC, más un módulo propio. | Se ve qué línea viene de upstream y cuál es propia, y se puede reproducir desde los dos SHA. | Los parches crezcan hasta que mantenerlos cueste más que una copia propia. |

## Prueba

El mismo `svc_test.elf`, construido por el builder de `tests/test_port.py` en E10, se lanza con nxlink con `--args "<ruta> --cpu jit"` y con `--args "<ruta> --cpu recomp"`. Las líneas `OutputDebugString` deben coincidir con la referencia de PC de E10 (15 líneas, SHA-256 `e8b7c47b…`). Con `--trace`, la primera diferencia entre las trazas por hilo localiza el desacuerdo.

**Resultado (E13).** Con los dos backends, la salida en Switch es idéntica a la referencia de PC. La traza de las 73 SVC (hilo, número, pc, lr y r0–r3) es idéntica entre recomp y JIT, sin ninguna diferencia. Comando:

```bash
nxlink -a <IP> -s --args "sdmc:/switch/mh4g/svc_test.elf --cpu recomp --trace" dekopon-g06.nro
```

Cuando el programa invitado termina, Dekopon se queda en negro: hay que salir con HOME. nxlink mantiene la conexión hasta que la aplicación se cierra.

**Cruce de página (E14).** `tests/guest/page_test.c` se compila con `tools/build_guest.py` y se integra con `GUEST_IN=/g04/page GUEST_ELF=page_test.elf NAME=g06b tools/g06_hybrid.sh`. Da la misma salida en PC y en Switch, con JIT y con recomp. El NRO de cada programa invitado es distinto, porque el código emitido se enlaza estáticamente.

**El juego (E21).** Con `GUEST_IN=/g04/game/recomp GUEST_ELF= NAME=game`, las 40 562 funciones de E18 se enlazan sin avisos en un NRO de 267 MB, 235 MiB de ellos `.text`. El build tarda 26 minutos con 6 procesos, y el enlace 45 s: el enlazador no es un límite. El NRO contiene código del juego, así que se queda en `artifacts/`, fuera de Git. No hay `.elf` invitado: Dekopon carga el volcado del director desde la SD.
