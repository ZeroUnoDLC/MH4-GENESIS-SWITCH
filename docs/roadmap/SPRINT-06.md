# Sprint 6 · El port nativo: medir, escalar y la plataforma sin imagen

**Estado al 28 de noviembre de 2026.** El director cerró el [sprint 5](SPRINT-05.md#cierre-28-de-noviembre) y adelantó el port del runtime nativo ([revisión de ADR-004](../decisions/ADR-004-ruta-hibrido-luego-nativo.md)). La escalada al arquitecto es [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md), en estado de propuesta. Lo que mostró la exploración ([native en Horizon](../research/native-en-horizon.md)):
- **La plataforma es abordable:**
  - la memoria plana entra en Horizon con la arena de Dekopon;
  - las fibras, el enlace estático del código y la superficie VI ya están resueltos;
  - audio, entrada, archivos y Vulkan sobre NXVK son adaptables.
- **El *renderer* no existe en `native`:** a `4115c4e`, la rama corre el juego sin imagen, y upstream no publica nada desde el 6 de noviembre. El *renderer* jugable de 4u-native es de khorne-hub. Elegir cómo se consigue el *renderer* es la decisión grande, y queda para cuando haya datos.

El híbrido sigue siendo la referencia jugable y el NRO de producción. Sus pendientes quedan anotados en el cierre del sprint 5, sin dueño, hasta que el director los retome.

**Objetivo del sprint:**
- **Cerrar la escalada con datos:** la prueba B en la PC, la B′ en la consola y la auditoría de la fuente de 4u-native. Con eso, el arquitecto y el director aceptan ADR-005, la cambian o replantean C.
- **Si se acepta, la plataforma sin imagen:** el runtime de `native` en la consola recorre la sesión dorada G1, del encendido al título, con la misma traza que en la PC.
- **No es objetivo de este sprint:** el *renderer* (etapa 2 de ADR-005) ni la interfaz de una pantalla, que va después del *renderer*.

**Sesiones de consola previstas** (el director prefiere pocas): S6-03; después S6-06 y S6-10 juntas, porque son dos NRO de prueba; y S6-09 con S6-11.

## Encargo para copiar ahora

> **Director, en la PC, sin la consola (~45 min).** La prueba B con el reloj de la GPU fijo, según el [protocolo](../testing/s6-prueba-b-reloj-fijo.md):
> - preparación (~10 min): NVIDIA en máximo rendimiento para `azahar.exe` y `MH4U.exe`, y `nvidia-smi -lgc 1500,1500` en una PowerShell de administrador;
> - seis capturas en la aldea quieta: Azahar a 3× y 6×; 4u-native a 3× y 6× con el tope en 60, y a 6× con el tope en 144; y Azahar a 6× otra vez como control;
> - al final, `nvidia-smi -rgc`.
>
> Si `-lgc` contesta *not supported*, se para y se pasa a la variante en la consola (S6-03).
>
> **Al terminar:** pasale al agente los tres números de "App" de Azahar y lo que dijo `nvidia-smi --query-gpu=clocks.gr,clocks.mem`.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S6-01 · hecha | Agente | ADR-004 | **Exploración de sólo lectura**: qué le pide el runtime de `native` a la plataforma y cómo se traduce a Horizon, libnx y NXVK. Resultado: [native en Horizon](../research/native-en-horizon.md), [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) como propuesta y el [protocolo de la prueba B](../testing/s6-prueba-b-reloj-fijo.md). `tools/s407_capture.ps1` ahora registra el reloj de la GPU, y `tools/s407_gpu.py` saca de la comparación las capturas en que se movió (probado con datos sintéticos en Docker). Criterio: cada pieza marcada como resuelta, adaptable o nueva, con fichero y línea. |
| S6-02 · lista | Director + agente | S6-01 | **Prueba B en la PC** ([protocolo](../testing/s6-prueba-b-reloj-fijo.md)): Azahar 2126.1.1 frente a 4u-native 1.0.2, con el reloj de la GPU fijo, la aldea a 3× y 6×. Criterio: valen las cuatro condiciones (reloj quieto en todas las capturas; el mismo reloj de memoria en las comparadas; 4u-native a 60 y a 144 dentro del ±10 %; el control de Azahar dentro del ±10 %), con la proporción R a 3× y 6×. Se anota como experimento nuevo, sólo con números. |
| S6-03 · lista | Director + agente | S6-01; NRO del perfilador `8ad75a71` | **Prueba B′ en la consola** ([variante](../testing/s6-prueba-b-reloj-fijo.md#variante-en-la-consola-b-s6-03)): el A/B entre los *shaders* de hoy y los «como `native`», a 3× y 461 MHz, en la aldea y en el campo. Criterio: O (GPU fuera de las pasadas) y Δ (costo de los *shaders* de `native`) por escena, sin errores de Vulkan, y la base del campo cerca de E85. |
| S6-04 · espera el OK del director para la red | Agente | S6-01 | **Auditoría de la fuente de 4u-native** (`khorne-hub/4u-native`, `cd1b36ed`): clonarlo fuera del repositorio, como datos no confiables y de sólo lectura, y comparar su `mh4n/` con `native/` a `4115c4e`. Por módulo: qué agregó khorne-hub, la licencia de cada fichero, los términos de la sección 7, y qué hace su *renderer* integrado (caché de superficies, escalado, *renderer* como GPU, pantalla única). No se copia código. Criterio: una tabla por módulo con su origen, lista para la etapa 2 de ADR-005. |
| S6-05 · espera S6-02 a S6-04 | Arquitecto + director | S6-02, S6-03, S6-04 | **Decidir ADR-005:** aceptar las etapas, replantear C por su condición de revisión 1, o elegir H. Criterio: el estado de ADR-005 cambia, con la evidencia citada. |
| S6-06 · bloqueada por S6-05 | Agente + director | S6-05 | **La ventana plana en la consola** (`memory_probe` v3, sobre la sonda de E15): un respaldo `AliasCodeData` de 256–400 MiB, una ventana de 4 GiB con `virtmemFindAslr`, 20 000 `Commit`/`Decommit` aleatorios de 4 KiB a 8 MiB con `svcMapProcessMemory`, la lectura de cero después de cada `Decommit`, y una escritura en `ventana + 0xFFFFFFFC` que cae en la guarda. Criterio: cero errores en tres arranques en frío, con los µs por llamada y el máximo de bloques anotados. |
| S6-07 · bloqueada por S6-05 | Agente | S6-05 | **La cadena de herramientas:** compilar con devkitA64 (GCC 15.2, en Docker) los módulos de `native` sin imagen (memoria, CPU, kernel, IPC, servicios, *loader*, DSP, `audio_out`, `input_live`) como bibliotecas estáticas. Los cambios van como parches en `runtime/switch_native/patches/`. Criterio: compilan; los errores de GCC frente a clang quedan resueltos o listados con su parche. Es compilación cruzada en la PC. |
| S6-08 · bloqueada por S6-05 | Agente | S6-05 | **El código en `RC_NATIVE`:** un `recomp.h` que funde el de `native` con `0004` (base local en `RC_ENTRY`, `RC_TICKF` por bandera) y una `CodeLibrary` estática que conserva la comprobación del CRC del `.text`. Criterio: en la PC, `svc_test` estático en `RC_NATIVE` da la misma salida que con JIT ([equivalencia](../testing/equivalencia-cpu-pc.md)); el C del juego compila con `-DRC_NATIVE`, con el tamaño del `.text` y del NRO anotados frente a E26. |
| S6-09 · bloqueada por S6-06 a S6-08 | Agente + director | S6-06, S6-07, S6-08 | **El anfitrión mínimo de Horizon** en `runtime/switch_native/`, fuera de `native/`. Incluye:<br>• la memoria sobre la arena y el manejador de fallos;<br>• el temporizador de preempción y los hilos anclados a sus núcleos;<br>• los archivos, con un descriptor por hilo en vez de `pread`;<br>• `Runtime::Boot` con la GPU `null`.<br>La carpeta del juego la prepara el director con `prepare_game.py` y queda privada. Criterio: G1 sin imagen en la consola, con la misma traza de SVC e IPC que en la PC, en tres arranques en frío; la CPU por cuadro anotada frente al híbrido. |
| S6-10 · bloqueada por S6-07 | Agente + director | S6-07 | **Lo que NXVK le da a plume:** `src/vkprobe` como NRO, con `vk_icdGetInstanceProcAddr` en vez de `dlopen`. Criterio: la tabla de Vulkan de [native en Horizon](../research/native-en-horizon.md) con valores medidos (D24S8, `nullDescriptor`, *interlock*, familias de cola, `present_wait`). |
| S6-11 · después de S6-09 | Agente + director | S6-09 | **Audio y entrada:** `StreamSink` hacia `audout`, remuestreado de 32 728 a 48 000 Hz, y `LiveInput` desde `PadState`, la pantalla táctil y el giroscopio. Criterio: sin imagen, la música del título suena 60 s sin cortes (contadores de *underrun* en cero) y el volcado de `InputState` sigue los botones y el táctil. |
| S6-12 · etapa 2 de ADR-005 | Arquitecto + director | S6-05, S6-09, S6-10 | **Elegir el *renderer*:** N1 (propio sobre `native`), N2 (el de 4u-native con su sección 7) o N3 (el `video_core` de Dekopon), con los datos de S6-02 a S6-04, S6-09 y S6-10. |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 5](SPRINT-05.md) · [Plan maestro](../PLAN.md)
