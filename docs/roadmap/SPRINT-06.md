# Sprint 6 · El port nativo: medir, escalar y la plataforma sin imagen

**Estado al 28 de noviembre de 2026.** El director cerró el [sprint 5](SPRINT-05.md#cierre-28-de-noviembre) y adelantó el port del runtime nativo ([revisión de ADR-004](../decisions/ADR-004-ruta-hibrido-luego-nativo.md)). La escalada al arquitecto es [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md). El director la aceptó el mismo día **salteando la prueba B**: se programa ya la capa de plataforma, y el *renderer* se elegirá sin ese dato. Lo que mostró la exploración ([native en Horizon](../research/native-en-horizon.md)):
- **La plataforma es abordable:**
  - la memoria plana entra en Horizon con la arena de Dekopon;
  - las fibras, el enlace estático del código y la superficie VI ya están resueltos;
  - audio, entrada, archivos y Vulkan sobre NXVK son adaptables.
- **El *renderer* no existe en `native`:** a `4115c4e`, la rama corre el juego sin imagen, y upstream no publica nada desde el 6 de noviembre. El *renderer* jugable de 4u-native es de khorne-hub. Elegir cómo se consigue el *renderer* es la decisión grande, y queda para cuando haya datos.

El híbrido sigue siendo la referencia jugable y el NRO de producción. Sus pendientes quedan anotados en el cierre del sprint 5, sin dueño, hasta que el director los retome.

**Objetivo del sprint:**
- **La plataforma sin imagen:** el runtime de `native` en la consola recorre la sesión dorada G1, del encendido al título, con la misma traza que en la PC.
- **No es objetivo de este sprint:** el *renderer* (etapa 2 de ADR-005) ni la interfaz de una pantalla, que va después del *renderer*.

**Sesiones de consola previstas** (el director prefiere pocas): S6-06 y S6-10 juntas, porque son dos NRO de prueba; después S6-09 con S6-11.

## Encargo para copiar ahora

> **Director: la SD y una sola sesión de consola**, según el [guion de S6-09](../testing/s6-09-g1-consola.md), que manda sobre lo de abajo. Por decisión del director (28 de noviembre), las sondas corren en la misma sesión que la primera prueba de S6-09.
> 1. **Antes**, con el lector de tarjetas (~5 min): copiá `artifacts/S6-09-20261128/sd/` a la raíz de la SD, ~2,77 GB. Con la SD todavía en la PC, avisale al agente, que la verifica contra `MANIFEST.sha256`.
> 2. **La sesión, en este orden:**
>    - la sonda de memoria, ×3 en frío;
>    - la de Vulkan, ×1;
>    - `svc_test`, ×1;
>    - G1 determinista, ×3 en frío;
>    - G1 en tiempo real, ×1.
>
>    Si la sonda de memoria falla, no se sigue con G1.
>
> Lo de las sondas, en detalle: Las manda el agente, cada una como `dekopon-game.nro`, con nxlink en segundo plano y sin *timeout*:
> 1. **Antes:** el *hotspot* encendido y la Switch conectada, en portátil, con el reposo en "Nunca". hbmenu **en modo aplicación**: mantené R mientras abrís un juego desde el menú HOME (el Álbum no sirve). Y, y avisale al agente.
> 2. **S6-06, la sonda de memoria** ([protocolo](../testing/s6-06-sonda-arena.md)): corre sola ~1–2 min y vuelve a hbmenu. Se repite dos veces más desde cero (cerrar el juego desde HOME, abrirlo con R, Y).
> 3. **S6-10, la sonda de Vulkan** ([qué imprime](../testing/s6-10-vkprobe.md)): Y otra vez; la pantalla queda negra unos segundos y termina sola. Si se cuelga, mantené HOME y cerrá el software.
> 4. **Al terminar:** apagá el *hotspot*, porque corta la VPN.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S6-01 · hecha | Agente | ADR-004 | **Exploración de sólo lectura**: qué le pide el runtime de `native` a la plataforma y cómo se traduce a Horizon, libnx y NXVK. Resultado: [native en Horizon](../research/native-en-horizon.md), [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) como propuesta y el [protocolo de la prueba B](../testing/s6-prueba-b-reloj-fijo.md). `tools/s407_capture.ps1` ahora registra el reloj de la GPU, y `tools/s407_gpu.py` saca de la comparación las capturas en que se movió (probado con datos sintéticos en Docker). Criterio: cada pieza marcada como resuelta, adaptable o nueva, con fichero y línea. |
| S6-02 · salteada (decisión del director, 28 de noviembre) | Director + agente | S6-01 | **Prueba B en la PC** ([protocolo](../testing/s6-prueba-b-reloj-fijo.md)): Azahar 2126.1.1 frente a 4u-native 1.0.2, con el reloj de la GPU fijo, la aldea a 3× y 6×. Criterio: valen las cuatro condiciones (reloj quieto en todas las capturas; el mismo reloj de memoria en las comparadas; 4u-native a 60 y a 144 dentro del ±10 %; el control de Azahar dentro del ±10 %), con la proporción R a 3× y 6×. Se anota como experimento nuevo, sólo con números. |
| S6-03 · salteada (decisión del director, 28 de noviembre) | Director + agente | S6-01; NRO del perfilador `8ad75a71` | **Prueba B′ en la consola** ([variante](../testing/s6-prueba-b-reloj-fijo.md#variante-en-la-consola-b-s6-03)): el A/B entre los *shaders* de hoy y los «como `native`», a 3× y 461 MHz, en la aldea y en el campo. Criterio: O (GPU fuera de las pasadas) y Δ (costo de los *shaders* de `native`) por escena, sin errores de Vulkan, y la base del campo cerca de E85. |
| S6-04 · antes de S6-12; espera el OK del director para la red | Agente | S6-01 | **Auditoría de la fuente de 4u-native** (`khorne-hub/4u-native`, `cd1b36ed`): clonarlo fuera del repositorio, como datos no confiables y de sólo lectura, y comparar su `mh4n/` con `native/` a `4115c4e`. Por módulo: qué agregó khorne-hub, la licencia de cada fichero, los términos de la sección 7, y qué hace su *renderer* integrado (caché de superficies, escalado, *renderer* como GPU, pantalla única). No se copia código. Criterio: una tabla por módulo con su origen, lista para la etapa 2 de ADR-005. |
| S6-05 · hecha: el director aceptó ADR-005 salteando la etapa 0 (28 de noviembre) | Director | S6-01 | **Decidir ADR-005:** aceptar las etapas, replantear C por su condición de revisión 1, o elegir H. Criterio: el estado de ADR-005 cambia, con la evidencia citada. |
| S6-06 · NRO listo (`ba9e6908`); falta la sesión de consola ([protocolo](../testing/s6-06-sonda-arena.md)) | Agente + director | S6-05 | **La ventana plana en la consola** (`memory_probe` v3, sobre la sonda de E15): un respaldo `AliasCodeData` de 256–400 MiB, una ventana de 4 GiB con `virtmemFindAslr`, 20 000 `Commit`/`Decommit` aleatorios de 4 KiB a 8 MiB con `svcMapProcessMemory`, la lectura de cero después de cada `Decommit`, y una escritura en `ventana + 0xFFFFFFFC` que cae en la guarda. Criterio: cero errores en tres arranques en frío, con los µs por llamada y el máximo de bloques anotados. |
| S6-07 · hecha (E87): 52 módulos sin imagen compilan y enlazan con devkitA64, sin avisos ([receta](../platform/native-switch-build.md)) | Agente | S6-05 | **La cadena de herramientas:** compilar con devkitA64 (GCC 15.2, en Docker) los módulos de `native` sin imagen (memoria, CPU, kernel, IPC, servicios, *loader*, DSP, `audio_out`, `input_live`) como bibliotecas estáticas. Los cambios van como parches en `runtime/switch_native/patches/`. Criterio: compilan; los errores de GCC frente a clang quedan resueltos o listados con su parche. Es compilación cruzada en la PC. |
| S6-08 · hecha (E88): `svc_test` igual en las tres variantes; el `.text` del juego −42,5 % ([prueba](../testing/s6-08-rc-native-pc.md)) | Agente | S6-05 | **El código en `RC_NATIVE`:** un `recomp.h` que funde el de `native` con `0004` (base local en `RC_ENTRY`, `RC_TICKF` por bandera) y una `CodeLibrary` estática que conserva la comprobación del CRC del `.text`. Criterio: en la PC, `svc_test` estático en `RC_NATIVE` da la misma salida que con JIT ([equivalencia](../testing/equivalencia-cpu-pc.md)); el C del juego compila con `-DRC_NATIVE`, con el tamaño del `.text` y del NRO anotados frente a E26. |
| S6-09 · NRO listos (`svc`, `g1` determinista, `g1-rt`) y la referencia de la PC (E89); falta la sesión de consola ([guion](../testing/s6-09-g1-consola.md)) | Agente + director | S6-06, S6-07, S6-08 | **El anfitrión mínimo de Horizon** en `runtime/switch_native/`, fuera de `native/`. Incluye:<br>• la memoria sobre la arena y el manejador de fallos;<br>• el temporizador de preempción y los hilos anclados a sus núcleos;<br>• los archivos, con un descriptor por hilo en vez de `pread`;<br>• `Runtime::Boot` con la GPU `null`.<br>La carpeta del juego la prepara el director con `prepare_game.py` y queda privada. Criterio: G1 sin imagen en la consola, con la misma traza de SVC e IPC que en la PC, en tres arranques en frío; la CPU por cuadro anotada frente al híbrido. |
| S6-10 · NRO listo (`5eba6b1a`); falta la sesión de consola, junto con S6-06 ([prueba](../testing/s6-10-vkprobe.md)) | Agente + director | S6-07 | **Lo que NXVK le da a plume:** `src/vkprobe` como NRO, con `vk_icdGetInstanceProcAddr` en vez de `dlopen`. Criterio: la tabla de Vulkan de [native en Horizon](../research/native-en-horizon.md) con valores medidos (D24S8, `nullDescriptor`, *interlock*, familias de cola, `present_wait`). |
| S6-11 · después de S6-09 | Agente + director | S6-09 | **Audio y entrada:** `StreamSink` hacia `audout`, remuestreado de 32 728 a 48 000 Hz, y `LiveInput` desde `PadState`, la pantalla táctil y el giroscopio. Criterio: sin imagen, la música del título suena 60 s sin cortes (contadores de *underrun* en cero) y el volcado de `InputState` sigue los botones y el táctil. |
| S6-12 · etapa 2 de ADR-005 | Arquitecto + director | S6-05, S6-09, S6-10 | **Elegir el *renderer*:** N1 (propio sobre `native`), N2 (el de 4u-native con su sección 7) o N3 (el `video_core` de Dekopon), con los datos de S6-02 a S6-04, S6-09 y S6-10. |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 5](SPRINT-05.md) · [Plan maestro](../PLAN.md)
