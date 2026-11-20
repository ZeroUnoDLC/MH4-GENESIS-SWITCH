# MH4 Genesis · Plan de ingeniería para Switch 1

Decisión propuesta al director técnico el 19 de noviembre de 2026. Los resultados reproducidos se registran en [Experimentos](EXPERIMENTOS.md). Un resultado publicado por un mantenedor conserva la categoría de documentación hasta reproducirlo aquí.

## 1. Resumen ejecutivo

Construir dos referencias antes de tocar el juego. Ejecutar en PC el backend recompilado de MH4UltimateDC y medir Dekopon sin modificaciones en la Switch. Después insertar en Dekopon **una sola sustitución**, el backend de CPU, conservando su memoria paginada, planificador, audio y GPU. Validar la unión con un programa libre de dos hilos que hace llamadas de sistema. El primer menú tiene valor cuando sabemos qué CPU lo ejecutó y podemos reproducirlo.

En paralelo, dedicar un ensayo acotado a la rama `native` de MH4UltimateDC. Ya tiene kernel, servicios, intérprete y renderizador propios. Si reproduce la misma traza funcional en Switch con menos adaptaciones, puede acortar directamente la etapa del runtime independiente. Portar dos plataformas completas en paralelo duplicaría la depuración. Elegir una implementación de producción al terminar el ensayo.

## 2. Investigación de repositorios

| Revisión inspeccionada | Hecho y consecuencia |
|---|---|
| MH4UltimateDC `main` = v0.1.7, `68251476` | **Código.** Emite C y ofrece un backend de Azahar. Puede delegar direcciones ausentes al intérprete. **Documentación.** El README informa cacerías en Windows y una ruta Android arm64. El hito antiguo de apertura de RomFS en PORT_ARCHITECTURE describe un estado anterior. |
| MH4UltimateDC `native`, `4115c4ec` | **Código.** Hay un segundo runtime con memoria plana, servicios, intérprete y gráficos. **Hipótesis.** Puede reducir el trabajo de extracción en Switch si resuelve la reserva virtual, el cambio de contexto y la presentación. |
| Dekopon `master`, `dfba28f5` | **Código.** Aplicación Switch con frontend libnx y selección de CPU para Switch. Vulkan/NXVK es la referencia. El backend deko3d ya existe parcialmente y tiene limitaciones documentadas en el propio CMake. **Pendiente.** Una cacería reproducible de MH4U en la consola del proyecto. |
| Azahar `master`, `396b4c3c` | **Código.** Referencia de arquitectura y servicios. MH4UltimateDC fija `5f3306d1` y Dekopon declara base 2126.1.1 (`3e574df8`). Hacer el diff entre esas revisiones antes de aplicar un parche a la fábrica de CPU. |

Las rutas, versiones, licencias y enlaces al código por SHA están en los informes de [MH4UltimateDC](research/mh4ultimatedc.md) y [Dekopon y Azahar](research/dekopon-azahar.md).

Otras referencias delimitan lo transferible. N64Recomp aporta el patrón de traducir funciones y proporcionar un runtime específico. Su decodificador MIPS y las interfaces gráficas y de sistema de N64 no resuelven el interworking ARM/Thumb, el IPC, las dos pantallas ni PICA200. OoT3D documenta una decompilación de otro título 3DS y sirve para evaluar organización de símbolos por versión. Mikage ofrece una segunda implementación 3DS para contrastar hipótesis. El backend Android del propio MH4UltimateDC es una comparación ARM64 más próxima para el compilador. [N64Recomp](https://github.com/N64Recomp/N64Recomp) · [OoT3D](https://github.com/zeldaret/oot3d) · [Mikage](https://github.com/mikage-emu/mikage-dev) · [Android en MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC/tree/68251476c441ef0c716967b8345f1b89988dc3c8/port)

## 3. Comparación técnica

| Responsabilidad | MH4UltimateDC | Dekopon | Azahar |
|---|---|---|---|
| Código del título | Generador, tablas por revisión, hooks y referencia en PC | Ejecuta el título como invitado | Ejecuta el título como invitado |
| CPU y memoria | Contrato RCtx/RHost, paginado en main, ruta plana en native | Selección Dynarmic para Switch e infraestructura de memoria invitada | Interfaces ARM, kernel, tablas de páginas y backends de referencia |
| Presentación | Ventana SDL/otros frontends en main, Plume en native | Pantalla, controles y salida de audio en Horizon | GPU PICA, servicios, GPU y audio adaptados por los forks |
| Papel en el sprint | Fuente de traducción y oráculo funcional | Base de comparación física y candidato para integrar | Oráculo del runner y fuente para resolver diferencias entre versiones |

## 4. Arquitectura propuesta

El directorio de una fase se crea cuando tiene un consumidor. Hoy existen `app/`, `tests/` y `tools/`. En la unión, `game/integration/` registra la tabla de funciones generada localmente. `runtime/dekopon/` adapta la fábrica de CPU y las callbacks del contrato existente. `runtime/switch_native/` recibe el primer servicio que pase una comparación A/B. `platform/` contendrá únicamente recursos del dispositivo que compartan dos implementaciones. El frontend posee ventana, mandos y audio. El contexto de sesión posee memoria, scheduler y recursos del título. Los módulos de plataforma nunca incluyen cabeceras generadas del juego.

Conservar un único propietario de cada página, hilo invitado y cola de GPU. Mantener la ABI C de upstream, con versión y tamaño explícitos, en vez de una clase virtual por instrucción. Los enteros invitados tienen ancho fijo y orden little-endian. Un puntero host puede medir ocho bytes y sólo vive detrás de la traducción. Validar accesos desalineados, cruces de página, páginas GPU vigiladas y wraparound. Mantener FPSCR, CPSR, TLS, LR y modo Thumb al ceder el control. Un hilo invitado puede estar suspendido con marcos C vivos, por lo que copiar sus registros resulta insuficiente.

Encapsular errores de C++ en el adaptador antes de devolver un código C. Encender por orden memoria, kernel, servicios, GPU/audio, CPU y frontend activo. Al cerrar, detener nuevas llamadas, señalar hilos, esperar trabajo pendiente, confirmar guardado y liberar recursos en orden inverso. En suspender/reanudar, pausar ticks invitados y revalidar dispositivos y swapchain. En pruebas, forzar fallo en cada inicialización y repetir la apertura de sesión.

Persistencia propuesta en SD por perfil y Title ID. El primer backend conserva la semántica FS y extdata de Dekopon. El sustituto escribe una generación nueva, verifica tamaños y hash, cierra los ficheros y cambia el índice con recuperación a la última generación válida. Probar interrupciones en cada paso y el disco lleno en un perfil desechable. Mantener guardado y extdata de una transacción bajo la misma generación cuando el título necesite coherencia.

## 5. Diagramas Mermaid

Arquitectura inicial. El runner de PC sirve como referencia externa.

```mermaid
flowchart LR
    A[Copias privadas y generación local] --> B[C del juego y tabla ARM/Thumb]
    B --> C[ARM_Recomp y RHost]
    C --> D[Memoria paginada y kernel Dekopon]
    D --> E[GSP y PICA200]
    D --> F[DSP, HID y FS]
    E --> G[Vulkan sobre NXVK]
    G --> H[Switch 1]
    F --> H
    I[Runner PC con JIT y recomp] -. trazas .-> C
```

Arquitectura final candidata.

```mermaid
flowchart LR
    A[C generado localmente] --> B[Despacho AArch64 y contrato de juego]
    B --> C[Memoria, tareas y reloj propios]
    C --> D[Servicios específicos de MH4U]
    D --> E[Entrada, guardados y audio libnx]
    D --> F[Traducción gráfica necesaria para el juego]
    F --> G[Backend validado en Tegra X1]
    E --> H[Aplicación NRO]
    G --> H
```

Flujo de decisión.

```mermaid
flowchart TD
    A[Pruebas sintéticas PC y NRO] --> B[Comparar CPU recompilada y referencia]
    A --> C[Probar límites de la rama native]
    B --> D{SVC, hilos y memoria coinciden}
    C --> E{Cabe y conserva la traza}
    D -->|Sí| F[Menú, aldea y cacería híbridos]
    E -->|Sí| G[Evaluar ruta directa con el mismo guion]
    D -->|No| I[Aislar primera divergencia]
    E -->|No| F
    I --> B
    G --> J[Elegir implementación por coste y cobertura]
    F --> J
    J --> K[Sustituir un servicio y repetir pruebas]
    K --> L[Build independiente y sesiones prolongadas]
```

## 6. Recompilación ARM a ARM64

**Sí para funciones cubiertas. Queda abierta la eliminación del intérprete durante una partida completa.** La traducción produce funciones C que operan sobre registros invitados en `RCtx`. El compilador de destino las convierte a instrucciones AArch64. Las llamadas conocidas pueden enlazarse entre funciones. Las indirectas pasan por una tabla de dirección y modo, con caché en puntos de llamada. Un destino ausente, código producido en ejecución o una revisión distinta pueden activar rutas alternativas. En main, una sesión puede incluso elegir enteramente la CPU estándar si la biblioteca no corresponde a la imagen.

El primer cambio Switch propuesto es enlazar **estáticamente en privado** la tabla de código y llamar a `rc_code_init`. Así se conservan el mapa de funciones y los callbacks y se elimina la dependencia inicial de cargar una DLL. El NRO resultante con código del título permanece local. Medir tamaño de secciones, relocaciones y tiempo de enlace. Compilar una unidad real con las opciones de aliasing, overflow y coma flotante de upstream, probar redondeo, NaN, exclusivas, acceso entre páginas, saltos indirectos y callbacks SVC. Después ejecutar `port/tests/svc_test.c` con dos hilos, comparar sus salidas y secuencia de eventos contra JIT. Registrar fallbacks, instrucciones interpretadas, ciclos y primer PC por modo. El modo estricto debe detenerse en el primer destino ausente.

El experimento incluido llama al generador real para dos funciones aritméticas originales y comprueba el despacho de la tabla. Es un ensayo más pequeño que el de hilos. Los detalles de compilador, fibras y ABI están en el [informe del recompilador](research/mh4ultimatedc.md).

## 7. Estrategia gráfica y hardware

Conservar las órdenes GSP y el estado PICA. Dekopon ya traduce ese flujo hasta una imagen de Switch. Empezar con una vista superior de 400 × 240 y la inferior de 320 × 240 a escala interna 1×, respetando el intercambio de buffers y la orientación de cada superficie. Componer ambas en portátil y dock. Para acciones táctiles, probar toque directo en portátil y cursor con mando en TV. Desactivar generación de cuadros y mejoras en la comparación de tiempos.

1. Capturar por escena draws, formatos, combinadores de textura, shaders de vértices, transferencias, profundidad, blending y presentaciones. Comparar capturas del mismo tick con la referencia, con tolerancia explícita por formato. Conservar los datos comerciales de diagnóstico en privado.
2. Medir compilaciones de shaders, fallos de caché, bytes de staging, cambios de render target, lecturas de vuelta y espera en fences. Si domina la primera compilación, probar caché versionada por estado PICA, versión del traductor y driver. Si domina la sincronización, probar anillos de buffers con fences por lote. Si domina la conversión de texturas, cachear por formato, disposición y generación de página, invalidando tras escrituras invitadas.
3. Probar deko3d sólo para la operación que domina una escena reproducible. Ensayo mínimo con textura, profundidad, buffer dinámico y comparación de la salida. deko3d exige gestionar memoria, comandos y shaders del dispositivo. Inventariar variantes dinámicas y su compilación antes de prometer paridad. Mantener NXVK si la muestra deko3d cuesta más memoria o empeora la latencia. [Guía de deko3d](https://github.com/devkitPro/deko3d/blob/master/Primer.md) · [NXVK](https://github.com/PalindromicBreadLoaf/nxvk/tree/switch/switch)

Switch 1 emplea la familia Tegra X1 con CPU ARMv8 Cortex-A57 y GPU Maxwell que comparte la RAM con la CPU. Trabajar con la capacidad física habitual de 4 GiB como contexto. Consultar en el proceso `InfoType_TotalMemorySize`, `UsedMemorySize`, `CoreMask` y tipo de lanzamiento. Medir en modo aplicación. El presupuesto de un applet puede ser mucho menor. Perfiles de referencia documentados incluyen CPU 1020 MHz y GPU 307/384 MHz portátil o 768 MHz dock. Registrar modo y frecuencia observada si está disponible. Medir SD con la tarjeta real usando cargas del juego, latencia p95 por tamaño de lectura y caché fría/caliente. [Hardware de Switch](https://switchbrew.org/wiki/Hardware) · [Tegra X1](https://forums.developer.nvidia.com/uploads/short-url/4pA0RhQeOC4TEwqPuGNml7uV4Nb.pdf) · [libnx](https://switchbrew.github.io/libnx/svc_8h.html) · [Perfiles de reloj documentados](https://github.com/retronx-team/sys-clk/blob/develop/README.md)

**Hipótesis de presupuesto inicial**, en MiB físicos de pico y sin contar dos veces páginas compartidas. Código y relocaciones 192, datos y páginas invitadas 256, texturas 192, buffers y superficies 128, runtime y pilas 128, audio 16, cachés de shaders y archivos 96. Total objetivo inicial 1008 MiB. Reservar además el 25 % del límite observado para variación y driver. Validar que la suma de categorías más el margen cabe y recalibrar con el mapa de enlace, heap, stacks y pico medido. La reserva virtual de 4 GiB en `native` exige una prueba específica de espacio **contiguo** y compromiso físico por páginas.

## 8. Toolchain y configuración

| Elemento y fase | Instalación y versión de referencia | Alternativa o límite |
|---|---|---|
| Git, obligatorio desde día 1 | Git for Windows o gestor Linux. Fijar SHA y submódulos. Git local detectado 2.53.0.2. | Archivos de fuente sirven para lectura, sin historia para comparar parches. |
| Python y pruebas upstream, obligatorios para generar | Python ≥3.10. En entorno virtual instalar pyelftools 0.32, pytest 8.4.2, unicorn 2.1.4, capstone 5.0.6. Aquí el intérprete fue 3.13.9. | Unicorn da referencia de CPU para entradas controladas. No modela la consola completa. |
| CMake, compilador y gestor de build | Sonda C11 y CMake ≥3.16. Dekopon CMake ≥3.25 y C++20. Referencia host CMake 3.31.6, Ninja 1.11.1, Zig 0.14.1 como driver Clang. En Linux instalar cmake, ninja-build, clang y lld. | GCC o MSVC sirven para la sonda C11 según soporte. Las pruebas completas de upstream requieren utilidades LLVM como llvm-readelf y llvm-objcopy. |
| devkitPro, obligatorio para NRO | Instalador oficial con desarrollo Switch o pacman de devkitPro con grupo switch-dev, devkitA64, libnx, switch-tools y switch-cmake. Registrar versiones exactas con pacman -Q, incluidos binutils y newlib. | Contenedor oficial devkitpro/devkita64 para build aislado. Registrar digest. El digest y conjunto compatible del híbrido se fijan al primer enlace real. |
| Portlibs, obligatorias para Dekopon | switch-freetype, switch-bzip2, switch-libpng, switch-zlib, switch-curl, switch-libjpeg-turbo y dependencias transitivas de pacman. NXVK genera sus propios archivos estáticos. | USB NTFS/ext4 opcional. GLES legado y deko3d experimental quedan fuera de la línea base. |
| Herramientas NXVK, fase gráfica | Usar el Dockerfile o imagen de su revisión para generadores host, Meson, Ninja, Rust y dependencias Mesa. Registrar el SHA de NXVK que efectivamente enlaza. | Podman en Linux es el camino documentado por el autor. Hay cliente Docker en esta sesión, sin motor accesible en la comprobación. |
| Diagnóstico y automatización | GitHub Actions opcional al tener remoto. CTest y pytest desde PC. Clang con ASan/UBSan en host y clang-tidy a través del paquete LLVM. Logs de ticks y tiempos por subsistema desde la primera integración. | aarch64-none-elf-addr2line/GDB con ELF y mapa de la misma build. Sesión remota sólo con stub compatible validado. Target Switch de Dekopon desactiva su GDBSTUB. El CI público no ejecuta hardware físico. |
| deko3d, posterior | Paquete deko3d de devkitPro cuando el ensayo gráfico lo justifique, ejemplos del mismo SDK. | NXVK proporciona la línea base. Una implementación Vulkan de escritorio no acredita soporte de todas sus extensiones en Horizon. |

El build de referencia debe registrar SHA del proyecto, submódulos reales, SHA independiente del driver, versiones de compilador, flags y hash del NRO/ELF. Reproducir desde una carpeta nueva antes de etiquetar el conjunto. Usar Docker para compilar el driver pesado y depurar la consola desde el host, evitando una dependencia innecesaria del reenvío de red del contenedor. [Instalador](https://github.com/devkitPro/installer/releases) · [Recetas de paquetes](https://github.com/devkitPro/pacman-packages) · [Imágenes oficiales](https://github.com/devkitPro/docker) · [Dependencias Python upstream](https://github.com/CompaLarios18/MH4UltimateDC/blob/68251476c441ef0c716967b8345f1b89988dc3c8/requirements.txt)

## 9. Organización multiagente

Un arquitecto (Astra) mantiene ABI, backlog y ADR. Un integrador (Opus o el agente C/C++ disponible) es dueño exclusivo de la fábrica de CPU en su rama. Un segundo agente (Sonnet o equivalente) trabaja en pruebas, automatización e instrumentación independiente. Un revisor (Sol) reproduce desde una carpeta limpia y compara contra el control. El diagnóstico lo asume el revisor hasta que haya suficientes trazas. El director aprueba cambios de arquitectura, opera la consola y valida controles, sonido y guardados. La asignación se hace por capacidades disponibles.

Una issue por cambio observable. Incluir problema, SHA base, entrada, comando, resultado esperado y criterio de reversión. Ramas cortas `sp1/<id>-<tema>`, una PR por contrato. El autor adjunta prueba y el revisor verifica también el caso de error. Limitar trabajo simultáneo al número de componentes sin escrituras compartidas. Para reanudar una sesión, leer [AGENTS](../AGENTS.md), el último experimento y la primera tarea abierta en la sección 14.

## 10. CI/CD y automatización

**Automático en PC:** compilar C11, ejecutar CTest y la pareja sintética recompilada, analizar warnings, comparar trazas por hilo, producir manifiesto y hash. En runner con devkitPro fijado, producir NRO, ELF con símbolos y mapa. Publicar sólo artefactos construidos con entradas sintéticas desde una lista permitida. Los ejecutables derivados del título sólo en build local privado.

**Semiautomático:** en red local, abrir el receptor de hbmenu y transferir con nxlink. Una app que inicialice socket y nxlinkStdio puede enviar stdout al host. La sonda inicial muestra el resultado en pantalla. Alternativa sin red: copiar NRO a SD y usar registro/fotografía del resultado. En integración escribir logs acotados a SD al terminar las escenas, con encadenamiento por build, ejecución e hilo. Simbolizar fallos con direcciones relativas según la base del módulo cargado. Reintentar una vez la transferencia; conservar ambos intentos si el fallo es de ejecución. [hbmenu](https://github.com/switchbrew/nx-hbmenu) · [switch-tools](https://github.com/switchbrew/switch-tools)

**Humano:** confirmar perfil de lanzamiento y versión de la consola, iniciar cada serie, operar dock/portátil, validar tacto, sonido y sesiones largas, recuperar el registro tras un cuelgue. Diagnóstico del agente: escoger primera divergencia reproducible, formular una hipótesis, cambiar una variable y repetir el mismo guion.

## 11. Roadmap completo

| Ventana orientativa | Entrega y dependencia técnica | Puerta de salida |
|---|---|---|
| Semana 1, A | Sonda y controles PC/Switch, esquema de build y páginas/fibras | Mismo resultado de prueba en hardware o primer fallo localizado y reproducible |
| Semana 2, A | Inyectar backend recompilado en una rama acotada de Dekopon y ejecutar svc_test | Eventos y salidas por hilo coinciden, backend y contador de fallbacks visibles |
| Semana 3, A | Cargar revisión privada del título, iniciar servicios y abrir RomFS | Registro de región, hash correcto, primera lectura válida y cuadro comprobable |
| Semana 4, A/B | Llegar al menú con controles y audio, o fijar primer bloqueo por PC/SVC | Tres arranques en frío y ruta reproducible para elegir partida |
| Mes 2, B | Aldea, misión, combate, retorno y persistencia | Restaurar perfil de prueba en otra sesión y completar recorrido dos veces |
| Mes 3, B/C | Ampliar escenas, medir cachés y comparar primer servicio nativo | Cacería repetible y al menos una sustitución reversible con evidencia A/B |
| C/D | Orden candidato: entrada y segunda pantalla, lectura de archivos, audio de salida, guardados, reloj/hilos, memoria, GPU | Cada servicio debe igualar trazas o salidas y quedar aislado por build. Cambiar orden si una medición lo justifica |
| D/E | Retirar core genérico al haber reemplazado sus consumidores. Ejecutar build estricta y suite de estabilidad | Arranque, cacerías, cierre y guardados correctos con el conjunto independiente |

Las ventanas indican qué intentar. Si falla una puerta se trabaja en esa dependencia y se actualiza la previsión desde el último experimento válido.

## 12. Primeras 72 horas

La [guía de ejecución](integration/arranque.md) contiene los comandos y los identificadores completos. En las horas 0–12 reproducir la sonda y la traducción, inspeccionar RCtx, rc_dll.c y ARM_Recomp. En las horas 12–24 generar el NRO de la sonda y capturar resultado físico. En 24–48 compilar el runner con el Azahar fijado por MH4UltimateDC, ejecutar el programa libre svc_test con ambos backends y registrar la primera diferencia. Obtener además una referencia física de Dekopon. En 48–72 probar la fábrica de CPU, una página lenta y el cambio de dos fibras. Si falta consola o toolchain, avanzar el runner y conservar la comprobación física como pendiente identificable.

## 13. Primera semana

| Día | Objetivo y trabajo | Responsable | Requiere | Entrega aceptada |
|---|---|---|---|---|
| 1 | Fijar fuentes y reproducir las sondas | Pruebas + revisor | PC | Comando limpio y salidas conocidas |
| 2 | Crear NRO de prueba, lanzar en modo aplicación y registrar memoria | Integrador + director | devkitPro y Switch | Hash de build y resultado físico con modo anotado |
| 3 | Correr svc_test en el runner PC y establecer control físico de Dekopon | Pruebas + director | Runner y NRO de control | Trazas por hilo y ficha de escena o fallo concreto |
| 4 | Registrar código generado estático y comprobar selección de backend | Integrador | Días 1–3 | Dos funciones ejecutadas en Switch, contador de fallbacks verificable |
| 5 | Probar dos hilos, ticks y acceso entre páginas, incluido fallo | Integrador + revisor | Día 4 | Estado tras reanudación coincide y error se localiza por PC |
| 6 | Ensayar memoria y símbolos de native, cotejar coste con el híbrido | Arquitecto + pruebas | Día 2 | Medidas de espacio, compromiso y lista de adaptaciones |
| 7 | Repetir en entorno limpio y decidir rama del siguiente sprint | Revisor + director | Días 4–6 | ADR con evidencia, regresiones y responsable del próximo bloqueo |

## 14. Backlog inicial listo para asignar

| Prioridad / issue | Alcance y dueño | Depende de | Cierre verificable |
|---|---|---|---|
| P0 G01 | Reproducir sonda de ABI y emisor en host. Pruebas | Checkout fijado | Salida reproducible, error no enmascarado, sin datos comerciales |
| P0 G02 | Empaquetar y ejecutar sonda en NRO. Integrador/director | G01, devkitPro | Hash de NRO y salida física guardados |
| P0 G03 | Fijar NXVK enlazable y control de Dekopon. Plataforma | Driver y Switch | Link limpio o fichero/símbolo faltante concreto, después ejecución documentada |
| P0 G04 | Ejecutar svc_test con recomp/JIT en PC. Pruebas | G01 y runner | Misma salida por hilo, incluidas VFP y exclusivas |
| P0 G05 | Registrar tabla estática y seleccionar recomp en Switch. Integrador | G02 | Retorno correcto y cero fallbacks para el fixture |
| P0 G06 | Adaptar dos fibras y callbacks SVC en Dekopon. Integrador | G03–05 | Traza reproducible de dos hilos y callback lento correcto |
| P1 G07 | Medir reserva contigua/commit del runtime native y cotejar guardado de referencia. Arquitecto | G02, fixture de guardado | Mapa de memoria y resultado comparativo, propuesta de rama |
| P1 G08 | Cargar revisión privada, hash y RomFS. Integrador | G06 o ruta native validada | Arranque trazable, revisión errónea rechazada, fichero de prueba leído |
| P1 G09 | Recorrer menú–aldea–cacería–retorno con perfil desechable. Director/revisor | G08 | Vídeo o hitos de escena, guardado recargable y trazas |
| P1 G10 | Comparar p99 y memoria en ambos modos, primer servicio nativo. Diagnóstico | G09 | Tres repeticiones por modo, cambio reversible y regresión comprobada |

## 15. Matriz de riesgos

Estimaciones cualitativas iniciales. A/M/B indican probabilidad alta, media o baja. El impacto **límite** puede impedir el objetivo final o su distribución. **Demora** afecta la siguiente entrega. Cada fila define qué evidencia cambia la decisión.

| Riesgo | Prob. / impacto | Síntoma y detección temprana | Mitigación | Alternativa y disparador de cambio |
|---|---|---|---|---|
| Acoplamiento Azahar | A / límite | Para un SVC aparecen dependencias cruzadas de todo el core en el mapa de enlace | Portar fábrica mínima y medir dependencias | Si extraer un servicio exige dos schedulers, evaluar native completo |
| Cobertura del recompilador | A / límite | PC ausentes, instrucciones interpretadas por escena | Censo de destinos, añadir entradas y difftest | Si se genera código dinámico continuamente, retener fallback acotado y revisar meta estricta |
| ABI | M / límite | Versión/tamaño inválidos o primer retorno incorrecto | Compilar ambas mitades con el mismo header y verificar offsets y flags | Si dos ABI divergen, adaptadores por versión |
| Direcciones | A / límite | Falla al cruzar páginas o al cambiar modo Thumb | Rutas lenta/rápida y pruebas de límites | Si falla reserva plana, usar RC_PAGED y medir el coste |
| Presión de RAM | A / límite | Pico de uso, OOM o fragmentación tras transiciones | Contadores por categoría, cachés limitadas | Si no cabe el mínimo con margen en modo aplicación, segmentar código/datos o reducir duplicación |
| Gráficos | A / límite | Imagen negra en equipamiento, formatos o sincronización | Captura por tick y renderer de referencia | Si NXVK falla una operación esencial, implementar sólo esa ruta o evaluar otro backend |
| Hilos y tiempo | A / límite | Cuelgue al abrir misión, desorden de eventos | Verificar dos fibras, cronología y suspensión | Si falla la semántica de pila, adaptar mecanismo de contexto antes de cargar el juego |
| Audio | M / demora | Underruns, deriva o salida silenciosa | Medir latencia y profundidad, validar DSP y salida por separado | Si persiste con ring sano, volver al DSP de referencia |
| Guardados | M / límite | Perfil ilegible tras reinicio o extdata incoherente | Generaciones, backups, pruebas de interrupción | Si falla una restauración, conservar backend FS previo y bloquear migración de datos reales |
| Rendimiento | A / límite | p99 elevado a 1× con reloj normal | Perfil CPU/GPU por escena, A/B un cambio | Si domina trabajo fijo del core, priorizar su extracción; si domina GPU, acotar ruta gráfica |
| Homebrew | M / límite | Recursos distintos en applet o API no disponible | Consulta de recursos y modo al arrancar | Si la ruta requiere un permiso ausente, volver a interfaces públicas soportadas |
| Compilación cruzada | A / demora | Símbolos POSIX, TLS, DSO o relocaciones incompatibles | Enlace estático mínimo y mapa | Si el NRO completo excede límites, medir agrupación de unidades y carga modular privada |
| Revisiones incompatibles | A / demora | Parches fallan o cambian interfaces | SHA, diff por interfaz y submódulos | Si divergen, mantener un puente pequeño por revisión |
| Diagnóstico limitado | M / demora | Cuelgue sin traza o sin símbolos | ELF y mapa por build, anillo de eventos | Si no se reproduce en PC, reducir a secuencia de entradas en hardware |
| Errores de agentes | A / demora | Falsa prueba verde o fallback silencioso | Revisor independiente, aserción del backend y caso negativo | Si faltan resultados físicos, declarar hito parcial |
| Dependencia indocumentada | A / demora | CMake pide librería que Git no trae | Build limpio, manifiesto de proveedor y binarios | Si NXVK no queda fijado, ensayar CPU con renderer software y mantener pendiente la GPU |
| Licencias y contenido | M / límite | Binario contiene datos del título o componente incompatible | Inventario por archivo y build local del usuario | Si los términos no permiten distribución, excluir componente o distribuir sólo herramientas compatibles |

## 16. Plan de contingencia

Evaluar un camino por su siguiente prueba observable. Si la tabla estática funciona y falla el parche de CPU, portar sólo el punto de creación de ARM_Interface y probar sin frontend. Si falla la fibra en Switch, probar cambio cooperativo con dos pilas en un ejecutable aislado y conservar el scheduler invitado. Si falla el shader, continuar CPU y servicios con framebuffer de referencia mientras se reduce una captura al draw problemático. Si falta cobertura, ejecutar temporalmente el backend alternativo con contadores visibles y derivar casos para el traductor. Seguir entregando diagnósticos de Dekopon puro como control.

Asignar a cada hipótesis dos experimentos acotados con un criterio de descarte y un registro del coste. Un cambio que exija rehacer simultáneamente GPU, kernel y memoria antes de poder comparar un solo cuadro se difiere. Reabrir la ruta nativa cuando reproduzca la misma primera misión y guardado en PC y pase los límites de memoria en Switch.

## 17. Estimaciones

Rangos acumulados desde disponer de fuentes y acceso regular a la consola. Son previsiones de planificación, con un integrador, revisión independiente y operación física varios días por semana. La incertidumbre crece tras la primera cacería.

| Resultado | Optimista | Realista | Pesimista |
|---|---|---|---|
| Primera compilación host | Horas | 1 día | 3 días |
| Primer ejecutable NRO sintético | 1 día | 2–5 días | 2 semanas |
| Primer arranque de código del título | 4–10 días | 3–6 semanas | 3 meses o bloqueo |
| Primer menú | 1–3 semanas | 1–3 meses | 6 meses o bloqueo |
| Primera cacería | 3–6 semanas | 2–5 meses | 9–15 meses |
| Híbrido jugable | 1–3 meses | 4–9 meses | 12–24 meses |
| Híbrido estable | 3–6 meses | 8–15 meses | Más de 2 años |
| Primer componente propio de plataforma en juego | 2–4 semanas | 1–3 meses | 6 meses |
| Runtime parcialmente nativo | 3–6 meses | 9–18 meses | Más de 2 años |
| Independencia de Azahar | 6–15 meses | 18–36 meses | Plazo abierto |
| Port nativo estable | 1–2 años | 2–4 años | Puede resultar inviable con estos recursos |

Recalcular tras G06 y G09 con datos sobre cobertura, ejecución del fallback, tamaño de código, tiempo de build y frecuencia de pruebas físicas. Los escenarios tardíos dependen del progreso de la rama native, la persistencia y la paridad gráfica.

## 18. Aspectos legales y distribución

MH4UltimateDC declara GPL-3.0-or-later para su trabajo. Dekopon declara GPL-2.0-or-later y especifica que activar LSFG cambia el binario a GPL-3.0-or-later. Azahar requiere revisar el commit y los avisos por fichero, incluidos cambios de licencia entre la base histórica y master. NXVK conserva las licencias de Mesa y declara GPL-2.0-or-later para las incorporaciones del fork. libnx y switch-tools publican avisos ISC, deko3d usa zlib y libstdc++ aplica GPL con excepción de runtime bajo sus condiciones. Auditar también newlib y transitivas enlazadas en el manifiesto real. Usar Python, Git, CMake, Ninja o el compilador para construir no concede derechos sobre el juego ni determina por sí solo la licencia del ejecutable. [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC/blob/68251476c441ef0c716967b8345f1b89988dc3c8/README.md) · [Avisos Dekopon](https://github.com/PalindromicBreadLoaf/dekopon/blob/dfba28f5e5342310c1ccff5963363be8512862f6/THIRD_PARTY_NOTICES.md) · [NXVK](https://github.com/PalindromicBreadLoaf/nxvk/tree/switch/switch) · [libnx](https://github.com/switchbrew/libnx/blob/master/LICENSE.md) · [deko3d](https://github.com/devkitPro/deko3d/blob/master/LICENSE) · [GCC](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html)

Diseño de entrega: distribuir las herramientas propias y, tras revisión de licencias, un runtime sin contenido del juego. Cada usuario aporta localmente archivos autorizados de su copia base y actualización compatibles. Comprobar región y hash antes de generar C y enlazar localmente. Rechazar versiones desconocidas con un diagnóstico. Excluir también intermedios, NRO privados, símbolos y volcados con contenido del título. De un binario cubierto por GPL que sí se distribuya, entregar la fuente correspondiente exacta, modificaciones, avisos e instrucciones/scripts de compilación conforme a la versión aplicable. Guardar manifiesto de entradas y archivos del paquete. La licitud de obtener y usar copias locales depende de la jurisdicción y los permisos concretos; la disponibilidad del código público no resuelve esa cuestión. [Política del proyecto upstream](https://github.com/CompaLarios18/MH4UltimateDC/blob/68251476c441ef0c716967b8345f1b89988dc3c8/docs/LEGAL.md) · [Texto de la licencia](https://github.com/CompaLarios18/MH4UltimateDC/blob/68251476c441ef0c716967b8345f1b89988dc3c8/LICENSE)

## 19. Criterios de éxito

| Nivel | Prueba y aceptación propuesta |
|---|---|
| 1. Compilación | Checkout fijado genera host, ELF y NRO, manifiesto y hashes. |
| 2. Runtime | ABI, memoria, dos hilos, SVC, temporizador, cierre/reapertura y caso negativo pasan. |
| 3. Arranque | Tres arranques en frío alcanzan menú y aceptan la primera acción, con backend confirmado. |
| 4. Básico | Cámara, tacto o equivalente en dock, movimiento, arma y audio funcionan en una misión completa. |
| 5. Jugable | Menú → aldea → equipo → cacería → recompensa → guardado → reinicio conserva inventario y avance. Repetir en portátil y TV, más una misión distinta, una derrota y un cambio de área. |
| 6. Estable | Objetivo inicial de 3 sesiones de 2 h por modo, 20 transiciones y 10 guardar/cargar por build candidata. Cero bloqueos, corrupción y crecimiento sostenido tras calentar cachés. Extender cobertura a progresión de rangos, mapas y monstruos antes de declarar compatibilidad completa. |
| 7. Rendimiento | Tres ejecuciones de 5 min por escena y modo tras calentamiento, más arranques fríos separados. A 1× y relojes normales, objetivo media ≥29,7 FPS, p95 ≤35 ms, p99 ≤40 ms y ≤1 intervalo >50 ms por minuto de juego activo. Etiquetar cargas aparte y reportarlas. Segmentar menús con frecuencia propia. Adjuntar mínimos instantáneos, CPU por hilo, GPU si hay timestamps válidos, picos RAM, underruns, espera de sincronización y carga mediana/p95. |
| 8. Regresiones e independencia | Cada sustitución conserva guiones, guardados y salida dentro de tolerancia. Para declarar nativo: build sin core Azahar/Dekopon y sin backend de CPU de respaldo, mapa y dependencias revisados, modo estricto pasa corpus declarado y sesiones prolongadas. Registrar operaciones de hardware aún traducidas. |

Contar cuadros nuevos del juego y medir el intervalo de presentación correspondiente con reloj monótono. FPS medio = 1000/media de intervalos en ms. Registrar además cuadros duplicados y latencia de presentación. Alternar orden A/B, misma versión de juego, partida, escena, entradas, reloj y estado de caché. Comparar dispersión entre repeticiones antes de atribuir una mejora. El script `python tools/frame_times.py captura.csv` lee una columna `frame_ms` y calcula percentiles por rango más próximo. El paso a 60 FPS requiere medir lógica, animación, audio y consumo a 16,67 ms por cuadro.

## 20. Primeras acciones concretas

El sprint empieza en G01–G04. El agente de pruebas reproduce primero los resultados registrados. El integrador prepara el NRO de G02 y registra su hash. La intervención del director consiste en ejecutar esa misma build en Switch 1 y devolver el resultado, el modo de lanzamiento y las versiones de entorno. Con esos datos se puede decidir si el siguiente fallo pertenece al empaquetado, al backend de CPU o a la plataforma. El primer merge de juego exige G05 y G06. [Comandos del sprint](integration/arranque.md) · [Registro de resultados](EXPERIMENTOS.md)
