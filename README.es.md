# MH4 Genesis

[English](README.md) · **[Página web y guía paso a paso](https://zerounodlc.github.io/MH4-GENESIS-SWITCH/es/)**

Un port no oficial, hecho por fans, de **Monster Hunter 4 Ultimate** (Nintendo 3DS) a **Nintendo Switch 1**, basado en recompilación estática. Es una versión modificada del trabajo de [otros proyectos](#créditos), y sus autores no la hicieron ni la respaldan.

> [!IMPORTANT]
> Este repositorio **no contiene código, datos ni recursos del juego**. Lo único que se descarga es [el programa de Windows que compila tu copia](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/releases/latest) a partir de tus archivos: **aquí no hay ningún juego ni un `.nro` ya hecho**. Para compilarlo se necesita una copia propia del juego, obtenida legalmente. No pidas, compartas ni enlaces archivos del juego, claves ni compilaciones que los contengan.

## Jugar

**MH4 Genesis 0.2.0 se puede jugar y está pensado para jugadores.** No hace falta saber programar ni usar Docker: un instalador de Windows te guía, en español o en inglés, desde tu propia copia del juego hasta tu Switch.

**Necesitas** una Switch 1 que ejecute homebrew y tu propia copia descifrada de la versión europea ([detalles](#qué-se-necesita)).

**[Descargar el instalador para Windows](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/releases/latest)**

1. **Instálalo** y abre MH4 Genesis.
2. **Elige** tu juego base y su actualización, las texturas HD si tienes un paquete, y dónde guardarlo: la tarjeta SD o una carpeta. Pulsa **Empezar**: tarda 8 minutos en una PC rápida, y de 15 a 30 en un portátil.
3. **En la Switch**, mantén **R** mientras abres cualquier juego instalado y elige **mh4g-genesis**.

A 2×, en portátil, corre cerca de 60 cuadros por segundo en el campo. Cada paso está explicado [más abajo](#compilar-tu-copia) y en la [página web](https://zerounodlc.github.io/MH4-GENESIS-SWITCH/es/).

## Qué se necesita

- Una Nintendo Switch 1 que ejecute homebrew, con hbmenu y unos 6 GB libres en la tarjeta SD: 3 GB para el juego, hasta 1 GB de *shaders* compilados y alrededor de 1,4 GB más para un paquete de texturas grande.
- Una copia propia y **descifrada** de Monster Hunter 4 Ultimate, **versión europea (EUR)**: el juego base (`.3ds`, `.cci` o `.cxi`) y su **actualización v1.1.0** (`.cia`). Descifrar queda fuera de este proyecto.
- **Windows (64 bits):** una PC con unos 10 GB de disco libre y algo de paciencia (8 minutos en una PC de 32 hilos; espera de 15 a 30 en un portátil). **No hay que instalar nada más, ni Docker**, tampoco para las texturas HD. Debería andar en Windows 10 (versión 1809 o posterior), pero sólo se probó en Windows 11.
- **Linux o macOS:** una PC con **Docker** (Docker Engine, o Docker Desktop): unos 20 GB de disco libre, red en la primera compilación y algo de tiempo (12 minutos en una PC de 32 hilos, más media hora la primera vez para construir la imagen de Docker).

Cómo obtienes y usas tu copia depende de ti y de la ley de tu país.

**Qué se probó.** El instalador y el programa de Windows (0.2.0) se ejecutaron en una PC con Windows 11, desde el instalador hasta la copia terminada, guardándola en una carpeta; grabar directo en una tarjeta SD todavía no se probó con esta versión. El *script* de Docker se ejecutó en Windows 11 con Docker Desktop, desde Git Bash. **Linux y macOS todavía no se probaron.** La imagen de Docker sólo existe para `amd64`: en una Mac con Apple Silicon (y en Linux ARM) Docker la corre emulada, y puede ser demasiado lenta para usarse; tampoco se midió. La copia que arma el programa de Windows se jugó 24 minutos en una Switch 1, una misión entera, sin caídas (E204; la 0.2.0 arma el mismo archivo, byte por byte, E206); una hecha con el *script* de Docker todavía no se probó en una consola.

## Compilar tu copia

Este proyecto **no distribuye ninguna copia compilada del juego**, porque llevaría código generado a partir de él. Todo lo que depende de tu juego se hace en tu propia PC, con tus archivos (sólo lectura), y deja una carpeta para copiar a la tarjeta SD.

**Windows**, paso a paso:

1. Descarga **`mh4g-genesis-setup.exe`** (54 MB) de la [última versión publicada](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/releases/latest) y ábrelo. Todavía no está firmado, así que Windows puede decir «Windows protegió su PC»: elige **Más información** y luego **Ejecutar de todas formas**. Se instala sólo para tu usuario, no pide administrador y está en español y en inglés.
2. Al final se abre **MH4 Genesis** (queda también en el menú Inicio) y te guía página por página:
   - **Tu juego:** elige tu juego base y tu actualización. Te dice en el momento si un archivo es de otra región o versión, o si sigue cifrado; el orden no importa.
   - **Texturas HD:** *Sin texturas HD*, o *Tengo un paquete de texturas* ([cómo tiene que ser](#paquetes-de-texturas)). Puedes agregarlas otro día sin armar el juego de nuevo.
   - **Dónde guardarlo:** la tarjeta SD de la Switch, o una carpeta de esta PC.
3. Pulsa **Empezar** y espera el mensaje «¡Listo! Ya puedes jugar». Esa misma página te dice qué hacer en la consola.

Para comprobar la descarga, compara el resultado de `certutil -hashfile mh4g-genesis-setup.exe SHA256` con `SHA256SUMS.txt`, en la misma página. Para quitar el programa, usa *Aplicaciones instaladas* en Windows; tu copia ya armada y tu partida se quedan. Si tienes la versión 0.1.0, puedes borrar su carpeta.

El programa lleva una copia recortada del compilador de la Switch y el *runtime* compilado por este proyecto, sin contenido del juego. Sus licencias, sus créditos, el *commit* exacto del que salió y dónde está cada fuente van en `payload\notices`, dentro de su carpeta. También hay una línea de comandos, en la misma carpeta: `mh4g-genesis-cli.exe --base "MH4U.3ds" --update "MH4U-update.cia" --sd E:` (o `--out C:\mh4g-out`; `--textures` agrega un paquete; `--help` lista el resto).

**Linux y macOS, con Docker** (también sirve en Windows), paso a paso:

1. Instala Docker ([Docker Desktop](https://www.docker.com/products/docker-desktop/) en Windows y macOS) y Git ([Git para Windows](https://git-scm.com/download/win) trae Git Bash). Abre Docker.
2. En una terminal (en Windows, **Git Bash**), descarga el proyecto:

```
git clone https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH.git
cd MH4-GENESIS-SWITCH
```

3. Compila tu copia con tus dos archivos. En Git Bash, `C:\Juegos` se escribe `/c/Juegos`:

```
./tools/mh4g-build/mh4g-build.sh --base "MH4U.3ds" --update "MH4U-update.cia" --out ~/mh4g-out
```

4. Copia el **contenido de `<salida>/sd`** a la raíz de la tarjeta SD.

**En las dos rutas.** Si en el programa de Windows elegiste una carpeta, copia también el contenido de su carpeta `sd` a la raíz de la tarjeta SD; si elegiste la tarjeta, el programa la escribe él mismo, salta los archivos que ya son idénticos y nunca toca una `switch/mh4g/native/user-play` que ya exista (tu partida). Las herramientas comprueban la versión y los hashes del juego antes de compilar nada, e imprimen sólo hashes y tamaños de tus archivos. El ícono del NRO en hbmenu es el ícono de tu propio juego, hecho en tu PC. Mira [`tools/mh4g-build/README.md`](tools/mh4g-build/README.md) y el [diseño](docs/platform/herramienta-mh4g-build.md).

**Qué no se incluye, y por qué.** Ni archivos del juego, ni claves, ni NRO, ni imagen de Docker, ni C generado: el programa enlaza el código de tu propio juego, así que es sólo tuyo. **Nunca compartas el NRO, la carpeta `game` ni los volúmenes de Docker de la herramienta** (`mh4g-build-*`). La descarga de Windows no trae nada de esto: antes de publicarla se buscó en ella código y datos del juego (E206).

### Primer arranque, actualizaciones y respaldo

- **Ábrelo en modo aplicación:** mantén **R** mientras abres cualquier juego instalado y elige **mh4g-genesis** en hbmenu.
- **La primera visita a cada lugar tiene trabas** mientras la consola compila sus *shaders*, y algún objeto puede tardar en aparecer. El resultado queda en la tarjeta SD (`switch/mh4g/native/cache` y `switch/.mesa_shader_cache`).
- **Tu progreso** está en `switch/mh4g/native/user-play`. Copia esa carpeta a tu PC de vez en cuando.
- **Para actualizar:** descarga y abre el instalador nuevo (o `git pull` para el *script* de Docker) y arma tu copia otra vez; en la tarjeta SD, los archivos nuevos van encima de los viejos. Una actualización puede hacer que la consola compile sus *shaders* de nuevo; la partida se conserva.

### Si algo sale mal

| Qué ves | Qué hacer |
|---|---|
| La herramienta rechaza tus archivos | Sólo EUR con su actualización v1.1.0, los dos descifrados. El mensaje dice qué comprobación falló; un volcado dañado se rechaza siempre |
| Windows dice «Windows protegió su PC» | El instalador todavía no está firmado: elige **Más información** y luego **Ejecutar de todas formas** |
| Windows lo bloquea y no ofrece «Ejecutar de todas formas» | Está activo el Control inteligente de aplicaciones, que bloquea programas sin firmar. Usa el *script* de Docker |
| El programa dice que un paquete de texturas no tiene imágenes que sirvan | Los nombres tienen que empezar con `tex1_` y terminar en `.png`, en minúsculas. Si es un `.rar` o un `.7z`, descomprímelo antes |
| Se detiene con un error | La ventana dice qué hacer. **Copiar los detalles** te da el registro técnico para un issue |
| «Docker no está en marcha» | Abre Docker Desktop (o el servicio de Docker) y repite el comando |
| Se cierra al abrir, o falta memoria | Modo aplicación (mantén **R**), no el Álbum. Revisa que `switch/mh4g/native/game` se haya copiado entera |
| Se traba en lugares que ya conoces | Pon 2× en el menú de L3, apaga el suavizado de bordes y oculta la pantalla táctil con **R3** |
| Otra cosa | Copia `switch/mh4g/native/logs/stdout.txt` antes de volver a abrir el juego (cada arranque lo pisa) y [abre un issue](https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/issues) |

### Paquetes de texturas

**Este proyecto no trae ningún paquete de texturas.** Usa el tuyo, hecho para Azahar o Citra. Se convierte **una sola vez, en la PC**, en el archivo único `.hdpk` que lee la consola.

**Cómo tiene que ser el paquete:**
- Una carpeta o un `.zip`, con las carpetas de adentro llamadas y anidadas como quieras. Si es un `.rar` o un `.7z`, descomprímelo antes.
- Lo que cuenta es el nombre de cada imagen: `tex1_<ancho>x<alto>_<código>_<número>.png`, como lo piden Azahar y Citra. No los cambies. `.PNG` en mayúsculas no se lee.
- Si trae un `pack.json`, déjalo donde venía, arriba de todo.

```
Mi paquete
├─ pack.json   (sólo si el paquete lo trae)
├─ Armas
│   └─ tex1_64x64_0123456789ABCDEF_13.png
└─ Mapas
    └─ Aldea
        └─ tex1_128x128_FEDCBA9876543210_12.png
```

**En Windows**, elige *Tengo un paquete de texturas* al instalar el juego, o *Agregar texturas HD* en la primera página si el juego ya está en tu tarjeta SD. Muestra cuántas imágenes puede usar y cuánto van a ocupar, las convierte y pone el archivo en su lugar. Si el paquete ya es un `.hdpk`, sólo lo copia.

**En Linux y macOS**, usa el *script* de Docker:

```
./tools/mh4g-build/mh4g-build.sh hdpack --pack "/ruta/al/paquete" --out ~/mh4g-out
```

Escribe `<salida>/sd/switch/mh4g/native/hdpack/<nombre>.hdpk` (`--name` fija el nombre): copia ese archivo a `switch/mh4g/native/hdpack/` de la tarjeta SD. `--exclude-dir NOMBRE` (repetible) deja fuera una carpeta del paquete, por ejemplo una hoja alternativa de íconos de botones; el programa de Windows tiene una casilla para eso.

En las dos rutas el paquete sólo se lee. El archivo lleva texturas BC7 con *mipmaps*, a la mitad del tamaño para las imágenes que son cuatro veces la textura del juego o más y con 2048 píxeles como máximo en el lado largo; con un paquete grande de la comunidad, de 31 000 imágenes, pesa unos 1,4 GB, y convertirlo tardó medio minuto en una PC de 32 hilos con el programa de Windows (varias veces más con Docker). Deja **un solo** `.hdpk` en la tarjeta SD: si hay varios, gana el primero.

La consola también lee PNG sueltos de esa carpeta, pero los decodifica en su propia CPU a imágenes sin comprimir y sin *mipmaps*, lo que es demasiado pesado para un paquete entero: usa el archivo.

### Traer una partida de Citra o de Azahar

Citra y Azahar guardan los datos del juego en `sdmc/Nintendo 3DS/<32 ceros>/<32 ceros>/` de su carpeta de usuario, y el *runtime* usa esas mismas dos carpetas de ceros, así que las rutas coinciden. De ahí copia **dos carpetas**, enteras:

- `title/<alto>/<bajo>/data` (la partida: lleva el archivo `00000001.metadata` y la carpeta `00000001`), donde `<alto>/<bajo>` son las carpetas del juego en tu emulador;
- `extdata/00000000/<id>` (los datos extra del juego), donde `<id>` es la carpeta del juego allí.

Ponlas en el mismo lugar bajo `switch/mh4g/native/user-play/sdmc/Nintendo 3DS/<32 ceros>/<32 ceros>/` de la tarjeta SD, creando las carpetas que falten. **No** hace falta arrancar el juego una vez antes. Hazlo antes de jugar por primera vez; si el juego ya hizo una partida nueva allí, borra primero esa carpeta `data` y la de `extdata`. No reemplaces `user-play` entera. Las partidas de una 3DS real no están cubiertas.

## Controles y menús

- **L3** abre el menú de imagen (resolución interna 2× o 3×, AMD FSR 1 y su nitidez, suavizado de bordes, la pantalla táctil). Su fila **GPU en portátil** pasa de 460 MHz al reloj de la consola (*de fábrica*), que gasta menos batería. Se guarda en `settings.ini`.
- **R3** muestra u oculta la pantalla táctil, una esquina de 320×240 abajo a la derecha de la imagen.
- **Guarda en el juego antes de salir.** Para salir, mantén a la vez **ZL, ZR, L, R, + y −**, o pulsa **HOME** y cierra el software.
- Se inicia desde hbmenu en **modo aplicación**: mantén **R** al abrir un juego y elige el programa. El modo applet (por ejemplo desde el Álbum) tiene muy poca memoria.

## Estado (diciembre de 2026)

**Versión 0.2.0: jugable, sólo para la versión europea (EUR v1.1.0 con su actualización).** Probada en una Switch 1 en modo portátil:

- Arranca y se juega en la aldea y en el campo, con sonido y controles.
- **2× corre cerca de 60 cuadros por segundo** con la CPU de fábrica (1020 MHz), según la escena: 59,8 en un campo (E193 en el [registro de experimentos](docs/EXPERIMENTOS.md)) y 57 en otro con texturas HD, donde mostrar la pantalla táctil lo baja a 49 (E204). Ahí el límite es la CPU. En portátil, el juego le pide solo a la consola la GPU a 460,8 MHz, porque la de fábrica es de 307,2 MHz; probado en una consola (E204). **3× a 60 todavía no se logra** y ese trabajo está en pausa.
- Sólo se admite **EUR v1.1.0**. Cualquier otra versión (la norteamericana 1.3.0 incluida) la rechaza la herramienta con un mensaje.

**Todavía falta:**
- 60 cuadros por segundo parejos a 3× (en pausa). El modo dock sólo se jugó un minuto y medio.
- Más juego largo: hasta ahora, una sesión de 67 minutos y una misión entera. El multijugador no se probó.

El trabajo actual está en el [sprint 7](docs/roadmap/SPRINT-07.md).

## Cómo funciona

El recompilador de [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC) traduce de antemano a C el código del juego para la 3DS. Ese C se compila para la CPU ARM64 de la Switch, así que el código del juego no se emula instrucción por instrucción. Un *runtime* pone el resto de la 3DS: sus servicios del sistema, su GPU y su audio.

El proyecto siguió dos rutas:

- **Híbrida (noviembre de 2026).** [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), un port de Azahar a la Switch, conserva su sistema y su GPU; sólo su CPU se cambia por el código recompilado. En la Switch llegó del arranque a la aldea, los menús, el guardado y las misiones. A 2× sostuvo 30 cuadros por segundo parejos en la aldea y peleando con un monstruo grande.
- **Nativa (la actual).** El *runtime* nativo de MH4UltimateDC está portado a Horizon, el sistema operativo de la Switch. Usa una versión modificada del *renderer* de [4u-native](https://github.com/khorne-hub/4u-native) (MH4U para Android y PC, de khorne-hub), que dibuja con Vulkan a través de [NXVK](https://github.com/PalindromicBreadLoaf/nxvk). Debajo no corre ningún emulador.

La compilación nativa es **MH4 Genesis (versión modificada)**: contiene material de 4u-native, modificado. No es el 4u-native oficial, y no está hecha ni respaldada por khorne-hub.

## Documentación

| Para qué | Documento |
|---|---|
| Arquitectura, prioridades, riesgos y criterios de éxito | [Plan maestro](docs/PLAN.md) |
| El sprint vigente y sus tareas | [Sprint 7](docs/roadmap/SPRINT-07.md) |
| Todo lo que se probó, con sus comandos y resultados | [Registro de experimentos](docs/EXPERIMENTOS.md) |
| Decisiones de arquitectura | [ADR](docs/decisions/) |
| Compilar la ruta nativa | [Compilación nativa](docs/platform/native-switch-build-mh4n.md) y [serie de parches](runtime/switch_native/patches-mh4n/README.md) |
| Los cambios a lo largo del tiempo | [Historial](CHANGELOG.md) y [notas de estado anteriores](docs/roadmap/HISTORIA.md) |
| Cómo se toman y se entregan las tareas | [AGENTS.md](AGENTS.md) |

## Contribuir

- **Los reportes de errores son bienvenidos.** Cuenta:
  - qué hiciste;
  - el modelo de consola y el modo (portátil o dock);
  - los relojes.

  Adjunta el registro que la compilación escribe en la SD (`run.txt` o `stdout.txt`).
- **Nunca adjuntes ni enlaces archivos del juego, claves, volcados ni compilaciones con código del juego.** Los reportes que lo hagan se cierran.

## Apoyar

Si te gustaría apoyarme, también puedes escuchar mi música: además de la ingeniería de software, me dedico al canto. 🎵 [ZeroDLC en YouTube](https://www.youtube.com/@ZeroDLC/videos)

## Créditos

- [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC), de CompaLarios18 y sus colaboradores: el recompilador y el *runtime* nativo.
- [4u-native](https://github.com/khorne-hub/4u-native) (MH4U para Android y PC), de khorne-hub: el *renderer* y los cambios al *runtime* sobre los que se construye la ruta nativa, usados acá en una versión modificada. Sus créditos y su licencia están copiados abajo, como lo piden sus términos.
- [Azahar](https://github.com/azahar-emu/azahar) y Citra: partes del *runtime*, y la base de Dekopon.
- [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), de PalindromicBreadLoaf: la ruta híbrida.
- [NXVK](https://github.com/PalindromicBreadLoaf/nxvk), de PalindromicBreadLoaf, sobre Mesa: Vulkan en la Switch.
- [libnx](https://github.com/switchbrew/libnx) y switch-tools, de switchbrew, y devkitA64, de devkitPro: las herramientas para la Switch.
- El modo de pantalla única pone los menús donde los pone el modo de una pantalla de [Heavenfall](https://github.com/popzol/4u-heavenfall-mod-beta), de popzol y BlitzWOLF (GPL-3.0), sin los cambios que Heavenfall le hace al juego.
- AMD FidelityFX Super Resolution 1 (MIT) y font8x8 (dominio público). Sus avisos están en [`runtime/switch_native/patches-mh4n/`](runtime/switch_native/patches-mh4n/).

## Licencia

MH4 Genesis es software libre bajo la [Licencia Pública General de GNU, versión 3](LICENSE) o (a tu elección) cualquier versión posterior.

- **El material de 4u-native**, de khorne-hub, modificado acá, tiene además los [términos adicionales](ADDITIONAL-TERMS) de khorne-hub, según la sección 7 de la GPL:
  - conservar los créditos del autor;
  - indicar que una versión modificada está modificada, y no presentarla como la oficial;
  - no usar el nombre «4u-native» ni el del autor para nombrar o promocionar una versión modificada.
- **El código de terceros conserva su licencia:**
  - AMD FSR 1, MIT ([aviso](runtime/switch_native/patches-mh4n/THIRD-PARTY-FSR1));
  - font8x8, dominio público ([aviso](runtime/switch_native/patches-mh4n/THIRD-PARTY-FONT8X8));
  - MH4UltimateDC, Azahar, Dekopon, NXVK y libnx, cada uno con la suya (sección 18 del [plan](docs/PLAN.md)).
- **El programa de Windows** se distribuye con los textos de licencia de sus partes y una oferta escrita de su código fuente correspondiente completo (`payload/notices`).
- **El proyecto no distribuye ninguna copia compilada del juego**, porque contiene código generado a partir de él. Quien comparta una tiene que dar con ella su licencia, estos términos y su código fuente correspondiente completo, como lo pide la GPL.

MH4 Genesis no está afiliado a Nintendo ni a Capcom, ni lo respaldan o patrocinan. Monster Hunter es una marca de Capcom. Nintendo Switch y Nintendo 3DS son marcas de Nintendo.

<details>
<summary>Créditos y Licencia de 4u-native, copiados tal cual</summary>

De `README.es.md` de [4u-native](https://github.com/khorne-hub/4u-native) en `cd1b36ed`, como lo piden sus términos adicionales. Sus enlaces relativos apuntan a los archivos de ese commit.

## Créditos

- El recompilador del juego y el runtime nativo vienen de [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC),
  de CompaLarios18 y sus colaboradores.
- Partes del runtime derivan de [Azahar](https://github.com/azahar-emu/azahar) y Citra.
- Del mismo autor: [MHGU para Android y PC](https://github.com/khorne-hub/gu-native), Monster Hunter Generations
  Ultimate recompilado para Android y Windows de la misma forma. Partes de la versión de PC (sus datos de la PC, su lector
  de zip y Discord Rich Presence) siguen a las del MHGU para PC.
- El mod de una sola pantalla es de [jM5557](https://github.com/jM5557/mh4u-single-screen-mod), y no es parte de este
  proyecto.
- Aportaron al desarrollo:
  - tabarong
  - Klark231
  - Alfonso Matador
  - popzol
  - BlitzWOLF
  - jM5557
- El modo de pantalla única pone los menús donde los pone el modo de una pantalla de
  [Heavenfall](https://github.com/popzol/4u-heavenfall-mod-beta), de popzol y BlitzWOLF (GPL-3.0), sin los cambios que
  Heavenfall le hace al juego.
- El creador de la app, que crea el código del juego en el teléfono, la primera vez descarga Python
  ([python.org](https://www.python.org), licencia PSF) y [Zig](https://ziglang.org) (MIT; con LLVM, Apache 2.0 con
  excepciones de LLVM); sus licencias también están en **Licencias** de la app.
- Las librerías que usa este proyecto, con sus licencias, están en [THIRD_PARTY_NOTICES](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/THIRD_PARTY_NOTICES). Sus licencias
  también están en la app: engranaje, **Créditos y licencias**, **Licencias**.

## Licencia

MH4U para Android y PC es software libre bajo la [Licencia Pública General GNU, versión 3](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/LICENSE) o (a tu elección) cualquier
versión posterior, como el runtime de MH4UltimateDC sobre el que se construye. Las partes de terceros conservan sus propias
licencias.

El código de khorne-hub tiene [términos adicionales](https://github.com/khorne-hub/4u-native/blob/cd1b36ed502c4a457497ee457ab64ebeae220bb4/ADDITIONAL-TERMS), como lo permite la sección 7 de la GPL. Quien
comparta la app, modificada o no, tiene que:

- conservar los créditos del autor: los que la app muestra al abrirse, su página **Créditos y licencias**, y las secciones
  **Créditos** y **Licencia** de este archivo;
- indicar que una versión modificada está modificada, y no presentarla como la oficial;
- dar, junto con la app, su licencia y su código fuente completo, como lo pide la GPL.

</details>
