# Un .exe de Windows que construye el NRO del jugador, sin Docker (S7-09c, parte 0)

Estado: **construido y verificado en esta PC (S7-09d, 11 de diciembre de 2026; resultados en la sección 9).** La parte 0 (S7-09c) lo diseñó; el director aprobó todas las recomendaciones: **GCC 16.1 (devkitA64 r30) para todo**, *toolchain* recortado dentro del `.exe`, primera entrega sin firmar, Docker para Linux y macOS (el `.ps1` se retiró). **Condiciones para publicar, cumplidas el 29 de diciembre:** la revisión de licencias de PLAN §18 (sección 6), aprobada por el director, y una sesión de consola con un NRO del `.exe` ([E204](../EXPERIMENTOS.md)). El director informa que tiene el permiso de devkitPro para redistribuir su *toolchain* (*reported by the director on 11 December; the written record stays with the director*).

Lo medido está en `artifacts/S7-09-20261210/exe/` (privado, ignorado por Git): `PROGRESS.md`, `logs/`, los *scripts* (`probe-nogame.sh`, `bench_compile.py`, `link_win.py`) y una carpeta `private/` con material derivado del juego que **no sale de ahí**. Lo que no se pudo comprobar va marcado **[?]**; las estimaciones, **[est.]**.

## 1. El corte: qué entra al enlace del NRO y qué viene del juego (pregunta 1)

El enlace final es **una sola orden** de `g++` (sacada de `ninja -t commands mh4u_native_runner_nx_nro`, guardada en `logs/link-commands.txt`), más `nacptool` y `elf2nro`. Entradas:

| Entrada | Cuántas | Del juego | Qué es |
|---|---|---|---|
| `libmh4n_*.a` (módulos del runtime, con `fmt`) | 82 + `fmt` = 83 archivos, 598 MB con depuración, **30 MB** sin ella | **No** | el árbol de 4u-native `cd1b36ed` + los 151 parches, compilado |
| 18 archivos de NXVK (`libnvk.a` y 17 de apoyo) y `libz.a`, `libexpat.a` | 20 | **No** | el controlador de Vulkan; **48 MB** sin depuración, hechos «gruesos» (los de la compilación son delgados, con rutas a los objetos) |
| `main.o`, `switch_entry.o`, `nvk_compat.o` | 3 | **No** | 200 KB |
| **`libcode.a`** (209 objetos, 171 MB) | 1 | **Sí** | el C del juego compilado, con `pica_native.o` dentro |
| libnx, libc, libm, libstdc++, libgcc, `switch.specs`, `switch.ld` | — | No | del *toolchain* de devkitA64 |
| `nacptool`, `elf2nro`, `default_icon.jpg` | — | No | herramientas de switch-tools |

**Lo que deriva del juego es sólo `libcode.a`:** el C de `emit_game.py` (a partir del `code.bin` y el exheader de la actualización) y `pica_native.c` (de `romfs.bin`, la hoja `LtShaderPackage.lfx`). Nada más: ni cabeceras generadas, ni tablas de funciones ni direcciones.

**Comprobación (no sólo lectura de código).** `logs/probe-nogame.log`: en mi volumen `mh4g-build-work` recompilé el *runner* completo configurando `-DMH4N_STATIC_CODE_LIBRARY` con una biblioteca vacía de juguete (una función, sin juego, sin tabla de PICA). Resultado: **363 objetos, 0 diferencias** con los del NRO real (`sha256sum` de cada `.o`). Los archivos `.a` difieren en bytes pero **sólo en la cabecera de `ar` (la fecha)**: los miembros son idénticos en los **83 archivos** (`logs/archive-members.txt`). Es decir, **el runtime no necesita ningún archivo del juego al compilarse**.

Por qué es así, del código: `MH4N_STATIC_CODE_LIBRARY` sólo se usa en `target_link_libraries` (`native/src/cpu/CMakeLists.txt:41-42`, `native/runner/CMakeLists.txt:104-105`); la tabla de PICA es una referencia **débil** (`cpu/code_library.cpp:41,81`) que el enlace fuerza con `-Wl,-u,pica_native_table`; ningún `CMakeLists` lee `romfs`, `code.bin` ni el exheader (las menciones son comentarios). Los pasos generados al compilar (`ih_handlers.c` de `cpu_interp`, `embedded_*.cpp` de los archivos de sistema, `output_stage_glsl.cpp`) usan datos del repositorio, no del juego; `mh4n_version.h` guarda `git describe`, que sin Git da «unknown» (la herramienta de Docker ya fija `GIT_DIR=/nonexistent` por esto, S7-09b).

**Consecuencias de diseño.**
1. Se pueden **construir de antemano y distribuir** las 83 + 20 bibliotecas y los 3 objetos (sin contenido del juego), con la condición de licencias de la sección 7.
2. En la PC del jugador **no hace falta CMake ni Ninja**: basta repetir la orden de enlace con las rutas cambiadas. Lo probé en Windows: `link_win.py` reescribe la orden, arma `libcode.a` con `ar`, enlaza con `g++` de devkitA64 y crea el NRO con `nacptool` y `elf2nro`: **enlace en 8 s, NRO de 142 301 381 bytes** (`logs/` y `private/link-win/`).
3. Las bibliotecas «delgadas» de NXVK hay que publicarlas como archivos completos (lo hice con el modo MRI de `ar`) y las del *runtime* con `strip --strip-debug` (598 MB → 30 MB).
4. Todo lo que sale del Python generador viene de **árboles ya parcheados**: `pica_native.py` del árbol `cd1b36ed` **sin** nuestros parches produce 45 puntos de entrada (47 al intérprete); con ellos, 155 (1 al intérprete), como el NRO del orquestador. Por eso el `.exe` lleva el `tools/` parcheado (sección 4), no el de upstream.

## 2. El *toolchain* en Windows (pregunta 2)

**Instalado en esta PC** (sólo lectura, `C:/devkitPro`): devkitA64 **r30**, `devkita64-gcc` **16.1.0-1**, binutils 2.46.0, newlib 4.6.0.20260123-4, **libnx 4.12.0-1**, switch-tools 1.13.1-1, deko3d 0.5.0-1, `msys2` de devkitPro (2.10.0). **No** está la imagen pinada del proyecto: allí devkitA64 es r29.2 con **GCC 15.2.0** (`devkita64-gcc 15.2.0-7`, binutils 2.45.1-2, libnx 4.12.0-1; `dkp-pacman -Q` en la imagen). **No instalé ni actualicé nada.**

**¿Compila el C generado y enlaza un NRO igual al de Docker?** Compila y enlaza; **igual, no**:
- Las 210 fuentes (209 + `rc_dll.c`) compilan con el GCC 16.1 de Windows con las mismas banderas (`s6_native.sh:349-351`): **0 fallos** (`logs/bench-win-j8.txt`, `-j4.txt`); los objetos son **idénticos entre una corrida de 4 y una de 8 trabajos** (determinista).
- El NRO enlazado (arriba) sale **385 KB mayor** que el de Docker (142 301 381 contra 141 916 357 bytes): `.text` 126 098 056 contra 125 721 672 (+0,3 %), `.rodata` y `.data` casi iguales. La diferencia es **el compilador (16.1 contra 15.2) y la libstdc++/libgcc/newlib del enlace**, no «fecha y *build-id*». Así que el criterio «igual salvo *build-id* y fecha» **sólo se puede cumplir con el mismo GCC 15.2 en Windows, que hoy no se puede obtener** (abajo).
- **Mezcla de versiones:** el NRO de prueba tiene objetos del juego en 16.1 y bibliotecas del *runtime* de 15.2 con la libstdc++ de 16.1. El enlace pasa; que **corra** en la consola no está probado **[?]**. La solución limpia es construir las bibliotecas de antemano **con el mismo GCC que se entrega**.

**Tres formas de dar el compilador al jugador:**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A. Llevarlo en el instalador** | recortado: `cc1` (38 MB), `g++`/`gcc`, `collect2`, `as`/`ld`/`ar`/`strip`, libgcc, libstdc++, newlib, libnx, `elf2nro`, `nacptool` | Sin red, sin depender de devkitPro; versión fija | **GPL-3 (GCC, binutils):** hay que ofrecer la fuente exacta de lo que se entrega (devkitPro publica las suyas; hay que fijarlas) y los avisos. Pesa: el paquete completo son 89,6 MB de `gcc` + 6,1 + 0,8 + 9,9 (libnx) = ~107 MB comprimidos, 413 MB instalados; recortado **[est.]** 40–60 MB comprimidos. Que devkitPro **permita redistribuir sus binarios** no se pudo verificar (ver abajo) |
| B. Bajarlo en el primer arranque de los *servidores* de devkitPro | los paquetes `.pkg.tar.zst` de `pkg.devkitpro.org` | El instalador no lleva GPL ajena | **No se puede fijar la versión:** la base de datos del repositorio (`dkp-windows.db`, que sincronicé aquí) sólo lista **una** versión de cada paquete (`devkita64-gcc 16.1.0-1`), y no hay un historial público; mis consultas directas a `pkg.devkitpro.org` por `curl` dieron 403 (probablemente filtran clientes que no son `pacman`; no es evidencia de política). Cuando salga otra versión, el enlace con bibliotecas viejas puede romperse. Necesita red y que el servidor siga |
| C. LLVM clang/lld | un `clang` + `lld` de Windows con destino `aarch64-none-elf` y el *sysroot* de newlib/libnx | Licencia permisiva (Apache-2.0 con excepciones LLVM) y compilador más pequeño **[est.]** | **Nueva verificación completa del C generado:** la corrección del C está comprobada con GCC (E26, G1 determinista `083bb72d`/`221f8e01`/`3263684a`); el C usa `-frounding-math`, `-ffp-contract=off` y el comportamiento de GCC; habría que rehacer G1 y la prueba en consola. **No lo probé:** no hay clang instalado aquí y no instalo nada |

**Recomendación: A, con la versión que entreguemos fijada y las bibliotecas reconstruidas con ella.** Concretamente:
1. Elegir **un** GCC de Windows (el 16.1.0-1 que está aquí, `sha256 4ccf7ee6…` en la base de devkitPro; o uno que pueda volver a obtenerse) y **reconstruir las bibliotecas de antemano con ese mismo GCC** (en una imagen de Linux con `devkita64-gcc 16.1.0`), de modo que objetos del juego y del *runtime* salgan del mismo compilador. Eso exige repetir G1 (PC) y una sesión de consola con ese NRO.
2. Antes de llevar los binarios de devkitPro, **preguntarles por escrito** si se pueden redistribuir sin cambios: no pude confirmar su política (su wiki devolvió 403 a mi lector; la búsqueda sólo dio que el *Getting Started* pide no redistribuir binarios que uno mismo compile de sus *buildscripts*, y un mensaje de 2010 de su equipo sobre la GPL de los *buildscripts*). **Marcado como pendiente de la revisión de licencias.**
3. Si devkitPro no lo permite: B con las versiones que existan ese día, aceptando que no es reproducible, o C como proyecto aparte.

## 3. El Python generador (pregunta 3)

Medido con `ast` sobre los archivos que cada generador importa (`logs/python-audit.txt`) y ejecutando los tres en **Python 3.13.9 de Windows** (sin Docker, sobre los árboles de `mh4g-build-src` copiados):

| Generador | Fuente fijada | Licencia | Más allá de la biblioteca estándar | Python mínimo |
|---|---|---|---|---|
| `prepare_game.py` (+ `blz`, `exheader`, `extract_ncch`) | MH4UltimateDC `native` `4115c4e` | GPL-3.0-o-posterior | **nada** | la sintaxis analiza en 3.8; el repositorio pide 3.10 (`CLAUDE.md`); probado 3.11 (Docker) y 3.13 |
| `emit_game.py` (nuestro, GPL del proyecto) + `recompile.py` y `recomp/*` | MH4UltimateDC `68251476` + `runtime/dekopon/patches/0004` | GPL-3.0-o-posterior | **nada** (`mt_dti` es un módulo local) | ídem |
| `pica_native.py` (+ `romfs_image`) | 4u-native `cd1b36ed` **parcheado** con la serie | GPL-3.0-o-posterior con los términos de la sección 7 | **nada** | ídem |

**Resultados en Windows** (`logs/gen-win-compare.txt`, `private/`):
- `emit_game.py` en Python 3.13.9 de Windows: **40 562 funciones, 32 *hooks*, 153 s** (en Docker, 91 s; análisis de *flags* 72 s). Los **209 archivos C son idénticos byte a byte a los del volumen `mh4g-g04` una vez cambiados los `\r\n` por `\n`**: en Windows Python abre los archivos de texto en modo texto y escribe CRLF (`recompile.py:308,319,377` usan `open(path, "w")`). El instalador debe normalizar a LF tras generar (o ejecutar con un parche `newline="\n"`); sin tocar el resto.
- `prepare_game.py` sobre los volcados del director: **4,3 s**, los cinco archivos de la carpeta del juego (mismos tamaños).
- `pica_native.py` parcheado: **0,3 s** y **idéntico** (5 012 997 bytes) a `pica_native.c` del volumen; sin los parches, 45 puntos de entrada en vez de 155.

**¿Empotrar o bajar?** Se pueden **empotrar**: los tres son sólo fuentes de Python con la biblioteca estándar. La licencia (GPL) no lo impide siempre que se entregue su fuente, que es lo que son. Pero **deben ser los árboles parcheados**, así que el `.exe` lleva una instantánea de `tools/` y `config/` (y de las cabeceras de ejecución `recomp.h`, `rc_dll.c`, `pica_native.h` que compilan el C) **hecha por nuestro propio `mh4g-build` desde los *commits* fijados**, con su lista de hashes. Bajarlos de GitHub en el primer arranque obligaría a tener Git (o el *zip* de cada *commit*) y a aplicar 151 parches con `git apply`, que Windows no trae: es más frágil. Empotrado: **PyInstaller** (un solo `.exe` con Python 3.12/3.13 y `tkinter`) o el Python «embebible» de python.org (no trae `tkinter`). Ni uno ni otro está instalado aquí **[?]**; PyInstaller suele generar un `.exe` de 10–20 MB **[est.]** y tiene mala fama con los antivirus (falsos positivos).

## 4. Empaquetado y experiencia del jugador (pregunta 4)

- **Interfaz: una ventana pequeña de `tkinter`** (elegir el `.3ds`, el `.cia` y la unidad de la SD; barra de progreso; registro) **más una línea de comandos** equivalente para quien la prefiera. Un asistente sólo de consola es más simple pero asusta más y no deja elegir archivos. La ventana debe mostrar los créditos de la sección 7 de khorne-hub y el aviso de «el NRO no se comparte».
- **La SD.** Unidades extraíbles con `GetLogicalDrives` + `GetDriveType` (`ctypes`). Se copia `game/` (2,78 GB; el mayor, `romfs.bin`, 2,72 GB, cabe en FAT32, que topa en 4 GiB − 1) con comprobación de espacio libre y de hash al terminar. El NRO va a `switch/mh4g-genesis/`.
- **`user-play` vacío, sin pisar la partida del jugador:** se crea **sólo si no existe**; si existe, no se toca (ni se copia nada dentro). Lo mismo con `settings.ini`, `cache/` y `hdpack/`. Reponer `game/` o el NRO sí es seguro (son derivados). Comprobado en la PC (S7-09b §10) que el arranque desde `user-play` vacío llega a la misma escena; la consola, no.
- **La conversión de texturas (`hdpack`).** `mh4n_hdpack` es un programa de C++ de PC: no existe aún para Windows en nuestro flujo (hoy se compila en la imagen de Linux). Dos opciones: **(a)** el mismo `.exe` con una pestaña «Texturas» que llama a un `mh4n_hdpack.exe` precompilado y **sin contenido del juego** (compilado con `llvm-mingw` como hace upstream, `build_game.py:64-66`, o con MinGW) — **recomendada**, una sola descarga y un solo aviso de SmartScreen; **(b)** un segundo `.exe`. Compilar `mh4n_hdpack` para Windows **no se probó [?]** y es la mitad de trabajo de la parte 1 de esta pestaña. Los ajustes son los de S7-09b (`--scale half --max-size 2048 --verify`).
- **SmartScreen.** Un `.exe` sin firmar mostrará «Windows protegió su PC» (el jugador pulsa «Más información → Ejecutar de todos modos»), y PyInstaller además puede disparar antivirus. Opciones, de [Microsoft Learn](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options) (cifras de la página, a 11 de diciembre; **precios sujetos a cambio**): **Azure Artifact Signing** (antes *Trusted Signing*) ~**9,99 USD/mes**, para organizaciones de EE. UU., Canadá, UE y Reino Unido y para personas **sólo** de EE. UU. y Canadá; certificado **OV** 150–300 USD/año; **EV** 400+ USD/año, y Microsoft indica que ya no se justifica el sobreprecio sólo por SmartScreen; **SignPath Foundation** firma gratis proyectos de código abierto que califiquen. Aun firmado, un archivo nuevo **tarda en ganar reputación**. Recomendación: **publicar sin firmar al principio, con instrucciones y la lista de hashes**, y pedir la firma gratuita de SignPath (el proyecto es GPL) **[?]** que la acepten.
- **Tamaño de la descarga [est.].** Bibliotecas del *runtime* y de NXVK, sin depuración, comprimidas: **9 MB** (`tar.xz` de 78 MB, medido; un `.zip` será más grande, ~15 MB **[est.]**); *toolchain* recortado 40–60 MB; Python empotrado con `tkinter` 10–20 MB; árboles `tools/` y `config/` ~1 MB; `mh4n_hdpack.exe` <10 MB. **Total ~70–100 MB.** En disco tras instalar ~0,5 GB, más ~2,8 GB de salida y ~0,6 GB de objetos temporales.

## 5. Tiempo en una PC normal (pregunta 5)

Compilar los 209 archivos del juego (+ `rc_dll.c`) con el GCC de Windows **instalado aquí** (16.1.0), las banderas de `code-switch`, la entrada privada sólo lectura; esta PC tiene 32 hilos lógicos (CPU no medida), y **«limitado a N trabajos» significa N compilaciones a la vez, no N núcleos físicos** (`bench_compile.py`, `logs/bench-win-*.txt`):

| Trabajos | Tiempo total | Segundos de CPU por archivo (mediana / máximo) | Memoria de `cc1` por trabajo (mediana / p90 / máximo, muestreada) |
|---|---|---|---|
| 8 | **294 s** y **302 s** (dos corridas) | 8,6–8,8 / 38–40 | 467 / 554 / **664 MB** (la segunda corrida; la primera perdió el muestreo) |
| 4 | **457 s** | 6,9 / 30 | 470 / 559 / **693 MB** |

La suma de segundos de CPU (1 812 s con 4 trabajos) dice lo que haría **un solo trabajo: ~30 min**. Los máximos son **muestreados cada 0,4 s**, así que pueden estar algo por debajo del pico real; en Docker se estimó ~1 GB por trabajo. **RAM [est.]:** 4 trabajos ≈ 3 GB, 8 trabajos ≈ 6 GB (más el sistema); en un portátil de 8 GB conviene limitar a 4.

**Estimación para un portátil [est.]:** esta PC es probablemente más rápida que un portátil normal; con un factor de 1,5–2,5 en el reloj/núcleo por trabajo, 4 trabajos darían **11–19 min** y 8 trabajos **7–12 min**, de la sola compilación. Los demás pasos de la PC del jugador, medidos aquí: comprobación de entradas (`verify_ncch`, 66 s en Docker), `prepare_game` 4 s, generación del C 153 s (Windows), PICA 0,3 s, `ar` y enlace ~10 s, copia a la SD 2,8 GB (70–140 s con un lector a 20–40 MB/s, S6-09). **Total estimado: 15–30 min** en un portátil, contra 12 min 21 s de la herramienta de Docker en esta PC (que además compilaba NXVK y el *runtime*, ~7 min, y que el `.exe` ahorra). Todo lo marcado [est.] hay que medirlo en una PC real de 4 y de 8 núcleos en la parte 1.

## 6. Lista de licencias para entregar binarios precompilados (pregunta 6)

Para la revisión del director; **no es asesoría legal**. Qué se entrega: (i) las 83 + 20 bibliotecas y 3 objetos, (ii) el *toolchain* recortado (si se elige A), (iii) los árboles de Python, (iv) el `.exe` y, quizá, `mh4n_hdpack.exe`. **El NRO que arma el jugador no se entrega** y el jugador no lo «distribuye»: lo hace para sí.

| Componente | Licencia (evidencia) | Qué exige al entregarlo en binario |
|---|---|---|
| Runtime de 4u-native (khorne-hub), modificado por nosotros | GPL-3.0-o-posterior **con los términos adicionales de la sección 7** (`ADDITIONAL-TERMS`, `runtime/switch_native/patches-mh4n/ADDITIONAL-TERMS`) | La **fuente correspondiente completa** (el árbol `cd1b36ed` + los 151 parches + los *scripts* de compilación, o una oferta escrita: GPL §6); la licencia y estos términos; **conservar** los créditos que el programa muestra al abrirse, el archivo `ADDITIONAL-TERMS` y las secciones «Credits»/«License» de los README; **marcarlo como modificado** en el nombre, los créditos y donde se ofrezca; **no usar** el nombre «4u-native» ni el del autor para promocionarlo. El `.exe` y su ventana deben mostrar esos créditos; su nombre no puede sugerir que es oficial |
| Código de MH4UltimateDC (traductor, runtime `native`, generadores) | GPL-3.0-o-posterior (`LICENSE`, `docs/LEGAL.md`) | Fuente exacta (fijada por *commit*) y nuestro `0004`; aviso de copyright; GPL §6. Los generadores van **como fuente**, así que ya la cumplen |
| NXVK / Mesa (`libnvk.a` y 17 más) | Mesa conserva sus licencias (MIT, Apache-2.0, etc.; carpeta `licenses/` del repositorio); **las incorporaciones del fork, GPL-2.0-o-posterior** (`switch/README.md:14`; 73 archivos con esa etiqueta SPDX; **0** con GPL-2.0-*sólo* en `src/`, `switch/`, `include/`, `logs/nxvk-licences.txt`). Con GPL-3.0-o-posterior del resto, el conjunto queda en GPL-3.0 | Fuente exacta del *commit* `a5841f80`; avisos de MIT/Apache; el README de NXVK pide que «el código fuente de la aplicación esté disponible para quien reciba los binarios» (`switch/README.md:17-18`). **Verificar** archivo por archivo lo que NIL/NAK en Rust (`libnak_rs.a`) incorpora de las bibliotecas de Rust (MIT/Apache-2.0) |
| libnx | ISC (`libnx Authors`; `COPYING` de switch-tools, `LICENSE.md`) | Conservar el aviso de copyright y de permiso en las copias binarias de la documentación o el instalador |
| switch-tools (`nacptool`, `elf2nro`) | ISC (`C:/devkitPro/licenses/switch-tools/COPYING`); `general-tools` GPL (`licenses/general-tools/COPYING`) | Aviso ISC; para lo GPL, fuente exacta si se entrega el binario |
| libgcc, libstdc++ enlazadas en el NRO | GPL-3.0 **con la Excepción de la Biblioteca de Ejecución de GCC** | El NRO de salida es del jugador y no se distribuye; la excepción permite enlazar código propio con cualquier licencia al compilarlo con GCC. **Verificar** que la excepción cubre el uso con otro compilador si se eligiera la opción C |
| newlib (libc, libm) | mezcla de BSD y otras permisivas; **auditar** (PLAN §18) | Avisos de cada fichero enlazado; no se pudo ver aquí el manifiesto real **[?]** |
| GCC, binutils (si se lleva el compilador) | GPL-3.0 | Fuente exacta de los paquetes entregados (versión 16.1.0-1 / 2.46.0-1, o la elegida), instrucciones de compilación (devkitPro tiene sus *buildscripts*) y la licencia; **y el permiso de devkitPro** para repaquetar sus binarios (**no confirmado**) |
| `libz.a`, `libexpat.a` de devkitPro (portlibs) | zlib; MIT (expat) | Aviso de copyright |
| Archivos de sistema «de código abierto» del runtime (`embedded_mii`, fuente compartida, lista de países, palabras prohibidas) | de Azahar / `B3n30/citra_system_archives` (`PROVENANCE.md`) | **Verificar su licencia exacta [?]**: el archivo del repositorio dice de dónde salen los bytes pero no la licencia |
| Terceros de 4u-native incluidos en el runtime (lodepng, enet, fmt, plume, volk, basisu, bc7enc, FSR 1, xxHash, inih, glslang, …) | MIT, zlib, BSD, Apache-2.0 (lista de `THIRD_PARTY_NOTICES`, README «License») | Conservar los avisos y textos de cada uno (en el instalador y en la página de créditos); el README del proyecto ya los resume |
| Python embebido (PyInstaller / embebible) y `tkinter` | PSF; PyInstaller GPL-2.0 con excepción de arranque | Aviso de PSF; el *bootloader* de PyInstaller tiene excepción para programas empaquetados |
| Contenido del juego | Capcom | **Nada**: ni en el `.exe`, ni en las bibliotecas (comprobado: 0 objetos distintos sin juego), ni en los árboles. Hay que repetir esa comprobación **por cada versión que se publique** |

**Estado de la revisión (29 de diciembre de 2026, parte técnica).** Hecha contra el paquete armado con la serie `0001`–`0176`; el director la aprobó ese día.

| Punto | Resultado |
|---|---|
| Archivos de sistema del *runtime* | Resuelto: el `PROVENANCE.md` del árbol fijado los da por GPL-2.0-o-posterior, más Montserrat (OFL 1.1) y Unifont (GPL-2.0-o-posterior con la excepción de fuentes). Compatibles; piden incluir el texto de la OFL |
| Rust en `libnak_rs.a` | Por los miembros del archivo: la biblioteca estándar y sus dependencias, y `rustc-hash`. Todo MIT o Apache-2.0 |
| GPL-2.0-*sólo* en Mesa | Hay archivos en `freedreno` y `svga`; ninguno de los dos se compila en nuestro *driver* |
| Avisos que faltaban | El paquete no llevaba los textos de Mesa, libnx, newlib, la excepción de GCC, Rust ni las fuentes. Ahora van en `notices/THIRD_PARTY_LICENSES.txt`, y `tests/test_notices.py` los exige uno por uno |
| Fuente exacta | Etiquetas comprobadas en `SOURCES.txt`. El paquete no nombraba nuestro *commit*: ahora `build_exe.py` escribe `notices/COMMIT.txt` y marca si el árbol tenía cambios |
| Python del paquete | El paquete anterior llevaba el Python de Anaconda, con sus DLL y sus condiciones, y los avisos decían python.org. Ahora `build_exe.py` sólo acepta el de python.org, y los avisos traen la licencia de ese *build* y la de Pillow con las bibliotecas que cada uno incluye |
| devkitPro | El director dice tener el permiso por escrito (29 de diciembre); el documento queda con el director |
| Por cada entrega | Armar el paquete desde un *commit* publicado, sin cambios en el árbol; buscar contenido del juego en ese paquete; publicar la lista de hashes |

**Precondiciones para publicar (a decidir por el director):** (1) la revisión de licencias de PLAN §18 hecha y firmada; (2) la respuesta de devkitPro; (3) un repositorio público con la fuente exacta de todo lo binario (esta rama, el árbol, los parches, NXVK, los *scripts*), enlazado desde el `.exe`; (4) los créditos de khorne-hub visibles; (5) el manifiesto de hashes de cada entrega.

## 7. Plan de la parte 1

1. **Bibliotecas de antemano** (`tools/mh4g-build/prebuilt/`, en Linux/Docker): construir con el GCC elegido las 83 + 20 bibliotecas y 3 objetos, sin depuración, con un manifiesto (hashes, versiones, *commits*) y la prueba «sin juego» (`probe-nogame.sh`) como puerta; empaquetar con `xz`/`zip`.
2. **Árboles de Python parcheados:** un *script* que, con los *commits* fijados, deja `tools/`, `config/` y las cabeceras de ejecución listos para empotrar, con su lista de hashes; pruebas con datos sintéticos (`unittest`).
3. **Núcleo en Python** (el de `mh4g_build`, ya probado: formato, versión, RomFS, salida fuera del repositorio) más: orquestación de los pasos sin Docker, normalización CRLF → LF, `ar`, enlace con la orden congelada, `nacptool`, `elf2nro`, selección de trabajos por memoria; pruebas rojo→verde.
4. **Interfaz `tkinter`** y copia a la SD (unidades extraíbles, espacio, FAT32, hash final, no pisar `user-play`).
5. **Empaquetado** con PyInstaller (o el embebible), `mh4n_hdpack.exe` para Windows (prueba de compilación con `llvm-mingw`), manifiesto, créditos y avisos; firma si el director la aprueba.
6. **Verificación en esta PC:** C idéntico al de `mh4g-g04` (con CRLF normalizado); NRO de la herramienta nueva **comparado con el de Docker construido con el mismo GCC** (igual salvo *build-id* y fecha); ejecución limpia cronometrada **limitada a 4 y a 8 trabajos**; rechazos sintéticos; el arranque con `user-play` vacío; **una sesión de consola** con el NRO nuevo (es del director).
7. **Documentación:** README (`readme.patch` nuevo), este documento, ADR-010.

## 8. Riesgos y preguntas abiertas

- **El compilador.** Sin 15.2 en Windows, el NRO ya no es el que probamos: hay que **reconstruir y volver a probar en consola** con el GCC que se entregue (G1 en la PC y una sesión). Es lo más caro de la parte 1.
- **Redistribuir devkitPro:** sin respuesta; puede obligar a la opción B (no reproducible) o a C (un trabajo grande).
- **Licencias por revisar:** los archivos de sistema embebidos, newlib, las bibliotecas de Rust dentro de NAK, y que ningún archivo GPL-2.0-*sólo* se cuele en NXVK (comprobado por etiquetas SPDX, no por auditoría).
- **Antivirus y SmartScreen** con PyInstaller; firma gratuita no garantizada.
- **Tiempos en una PC normal:** estimados, no medidos; la memoria (6 GB con 8 trabajos) puede ser mucha para un portátil de 8 GB.
- **`mh4n_hdpack` en Windows:** sin construir.
- **Windows 11 con Git Bash fue lo único probado en S7-09b**; el `.exe` no se ejecutó nunca todavía, y no se corrió PowerShell.

## 9. Resultados de S7-09d (el `.exe` construido y probado, 11 de diciembre de 2026)

Con los volcados privados del director (sólo lectura), esta PC (32 hilos, Windows 11), una carpeta de salida fuera del repositorio. Registros en `artifacts/S7-09-20261210/exe/logs/`; todo lo derivado del juego queda en `artifacts/` y fuera de Git.

**Qué es.** `mh4g-genesis.exe` (PyInstaller, **carpeta**, no un solo archivo: un solo archivo desempaquetaría ~300 MB de compilador en una carpeta temporal en cada ejecución y es la forma que más disparan los antivirus; además el compilador tiene que ser archivos de verdad). Sin argumentos abre una ventana `tkinter`; con argumentos es la línea de comandos (`--base --update --out|--sd [--jobs N] [--allow-unknown-romfs] [--work] [--keep-work] [--dry-run]`). Fuentes: `tools/mh4g-build/exe/` y `mh4g_build/{winbuild,winpipe,gui,drives,icon}.py`; los *scripts* que arman lo que lleva: `make_prebuilt.sh` (con la puerta `probe_nogame.sh`), `make_snapshot.py`, `make_toolchain.py`, `build_exe.py`. Pasos: comprobar formato, integridad (`verify_ncch`) y versión; `prepare_game`; `emit_game`; normalizar CRLF a LF; `pica_native`; compilar (trabajos según la memoria); `ar`; el enlace congelado; `nacptool`; `elf2nro` (con el ícono del juego); manifiesto; copiar a la SD saltando lo idéntico y sin tocar una `user-play` existente.

**Trabajos según la memoria.** `trabajos = min(núcleos, ⌊(RAM − 2 GB) / 0,75 GB⌋)`, mínimo 1: 0,75 GB por trabajo (el `cc1` de GCC 16.1 midió mediana 0,47 y máximo 0,69 GB, S7-09c) y 2 GB de margen para el sistema. 8 GB → 8 trabajos; 4 GB → 2; `--jobs` lo fija, sin pasar de los núcleos.

**El conjunto sin juego** (GCC 16.1, `make_prebuilt.sh`): 83 bibliotecas del *runtime*, 20 de NXVK/zlib/expat (hechas «gruesas», con los miembros **en el orden de las delgadas**: el enlazador toma los miembros en ese orden), 3 objetos, sin depuración y con fechas a cero: 79 MB, **108 archivos con su SHA-256** (`MANIFEST.sha256`), idéntico entre dos corridas. **Puerta:** `probe_nogame.sh`: el *runtime* compilado sin ninguna entrada del juego da **363 objetos, 0 diferencias** con la construcción real y **83 archivos con los mismos miembros** (`logs/probe16.log`).

**Tamaños** (los de `v0.1.0`, en [E205](../EXPERIMENTOS.md)). Descarga `mh4g-genesis-win64.zip`: **104 MB** (`SHA256SUMS.txt`). Instalado: 318 MB (el *toolchain* recortado 194 MB, el conjunto sin juego 78 MB, PyInstaller con Python y `tkinter` 37 MB, los generadores 6 MB, el `.exe` 2,9 MB). Durante la construcción: ~3,6 GB de trabajo (la carpeta del juego 2,6 GB, el C 0,33 GB, el código 0,33 GB) y 2,8 GB de salida.

**Tiempos desde estado limpio** (carpeta de trabajo nueva, el `.exe` final, esta PC; sin contar la descarga):

| Trabajos | Total | Código del juego (compilar) | C | Otros |
|---|---|---|---|---|
| 8 | **491 s** (8 min 12 s) | 309 s | 158 s | 24 s |
| 4 | **624 s** (10 min 24 s) | 445 s | 158 s | 21 s |

El NRO sale **idéntico** con 4 y con 8 trabajos (mismo SHA-256, 142 630 627 bytes con el ícono). Es la construcción más rápida que la de Docker (12 min 34 s), que además compila NXVK y el *runtime*. Estimación para un portátil **[est.]**: 15 a 30 min en total.

**Verificación contra la herramienta de Docker con el mismo GCC 16.1** (`logs/compare-final.txt`):
- el C del juego: **209 archivos idénticos** una vez cambiados CRLF por LF; `pica_native.c` idéntico;
- los **210 objetos** del código del juego compilados con el GCC de Windows: **0 diferentes** de los del Docker (Linux);
- NRO: mismo tamaño; las **97 305 direcciones de símbolos son idénticas**; `.rodata`, `.data`, `.eh_frame`, `.data.rel.ro`, `.gcc_except_table` y el segmento de recursos (ícono y NACP) idénticos. **No es idéntico byte a byte:** difieren 10 799 bytes (0,008 %): el *build-id* (20), y la **numeración de las ranuras de la GOT** (`.got` 3 164 bytes, 7 594 en los desplazamientos de `ldr` de `.text`, 1 en `.relr.dyn`). El enlazador de Windows (binutils 2.46 de devkitPro) las numera en otro orden. Prueba: un enlace en Linux con **las mismas entradas** (las bibliotecas sin juego y el `libcode.a` del `.exe`) da `.text` y `.got` **idénticos** a los de Docker; y el enlace de Windows es determinista (dos enlaces, el mismo SHA-256). Equivalente en lo funcional, pero **no probado en la consola**: es una de las razones de la sesión de consola que condiciona la publicación.
- frente a la vista privada `view16/` (la construcción de Docker sin ícono): el mismo cuerpo y los mismos símbolos.

**Rechazos y casos** (entradas sintéticas): un cifrado, un cartucho como actualización y un `.cia` truncado salen con estado 2 y mensaje en inglés y español, antes de compilar (el tercero destapó un fallo real: una excepción de la herramienta de volcados se escapaba como cierre del programa; ahora es un paso fallido con estado 2). Una `user-play` con un archivo dentro **sobrevive** (`kept`), un `code.bin` idéntico ya presente se **salta** (4 copiados, 1 idéntico) y un archivo ajeno de `game/` no se toca. La ventana: se abrió el `.exe` congelado, el botón **Build** corrió la ruta de comprobación (`--selftest-gui`), con la versión reconocida; **no se ejercitó** a mano una construcción completa desde la ventana ni la elección de una tarjeta SD real (no hay una conectada), ni el cuadro de aviso final.

**Qué no se hizo:** la pestaña de texturas (`mh4n_hdpack.exe` para Windows): costaba más que el resto y se deja como el paso siguiente; hoy se convierte con el *script* de Docker. Tampoco se probó el `.exe` en otra PC, con antivirus, ni con una ruta con caracteres no ASCII. **Todavía no hay una sesión de consola** con un NRO del `.exe`.

## 10. S7-10: la 0.2.0, instalador, ventana guiada y texturas (29 de diciembre de 2026)

Reemplaza lo que la sección 9 dice de la descarga y la ventana. Medido en [E206](../EXPERIMENTOS.md); cómo se construye, en [`tools/mh4g-build/exe/README.md`](../../tools/mh4g-build/exe/README.md).

- **Dos programas sobre los mismos archivos:** `mh4g-genesis.exe` (la ventana, sin consola) y `mh4g-genesis-cli.exe` (la línea de comandos).
- **El instalador** (`installer.iss`, Inno Setup 7.1.1): 54 MB contra los 107 del `.zip`; por usuario, sin administrador; español e inglés; Windows 10 1809 o posterior.
- **La ventana** (`gui.py`, textos en `texts.py`): inicio, tu juego, texturas, dónde guardarlo, repaso, instalación. `picker.py` reconoce cada archivo por sus cabeceras apenas se elige; la comprobación completa de hashes sigue siendo la de siempre, al empezar.
- **Las texturas** (`textures.py`, `mh4n_hdpack.exe`): una carpeta, un `.zip` o un `.hdpk`. Sólo entran `tex1_<ancho>x<alto>_<hash>_<formato>….png`, con la extensión en minúsculas, y `.dds` si `pack.json` trae `"skip_mipmap": false`; `.ktx` no se convierte. Si ya hay otro `.hdpk` en la tarjeta, pregunta antes de reemplazarlo.
- **Los programas hijos** (`runner.py`): sin ventana, con prioridad baja y con `TMP` dentro de la carpeta de trabajo. **No quitar eso:** un `gcc` cortado deja su `.s`, que es código del juego, en su carpeta temporal.
- **La carpeta de trabajo** se borra al final, así que una con archivos ajenos se rechaza.
- **Bibliotecas del paquete:** `build_exe.py` se detiene si PyInstaller trae una DLL que no está en `REVIEWED`. Antes de agregarla ahí, su licencia va a `THIRD_PARTY_LICENSES.txt`.

**Sin probar:** grabar en una tarjeta SD real con esta versión, Windows 10, un portátil, el Control inteligente de aplicaciones.
