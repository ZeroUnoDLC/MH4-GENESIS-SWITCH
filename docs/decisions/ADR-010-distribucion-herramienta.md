# ADR 010 · Entregar una herramienta que construye el NRO con la copia del jugador: un .exe en Windows, Docker en Linux y macOS, y ningún NRO

**Estado:** **Aceptada** el 11 de diciembre de 2026 (S7-09d), con **condiciones de publicación**: (1) la revisión de licencias de PLAN §18 (lista de [instalador-windows.md §6](../platform/instalador-windows.md)) y (2) **una sesión de consola con un NRO hecho por el `.exe`**. **Nada se publica** hasta que se cumplan las dos. La sesión se hizo el 29 de diciembre ([E204](../EXPERIMENTOS.md)): el NRO del `.exe` jugó una misión entera sin caídas; el director confirmó la imagen. **Las dos condiciones se cumplieron ese día:** el director aprobó la revisión de licencias, dijo tener por escrito el permiso de devkitPro (el documento queda con el director) y autorizó publicar el `.exe`, sin NRO. Historia: S7-09b (10 de diciembre) el director eligió una herramienta de PC (opción A) tras la [sesión 16](../testing/s7-07-consola-16.md); S7-09c (11 de diciembre) añadió el `.exe` de Windows como camino principal (la mayoría de los jugadores no va a instalar Docker); S7-09d lo construyó y el director aprobó cada recomendación. Diseño y mediciones: [herramienta-mh4g-build.md](../platform/herramienta-mh4g-build.md) (Docker) e [instalador-windows.md](../platform/instalador-windows.md) (el `.exe`).

**Nota del 29 de diciembre (S7-10, `v0.2.0`, [E206](../EXPERIMENTOS.md)), aprobada por el director.** No cambia la decisión, la completa:
- **El `.exe` se entrega con un instalador** de un solo archivo (Inno Setup, por usuario, sin administrador), en lugar del `.zip`. Sigue sin firmar.
- **El punto 8 queda cumplido en Windows:** la conversión de texturas va en la misma ventana, con `mh4n_hdpack.exe` sin contenido del juego.
- **El logo del director** va en el programa y en el instalador. No está bajo la GPL (`NOTICE.txt`).

**Decisiones del director (11 de diciembre de 2026, S7-09d).**
1. **Un solo compilador para todo:** devkitA64 r30 (GCC 16.1.0, binutils 2.46.0, newlib 4.6.0, libnx 4.12.0): el `.exe`, la herramienta de Docker y las construcciones internas de NRO.
2. **El `.exe` lleva un *toolchain* de devkitA64 recortado.** El director informa que tiene el permiso de devkitPro para redistribuirlo: *reported by the director on 11 December; the written record stays with the director*. Aun así se entrega la oferta de fuente GPL: versiones exactas y URL en `SOURCES.txt` (`tools/mh4g-build/exe/notices/`).
3. **La primera entrega va sin firmar,** con una lista de hashes publicada. La solicitud a la SignPath Foundation es posterior y la presenta el director.
4. **Docker queda para Linux y macOS.** `mh4g-build.ps1` (nunca ejecutado) se retira.
5. **No se publica nada todavía** (levantado el 29 de diciembre, ver Estado): la revisión de licencias de PLAN §18 y la sesión de consola con un NRO del `.exe` son condiciones previas.

**Contexto.**
- El NRO que corre en la consola **enlaza el código del título traducido a C** (`--code static`, [native-switch-build-mh4n.md:222](../platform/native-switch-build-mh4n.md)) y la tabla de programas de PICA sacada del RomFS del juego. Es una obra derivada del título: **no se puede publicar** (PLAN §18, AGENTS.md regla 5).
- PLAN §18 dice cómo entregar: herramientas propias y, tras revisión de licencias, un runtime sin contenido del juego; cada usuario aporta sus archivos; comprobar región y hash antes de generar C y enlazar en local; rechazar versiones desconocidas; excluir intermedios, NRO privados y volcados; para un binario GPL que se distribuya, la fuente exacta y los *scripts*.
- La Switch no tiene compilador, y Horizon no carga código ajeno con `dlopen` ([ADR-005](ADR-005-port-runtime-nativo-horizon.md)).
- **Lo que S7-09c midió** ([instalador-windows.md §1](../platform/instalador-windows.md)): de las entradas del enlace final del NRO **sólo `libcode.a` deriva del juego** (el C generado y la tabla de PICA). El resto (83 bibliotecas del *runtime*, 20 de NXVK y zlib/expat, 3 objetos del *runner*) se compila **sin ningún archivo del juego**: recompilado con una biblioteca de juguete en su lugar, los 363 objetos son idénticos a los del NRO real. Eso permite **construirlas de antemano y llevarlas en el instalador** (30 MB + 48 MB sin depuración; ~9 MB comprimidas) y dejar en la PC del jugador sólo los pasos que dependen del juego. El NRO se enlaza en la PC del jugador: **no hace falta cargador de módulos** (lo que pedía la opción C de la versión anterior de esta ADR).

**Alternativas.**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A1** | **Un `.exe` de Windows**: bibliotecas sin contenido del juego precompiladas por nosotros + los generadores de Python empotrados + un *toolchain* recortado (o descargado); el jugador elige el `.3ds`, el `.cia` y la SD | Lo que pide el director: doble clic, sin Docker. ~70–100 MB. Compilar el C del juego **15–30 min** en un portátil **[est.]** | **Distribuimos binarios**: exige la revisión de licencias (GPL-3 del runtime con los términos de khorne-hub, NXVK/Mesa, libnx, GCC) y la fuente exacta; el compilador de Windows disponible hoy es GCC 16.1, no el 15.2 con el que probamos: **hay que reconstruir las bibliotecas y volver a probar en consola**; SmartScreen |
| **A2** | **Docker** (la herramienta de S7-09b, ya hecha y verificada) | Sin binarios distribuidos: sólo fuentes. Reproducible por *digest* y *commit* (C idéntico, NRO igual salvo 47 bytes de fecha y *build-id*) | Docker Desktop es pesado e incómodo para la mayoría; ~20 GB y ~12 min en una PC de 32 hilos (+ media hora de la imagen) |
| B | Publicar el NRO compilado | Un clic | **Inadmisible:** lleva el código del juego |
| C | Un NRO sin juego y un módulo de código que el jugador compila y la consola carga | Permitiría publicar el runtime entero | Horizon no tiene `dlopen`: un cargador de módulos propio; más la revisión de licencias. Innecesario si el enlace se hace en la PC |
| D | El jugador instala devkitPro, Python y compila a mano | Sin binarios nuestros | Soporte inviable |
| E | Un servicio en línea | Cómodo | Recibiría el juego: contradice PLAN §18 |

**Evidencia.**
- A2 se ejecutó entera desde volúmenes vacíos: 12 min 21 s; su C es idéntico byte a byte al de S1 (209 archivos, [E26](../EXPERIMENTOS.md)).
- Sin Docker, en esta PC con Windows: los tres generadores corren con la biblioteca estándar de Python 3.13 (C idéntico tras normalizar CRLF a LF; tabla de PICA idéntica); las 210 fuentes compilan con el GCC 16.1 de devkitPro en **294–302 s con 8 trabajos y 457 s con 4**, cada `cc1` de ~0,5–0,7 GB; el enlace con las bibliotecas sin juego y la orden congelada tarda 8 s y da un NRO de 142 MB. **No es el mismo NRO que el de Docker** (GCC 16.1 contra 15.2): su comportamiento en la consola no está probado.
- Qué hay que entregar y exigir, por componente: [instalador-windows.md §6](../platform/instalador-windows.md).

**Decisión.**
1. **Windows: `mh4g-genesis.exe`** (ventana de `tkinter` y línea de comandos; PyInstaller en carpeta, no un solo archivo) es el camino principal. **Linux y macOS: la herramienta de Docker**, que se conserva. Las dos hacen lo mismo y comparten el núcleo de Python (`mh4g_build`) y sus pruebas.
2. **El `.exe` lleva** las bibliotecas **sin contenido del juego** precompiladas, los árboles de Python parcheados (fuente), las cabeceras de ejecución del C y un *toolchain* de devkitA64 r30 recortado (decisión del director; la opción de bajarlo en el primer arranque queda como plan B si devkitPro lo impidiera). **Nunca lleva**: el NRO, el C generado, `libcode.a`, la tabla de PICA, ni nada derivado del juego. Antes de cada publicación se repite la prueba «sin juego» (los objetos del *runtime* no cambian con o sin biblioteca del juego).
3. **Condición de publicación: la revisión de licencias de PLAN §18**, sobre la lista de [instalador-windows.md §6](../platform/instalador-windows.md): fuente exacta de todo binario GPL (esta rama, los parches, NXVK, los *scripts*) en un repositorio público enlazado; los créditos y términos de la sección 7 de khorne-hub visibles en el `.exe`, sin sugerir que es oficial ni usar el nombre «4u-native»; los avisos de libnx, Mesa, GCC y demás; **y la respuesta de devkitPro** sobre repaquetar sus binarios (hoy sin confirmar). Sin ella no se publica ningún binario: se publica la herramienta de Docker.
4. **Un solo compilador, probado:** GCC 16.1.0 construye las bibliotecas de antemano, el C del juego en la PC del jugador y las construcciones internas. Con la misma entrada, el `.exe` y la herramienta de Docker dan los mismos objetos del juego, el mismo C y las mismas direcciones de símbolos; el NRO del `.exe` difiere del de Docker en la numeración de las ranuras de la GOT (el enlazador de Windows las numera en otro orden) y en el *build-id*, lo que se verifica en consola antes de publicar.
5. **Sólo EUR v1.1.0** (base y actualización), con la pantalla táctil en su esquina a 1× (320×240, parche 0175) y 2× a 60 con los relojes probados; 3× a 60 está en pausa. Versión y hash se comprueban antes de generar nada; la integridad (`verify_ncch.py`) se comprueba sin bandera; un RomFS con otro SHA-256 se rechaza (`--allow-unknown-romfs` lo deja pasar avisando que no está probado).
6. **Entradas:** volcados **descifrados** (base `.3ds`/`.cci`/`.cxi`, actualización `.cia`); descifrar queda fuera. Se leen sólo lectura.
7. **Salida:** un espejo de la raíz de la SD: el NRO en `switch/mh4g-genesis/mh4g-genesis.nro`, `switch/mh4g/native/game/` y, **sólo si no existe**, una `user-play/` vacía (el arranque desde una carpeta vacía se comprobó en la PC). **Nunca** se pisa una `user-play` existente (la partida del jugador). `playbase`, `user-h` y toda partida del director nunca salen. La salida no puede caer dentro del repositorio.
8. **Texturas:** ningún paquete viene con el proyecto. Un segundo comando/pestaña, `hdpack`, convierte el paquete del jugador (Azahar/Citra) **una vez**, en su PC, al archivo `.hdpk` que lee la consola (`--scale half --max-size 2048 --verify`), con `mh4n_hdpack` (en Docker: compilado en la imagen; en Windows: un ejecutable sin contenido del juego a construir, parte 1).
9. **Privacidad:** sólo se imprimen hashes y tamaños de los archivos del jugador; los créditos al empezar y, al terminar, un aviso grande de que el NRO lleva el código del juego y no se comparte.
10. **Ningún NRO en ninguna entrega** (ni de prueba ni «de ejemplo»).

**Consecuencias.**
- Pasamos de «sólo fuentes» a **distribuir binarios GPL**: eso trae las obligaciones de §6 del documento del instalador y un mantenimiento: cada parche nuevo (0176 en adelante) obliga a reconstruir, firmar y publicar las bibliotecas, y a conservar la fuente exacta de cada entrega.
- La herramienta de Docker sigue siendo el plan B sin binarios y la referencia de reproducibilidad.
- El jugador de Windows necesita ~0,5 GB para instalar, ~4 GB libres para trabajar y unos 15–30 min **[est.]**; sin Docker ni red tras la descarga (si el compilador va empotrado).

**Condición de revisión.**
- Se revisa si la revisión de licencias o devkitPro no permiten llevar el compilador (volver a Docker para todos, o elegir la bajada en el primer arranque o LLVM, que exige una verificación nueva del C generado).
- Se revisa si el NRO con el GCC que se entregue **no pasa** G1 o la sesión de consola.
- Se revisa si los tiempos medidos en una PC real de 4 u 8 núcleos pasan de ~45 min, o la memoria de 8 trabajos no cabe en un portátil de 8 GB.
- Se revisa si un segundo volcado bueno muestra que el RomFS de otro jugador **no** da los mismos hashes.
- Se revisa si SmartScreen o los antivirus bloquean el `.exe` sin remedio (firma de SignPath, de Azure o certificado propio).
