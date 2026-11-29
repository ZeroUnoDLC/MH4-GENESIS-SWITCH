# S6-09: G1 sin imagen en la consola, la sesión única

Estado: los NRO de S6-09 están **compilados y enlazados en la PC; nada corrió en la consola.** Este documento es el guion de la sesión de consola de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) (etapa 1): el *runner* de `native` (`4115c4e`) como NRO, sin imagen (`Runtime::Boot` con la GPU `null`), corre la sesión dorada G1 (del encendido al título, 1700 cuadros) con la misma traza de SVC e IPC que en la PC. La referencia de la PC es [s6-09-g1-pc](s6-09-g1-pc.md) (S6-09b). Parches `0030`–`0034` de [`runtime/switch_native`](../../runtime/switch_native/README.md); recetas `code-switch` y `runner-nro` de `tools/s6_native.sh`.

## Qué es cada NRO

El mismo programa que en la PC, `mh4u_native_runner`, con la misma línea de comandos, y un `main` de Horizon alrededor (`0030`): `nxlink` primero, carpeta actual `sdmc:/` (las rutas van como `switch/mh4g/native/...`), `TZ=UTC0` como `golden.py`, el hilo del planificador anclado al núcleo 2, una prueba de 100 ms del temporizador de preempción, y al final los hashes de las trazas, los contadores de la arena, la CPU por cuadro y una línea `EXIT status=N`. Lo que imprime el agente de más, además de lo del *runner*, empieza con `mh4n-switch:`. Todo eso también va a `sdmc:/switch/mh4g/native/logs/run.txt`, que se pisa en cada corrida.

| NRO (carpeta de `artifacts/S6-09-20261128/`) | Qué lleva | Para qué |
|---|---|---|
| `svc/send/dekopon-game.nro` | `svc_test` del *runner* (sin datos del juego), modo tiempo real (`rc_build_mode` 1, `RC_PREEMPT_DIRECT`) | Aislar la plataforma: memoria, hilos, SVC, preempción. Imprime las 15 líneas de referencia |
| `g1/send/dekopon-game.nro` | el juego, modo **determinista** (`rc_build_mode` 2, `RC_NATIVE_DETERMINISTIC`) | La comparación de trazas con la PC. **Es el criterio de S6-09** |
| `g1-rt/send/dekopon-game.nro` | el juego, tiempo real (`rc_build_mode` 1, `RC_PREEMPT_DIRECT`) | La CPU por cuadro, sin trazas. Informa; no compara |

**Por qué dos modos del juego.** Las trazas de SVC e IPC de G1 sólo son iguales entre dos corridas con el reloj dirigido por ciclos (`--deterministic`, [golden.md](../../upstream/MH4UltimateDC-native/docs/native/golden.md), resultados de N1-26: G1 da trazas iguales a la referencia y entre sí, con o sin semilla). En tiempo real el reloj sigue al del anfitrión y el entrelazado cambia de corrida en corrida, así que no hay traza que comparar. El modo determinista cuenta ciclos en cada `RC_TICK` y **no admite** `RC_PREEMPT_DIRECT` (parche `0011`), así que la CPU por cuadro de ese modo no representa lo que va a usar el puerto. La medida de CPU sale del NRO `g1-rt`.

SHA-256 (los de `SHA256SUMS` de cada carpeta; el NRO y su copia `send/` son el mismo fichero):

| NRO | Tamaño | SHA-256 |
|---|---|---|
| `svc` | 4 393 157 B | `74a3bd43a1d43df5c58165f6f79d702f322e07cbd3e00876ee01d08b72388903` |
| `g1` (determinista) | 120 617 157 B | `698b6271bda0c80622d8b4c3d9170c29d7528e8022feaf662ef3f88b298da228` |
| `g1-rt` (tiempo real) | 120 174 789 B | `161a403dbba8ad3a919d8dd7be20c0d9e76acd50d3a88c29662632f8847f45fa` |

Son los NRO que corrieron en la sesión del 29 de noviembre (E92), con los dos arreglos que salieron de ella:
- **El respaldo de la arena se pone en cero al crearlo** (`0031`). `aligned_alloc` no pone la memoria en cero, y hbloader reutiliza el mismo *heap* entre NRO, así que un `Commit` nuevo leía restos de programas anteriores.
- **`--fresh-user` copia con `dirent` y `stdio`** (`0030`). `std::filesystem::copy` fallaba en la SD con `File exists`, aun con un destino que no existía.

En la sesión, cada corrida usó una carpeta de usuario propia (`user-a`, `user-b`, `user-c`, `user-d`); el borrado de una carpeta existente con `RemoveTree` todavía no se probó en la consola.

`.text` del ELF: 2,3 MB (`svc`), 115,8 MB (`g1`), 115,3 MB (`g1-rt`); el código del juego solo son 113,5 MB y 113,0 MB. Compilar el C del juego con devkitA64 tardó 374 s (`g1`) y 264 s (`g1-rt`) con 14 trabajos; enlazar cada NRO, 50 a 90 s. 0 avisos en todo.

## Antes de la sesión: la SD (una sola vez, con el lector de tarjetas)

La carpeta del juego la prepara `prepare_game.py` a partir de tus propios volcados (la hace S6-09b) y queda **privada**: no sale de tu SD ni de `artifacts/`. Copiá el contenido de `artifacts/S6-09-20261128/sd/` a la raíz de la SD:

```
sdmc:/switch/mh4g/native/game/        code.bin, exheader.bin, icon.bin, romfs.bin, update_romfs.bin
sdmc:/switch/mh4g/native/g1/          G1.txt (los ocho toques de A) y observable.txt
sdmc:/switch/mh4g/native/userbase/    la carpeta de usuario con la partida de configuración (la copia cada arranque, no la toca)
sdmc:/switch/mh4g/native/svc_test.elf el programa de prueba del NRO `svc`
```

Pesa ~2,77 GB: `romfs.bin` son 2,53 GiB y el resto, unas decenas de MB. Tarda **unos 70 a 140 s** por el lector, a 20–40 MB/s según S6-09b. `svc_test.elf` ya está adentro de esa misma carpeta. **Con la SD todavía en la PC, avisale al agente:** él la verifica contra `MANIFEST.sha256`, que tiene 12 archivos. Nada va en la raíz de la SD. En la sesión se crean `sdmc:/switch/mh4g/native/user/` (copia fresca de `userbase/` en cada arranque) y `sdmc:/switch/mh4g/native/logs/` (se pisa en cada corrida; las trazas de G1 pesan unos 350 MB).

## La sesión, en orden

Una sola, en este orden (las sondas primero, G1 después). El agente manda cada NRO con `nxlink`, en segundo plano y sin *timeout*, siempre con el nombre `dekopon-game.nro` (así pisa el anterior). Tiempos aproximados:

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | Encendé el *hotspot* de la PC y conectá la Switch, **en portátil**, con el reposo en "Nunca". Abrí hbmenu **en modo aplicación**: mantené **R** mientras abrís un juego desde el menú HOME (el Álbum abre el modo *applet*, que no alcanza). Pulsá **Y** (netloader) y avisale al agente | — | 3 min |
| 1 | S6-06, la sonda de la arena, **×3 en frío**: tras cada una, cerrá el juego desde HOME, abrilo con R, Y ([protocolo](s6-06-sonda-arena.md)) | `nxlink -a <IP> -s dekopon-game.nro` | 3 × 3 min |
| 2 | S6-10, la sonda de Vulkan, ×1: Y otra vez; la pantalla queda negra unos segundos ([qué imprime](s6-10-vkprobe.md)) | `nxlink -a <IP> -s dekopon-game.nro` | 2 min |
| 3 | `svc_test`, ×1: R, Y | la línea `svc` de abajo | 2 min |
| 4 | **G1 determinista, ×3 en frío**: R, Y antes de cada una. Hay trazas grandes en la SD: no desenchufes nada | la línea `g1` de abajo | 3 × ~3 min (a medir) |
| 5 | **G1 en tiempo real, ×1** (sólo la CPU por cuadro): R, Y | la línea `g1-rt` de abajo | ~3 min (a medir) |
| 6 | **Apagá el *hotspot*** (corta la VPN) | — | — |

"En frío" quiere decir: cerrar el juego desde HOME y volver a abrir hbmenu con R antes de cada corrida, para que la memoria arranque limpia. Si algo se cuelga, mantené HOME y cerrá el software; después seguí desde ese paso. Si la sonda de la arena falla (`FAIL`), **no sigas con G1**: dependen de ella.

### Las líneas de `nxlink` (el agente, desde la carpeta de cada NRO)

`svc` (el NRO de `svc/send/`):

```
nxlink -a <IP> -s --args "switch/mh4g/native/svc_test.elf --code static --ms 5000 --user switch/mh4g/native/user --trace-svc switch/mh4g/native/logs/svc.txt" dekopon-game.nro
```

`g1` (el NRO de `g1/send/`, determinista) — la misma línea que usa la PC (s6-09-g1-pc, «Opciones de G1») más `--code static`, que `Runtime::Boot` pide y cuyo valor no nombra nada, y `--fresh-user`, que sólo entiende el NRO (la copia nueva de la carpeta de usuario):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user switch/mh4g/native/game --code static --user switch/mh4g/native/user --frames 1700 --input-file switch/mh4g/native/g1/G1.txt --trace-svc switch/mh4g/native/logs/svc.txt --trace-ipc switch/mh4g/native/logs/ipc.txt --trace-ipc-full --state-trace switch/mh4g/native/logs/state.txt --observable switch/mh4g/native/g1/observable.txt --perf-log switch/mh4g/native/logs/perf.csv --deterministic" dekopon-game.nro
```

`g1-rt` (el NRO de `g1-rt/send/`, tiempo real, sin trazas, sólo CPU por cuadro):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user switch/mh4g/native/game --code static --user switch/mh4g/native/user --frames 1700 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --perf-log switch/mh4g/native/logs/perf.csv" dekopon-game.nro
```

## Qué se espera

Siempre al principio: `mh4n-switch: applet type 0 (0 = application), memory total ~3189 MiB`, `scheduler thread pinned to core 2: yes`, la prueba del temporizador (`condition_variable wait_until` y `sleep_for` de 1000 µs: mínimo, media y máximo; **ese es el segmento real de la preempción en tiempo real**, anotalo) y `arena: backing 360 MiB (8 regions) as AliasCodeData ...`.

**`svc`:** las 15 líneas `OutputDebugString:0: ...` de `port/tests/expected/svc_test.txt` (en la PC: SHA-256 `e8b7c47b…` del texto sin el prefijo), 73 llamadas SVC en 4 hilos en la traza, `EXIT status=0`. En tiempo real el orden entre hilos cambia entre corridas; los registros que cambian (r1–r3 de `ReleaseMutex`) están documentados en `config/native/svc_unused_registers.txt`.

**`g1`:** `EXIT status=0` tras 1700 cuadros; tres líneas `TRACE`, una por `--trace-svc`, `--trace-ipc` y `--state-trace`, con `sha256_after_first_line=<hash>`; el criterio es que ese hash **sea igual al de la corrida determinista de la PC** (variante *b-det* de S6-09b) y **igual entre los tres arranques**; `mh4n-switch: arena: ... failed calls 0`; y `scheduler thread CPU ... per frame ...` (en determinista no vale como medida). Referencia de la PC con `--deterministic` (S6-09b): salida 0, 1 082 146 SVC en 21 hilos, 18 933 IPC, 1701 líneas de estado, escena final `0x00e64d5c` en el cuadro 1700, y el SHA-256 de `svc.txt` sin su primera línea **empieza con `083bb72d`**. Las trazas no vuelven por `nxlink` (son más de un millón de líneas): quedan en `sdmc:/switch/mh4g/native/logs/` y sólo se imprimen los hashes, así que **no hace falta copiarlas con el lector**, salvo que el agente lo pida para depurar. En la PC, G1 da 674 lecturas de `fs` en la traza de IPC y checkpoints `1450` y `1700` en la escena `aDemo`.

**`g1-rt`:** igual, sin `TRACE`, y la CPU por cuadro del hilo del planificador, que es lo que se compara con el híbrido (E27/E47). Informa; no hay umbral.

## Si falla

Pegale al agente las últimas líneas. Lo que deja cada fallo:

| Síntoma | Qué es | Qué mirar |
|---|---|---|
| `applet type 2` o «not enough memory» | hbmenu en modo applet | repetí el paso 0 con R |
| `arena: ... failed: 0x...` | una llamada del núcleo rechazó la arena; el texto trae el código y la llamada | es lo que dijo la sonda S6-06; sin arena no hay G1 |
| `mh4n: arena: Commit of guest 0x... failed` | una región del invitado fuera del mapa de la arena | la dirección dice cuál |
| `bad guest memory access: read at 0x...` y estado 3 | el invitado leyó una página sin comprometer | idéntico al de la PC; también queda `crash.txt` |
| `mh4n: unhandled CPU exception` y el volcado | falla del anfitrión | `sdmc:/switch/mh4g/native/logs/crash.txt`: `pc`, `lr` y `far` (con el desplazamiento en el módulo) |
| `EXIT status=2`, «cannot load» | ruta o carpeta del juego mal puesta | revisar la SD contra `MANIFEST.sha256` |
| `EXIT status=4` | el código recompilado se paró (código sin recompilar, retorno malo) | la línea anterior dice la función |
| se cuelga sin salida | `nxlink` no conectó, o un bloqueo | `run.txt` en la SD tiene lo que se imprimió |

## Qué prueba y qué no

Prueba (si todo sale): la memoria sobre la arena aguanta la carga real de G1, los hilos del *runner* corren en Horizon, los archivos se leen de `sdmc:/` con un descriptor por hilo, y el modo determinista reproduce en la consola la traza de la PC. **No prueba:** imagen, audio ni entrada (S6-11 y la etapa 2), la CPU del modo determinista, ni el juego más allá del título.
