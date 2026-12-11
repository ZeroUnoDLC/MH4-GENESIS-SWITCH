# ADR 010 · Entregar una herramienta de PC en Docker que construye el NRO con la copia del jugador, y ningún binario

**Estado:** Propuesta (S7-09b, 10 de diciembre de 2026). El director eligió la opción A el mismo día, después de la [sesión 16](../testing/s7-07-consola-16.md): pausa el objetivo de 3× a 60 y pide la primera versión jugable a 2×. La herramienta ya pasó la parte 2 en nuestra PC ([§10 del diseño](../platform/herramienta-mh4g-build.md): construcción limpia de 12 min 21 s, C idéntico byte a byte, NRO igual salvo 47 bytes de fecha y *build-id*, rechazos, arranque con carpeta vacía). Esta ADR **sigue Propuesta** hasta el visto bueno del director y la prueba del NRO de la herramienta en la consola. Diseño y tubería: [herramienta-mh4g-build.md](../platform/herramienta-mh4g-build.md).

**Contexto.**
- El NRO que corre en la consola **enlaza el código del título traducido a C** (`--code static`, [native-switch-build-mh4n.md:222](../platform/native-switch-build-mh4n.md)), la tabla de programas de PICA sacada del RomFS del juego, y se ejecuta con el RomFS del juego en la SD. Es una obra derivada del título: **no se puede publicar** (PLAN §18, AGENTS.md regla 5).
- PLAN §18 ya dice cómo entregar: las herramientas propias y, tras revisión de licencias, un runtime sin contenido del juego; cada usuario aporta sus archivos autorizados; comprobar región y hash antes de generar C y enlazar en local; rechazar versiones desconocidas con un diagnóstico; excluir intermedios, NRO privados, símbolos y volcados; para un binario GPL que sí se distribuya, la fuente exacta y los *scripts*.
- La Switch no tiene compilador: traducir y enlazar no se puede hacer en la consola.
- La tubería existe y funciona en nuestras máquinas ([§1 del diseño](../platform/herramienta-mh4g-build.md)), pero a mano, en Git Bash y con volúmenes de Docker que sólo existen en la nuestra.

**Alternativas.**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A** | **Una herramienta de PC en Docker, construida en la máquina del jugador, sin ningún binario distribuido.** Dockerfile del repositorio con base fijada por *digest* y fuentes fijadas por *commit*; un comando en PowerShell, Linux y macOS | Cumple PLAN §18 sin auditoría de licencias: se distribuyen sólo fuentes. Una sola receta, la misma que ya produce el NRO del director. Sólo exige Docker | Tarda (~1 h la primera vez) y pesa (~15–20 GB). Necesita red en la primera construcción. `amd64` únicamente: lento en ARM |
| B | Publicar el NRO ya compilado | Un clic para el jugador | **Inadmisible:** el NRO lleva el código traducido del juego (obra derivada) |
| C | Un NRO sin juego (runtime) más un módulo de código que cada jugador compila y la consola carga | Permitiría distribuir el runtime | Horizon no carga código ajeno con `dlopen` ([ADR-005](ADR-005-port-runtime-nativo-horizon.md)); habría que inventar un cargador de módulos y pasar la auditoría de licencias de PLAN §18. Es un cambio de arquitectura, no una entrega |
| D | Instalar devkitPro, Rust y Python en el PC del jugador | Sin Docker | Cuatro sistemas operativos de escritorio y tres cadenas de herramientas a mano: soporte inviable |
| E | Un servicio en línea que construye | Cómodo | Recibiría el juego del jugador: contradice PLAN §18 |

**Evidencia.**
- La herramienta se ejecutó entera en nuestra máquina desde volúmenes vacíos: 12 min 21 s. Su C es **idéntico byte a byte** al de S1 (209 archivos, [E26](../EXPERIMENTOS.md)); su biblioteca de código y su carpeta `game/` también; su NRO de 141 916 357 B (0 avisos) sólo difiere del del orquestador en 47 bytes: el *build-id* y una fecha de compilación de NXVK.
- Las fuentes y las herramientas son públicas y están fijadas: MH4UltimateDC `68251476` + nuestro `0004`, 4u-native `cd1b36ed`, NXVK `a5841f80`, devkitA64 r29.2 / libnx 4.12.0 en `devkitpro/devkita64@sha256:1fc388c3…`.
- La **versión** se identifica por el SHA-1 del `.code` descomprimido y el del exheader: los de la actualización del director coinciden con EUR v1.1.0 de `config/versions.json` (`0a927cb1…`, `4b616a9a…`), medidos sin imprimir nada del archivo.
- Todo el trabajo de «traducir» corre desde la biblioteca estándar de Python; no hace falta la imagen de 16,1 GB de la PC.

**Decisión (propuesta).**
1. **La primera versión jugable se entrega como código fuente:** `tools/mh4g-build/` (Dockerfile, *scripts*, núcleo de Python con pruebas sintéticas), nuestra serie de parches y la documentación. **Ningún binario**: ni imagen, ni NRO, ni C generado, ni bibliotecas, ni *caches*.
2. **Sólo EUR v1.1.0** (base y actualización), con la pantalla táctil en su esquina a 1× (320×240, parche 0175) y 2× a 60 con los relojes probados; 3× a 60 está en pausa. Cualquier otra versión se rechaza **antes** de construir, con un mensaje que nombra lo que se recibió (si es una de las cuatro versiones que `versions.json` conoce) o dice «versión desconocida» y los dos SHA-1.
3. **Entradas:** volcados **descifrados**: base `.3ds`/`.cci`/`.cxi` y actualización `.cia`. Descifrar queda fuera. Las entradas se montan sólo lectura; sólo se escribe `out/`.
4. **Salida:** `out/sd/` con el espejo de la raíz de la SD: el NRO en `switch/mh4g-genesis/mh4g-genesis.nro` (su propia carpeta: no choca con el `dekopon-game.nro` privado), y bajo `switch/mh4g/native/` la carpeta `game/` y una carpeta `user-play/` **vacía** (el runtime la usa para crear su configuración y la partida; comprobado en la PC). Las rutas del NRO son relativas a `sdmc:/`. `playbase`, `user-h` y toda partida del director **nunca** salen.
5. **Privacidad en la herramienta:** sólo se imprimen hashes y tamaños de los archivos del jugador. Lo derivado del título (C generado, `libcode.a`, la tabla de PICA, el NRO) vive en volúmenes `mh4g-build-*` propios del jugador y en su carpeta de salida; la herramienta avisa de que **el NRO no se comparte**. Nada de eso se escribe en el repositorio, en una capa de imagen, en una prueba ni en la memoria del agente.
6. **Reproducibilidad:** base por *digest*, fuentes por *commit* con comprobación del árbol de Git, versiones de `meson`, `bindgen`, `cbindgen` y Rust fijadas. Lo que no se puede fijar (`apt` de Debian) se registra en el manifiesto de la herramienta.
6b. **Ningún NRO en ninguna entrega** (ni de prueba ni «de ejemplo»): lo que se publica son fuentes. Un volcado cuyo RomFS no es el conocido se **rechaza** (`--allow-unknown-romfs` lo deja pasar, avisando que no está probado); uno cuya integridad falla se rechaza sin bandera. La herramienta se niega a escribir dentro del repositorio.
6c. **Un segundo comando, `hdpack`:** la consola lee de preferencia un solo archivo `.hdpk` (BC7 con *mipmaps*); también lee PNG sueltos, pero los decodifica en su CPU, sin *mipmaps*, y un paquete entero pesa demasiado así; el jugador convierte **su** paquete de texturas de Azahar o Citra, una vez, en su PC (`mh4g-build.sh hdpack --pack <carpeta>`), con `mh4n_hdpack` compilado en la imagen desde el mismo árbol fijado y los ajustes del archivo del proyecto (`--scale half --max-size 2048 --verify`). Ningún paquete viene con el proyecto y el archivo, que se deriva del paquete del jugador, tampoco se publica.
7. Un **runtime precompilado** (opción C) queda fuera: necesita la auditoría de licencias de PLAN §18 y un cargador de módulos.

**Consecuencias.**
- El jugador necesita Docker, ~20 GB libres y red durante la primera construcción; el resultado no se puede compartir ni subir.
- Todo cambio de parche (`0175` en adelante) llega al jugador al actualizar el repositorio y volver a correr la herramienta: el NRO ya no es un artefacto del proyecto.
- El runtime y los parches siguen siendo GPL-3.0-o-posterior con los términos adicionales de khorne-hub (sección 7); la herramienta imprime los créditos que ya imprime el NRO.
- Los guardados de Citra/Azahar se traen copiando dos carpetas a `user-play/sdmc/…` (ver el diseño, §5).

**Condición de revisión.**
- Se revisa si la parte 2 no puede reproducir el NRO del orquestador (los hashes del NRO o del C difieren por razones que no sean el sello de tiempo) o si arrancar desde una carpeta de usuario vacía necesita un parche.
- Se revisa cuando exista la revisión de licencias de PLAN §18 que permita publicar un runtime sin contenido del juego (opción C), o si la construcción en la máquina del jugador resulta inviable (más de ~2 h o más de ~25 GB en una máquina de referencia de 8 núcleos y 16 GB).
- Se revisa si un segundo volcado bueno muestra que el RomFS de otro jugador **no** da los mismos hashes (el diseño propone avisar, no rechazar).
