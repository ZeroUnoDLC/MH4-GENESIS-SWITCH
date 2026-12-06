# MH4 Genesis

[English](README.md)

Un port no oficial, hecho por fans, de **Monster Hunter 4 Ultimate** (Nintendo 3DS) a **Nintendo Switch 1**, basado en recompilación estática.

> [!IMPORTANT]
> Este repositorio **no contiene código, datos ni recursos del juego**, y **no hay nada para descargar**. Para compilarlo se necesita una copia propia del juego, obtenida legalmente. No pidas, compartas ni enlaces archivos del juego, claves ni compilaciones que los contengan.

## Qué es

El recompilador de [MH4UltimateDC](https://github.com/CompaLarios18/MH4UltimateDC) traduce de antemano a C el código del juego para la 3DS. Ese C se compila para la CPU ARM64 de la Switch, así que el código del juego no se emula instrucción por instrucción. Un *runtime* pone el resto de la 3DS: sus servicios del sistema, su GPU y su audio.

El proyecto siguió dos rutas:

- **Híbrida (noviembre de 2026).** [Dekopon](https://github.com/PalindromicBreadLoaf/dekopon), un port de Azahar a la Switch, conserva su sistema y su GPU; sólo su CPU se cambia por el código recompilado. En la Switch llegó del arranque a la aldea, los menús, el guardado y las misiones. A 2× sostuvo 30 cuadros por segundo parejos en la aldea y peleando con un monstruo grande.
- **Nativa (la actual).** El *runtime* nativo de MH4UltimateDC está portado a Horizon, el sistema operativo de la Switch. Usa una versión modificada del *renderer* de [4u-native](https://github.com/khorne-hub/4u-native) (MH4U para Android y PC, de khorne-hub), que dibuja con Vulkan a través de [NXVK](https://github.com/PalindromicBreadLoaf/nxvk). Debajo no corre ningún emulador.

La compilación nativa es **MH4 Genesis (versión modificada)**: contiene material de 4u-native, modificado. No es el 4u-native oficial, y no está hecha ni respaldada por khorne-hub.

## Estado (diciembre de 2026)

La ruta nativa, probada en una Switch 1 en modo portátil:

- Arranca y se juega en la aldea y en el campo, con sonido y controles.
- Un menú dentro del juego cambia, en plena partida:
  - la resolución interna (2× o 3×);
  - el escalado AMD FSR 1 y su nitidez;
  - el suavizado de bordes.

  Los guarda en `settings.ini`.
- Cuadros del juego por segundo, mediana de cada corrida:

| Relojes | Resolución | Aldea | Campo |
|---|---|---|---|
| CPU 1020 MHz, GPU 460,8 MHz | 2× | 35,4 | 36,3 |
| CPU 1020 MHz, GPU 460,8 MHz | 3× | — | 25,2 |
| sys-clk al máximo | 3× | — | 33,5 |

Los relojes se fijan con sys-clk. Las cifras son de E165 y E167, en el [registro de experimentos](docs/EXPERIMENTOS.md).

**Todavía falta:**
- 30 cuadros por segundo parejos a 3× con los relojes de arriba. Ahí el límite es la GPU.
- El modo dock, que no se probó.
- Sesiones largas, con una cacería completa y un guardado, en la ruta nativa.

El trabajo actual es el costo de CPU del *renderer*, en el [sprint 7](docs/roadmap/SPRINT-07.md).

## Qué se necesita

- Una Nintendo Switch 1 que ejecute *homebrew*.
- Una copia propia de Monster Hunter 4 Ultimate y su actualización. La referencia es la versión norteamericana con la actualización 1.3.0, el perfil principal de MH4UltimateDC. La europea con la actualización 1.1.0 tiene menos pruebas allá, y ninguna acá.
- Para compilarlo: una PC con Git y Docker. Las recetas están escritas para Git Bash en Windows.

Cómo obtienes y usas tu copia depende de ti y de la ley de tu país.

## Compilar

Todavía no hay una compilación guiada para jugadores. Hoy compilarlo es un trabajo de desarrollo:

1. Descargar los árboles de upstream en los commits fijados: MH4UltimateDC, 4u-native `cd1b36ed` y NXVK.
2. Extraer los archivos del juego de tu copia a un volumen de Docker.
3. Aplicar la serie de parches de este repositorio y compilar el NRO en una imagen de devkitA64 con `tools/s6_native.sh`.

Las recetas son la de la [compilación nativa](docs/platform/native-switch-build-mh4n.md) y la de la [serie de parches](runtime/switch_native/patches-mh4n/README.md). Todo lo que se genera a partir de tu juego se queda en tu equipo: nunca lo subas a un repositorio ni lo compartas.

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
- **El proyecto no distribuye compilaciones**, porque una compilación contiene código generado a partir del juego. Quien comparta una tiene que dar con ella su licencia, estos términos y su código fuente correspondiente completo, como lo pide la GPL.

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
