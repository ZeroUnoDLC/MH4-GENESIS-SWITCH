# S7-06: la pantalla única (`onescreen`) de 4u-native, y qué le falta a nuestro NRO (estudio)

Estudio, sin cambios de código en el árbol ni parches. El director pidió hacer `onescreen` ahora y «guiarse de cómo presenta 4u-native». Esta nota dice cómo lo hace 4u-native de punta a punta, qué de eso ya anda en nuestro NRO de Horizon, qué falta, y deja tres opciones.

Marcas: **[V]** verificado (leído en el código o medido, con su fuente), **[I]** inferido, **[?]** desconocido.

Fuentes, sólo lectura:

- 4u-native `cd1b36ed` clonado en `upstream/4u-native` (ignorado por Git): `app_native/` (la app de teléfono/PC, SDL3 + GL) y `mh4n/`. Rutas `fichero:línea` de ese clon.
- El árbol parcheado del volumen `mh4g-s7` (`/work/mh4n-src`, parches 0001–0074), montado `:ro`. Rutas relativas a ese árbol, con el prefijo `mh4n:` cuando se habla de la copia de 4u-native.
- Nuestras notas: `docs/research/4u-native-fuente.md`, `docs/research/s7-05-mejoras-gpu-nativo.md`, `docs/research/s7-05-cpu-renderer.md`, `docs/EXPERIMENTOS.md` (E122–E126) y `docs/decisions/ADR-004`.
- Datos crudos de los experimentos de la PC (privados, ignorados por Git): `artifacts/S7-06a-20261201/`.

## 1. Resumen

| Pregunta | Respuesta corta |
|---|---|
| ¿Cómo lo hace 4u-native? | **Dos mitades separadas.** (1) *El juego* dibuja los menús de la pantalla táctil en la de arriba: `onescreen.cpp` cambia, una vez por cuadro, los bits de pantalla de cada grupo raíz del GUI (`grupo+0x44`, bits 14–17) y escala su proyección. (2) *La app* muestra la de arriba a toda la ventana y la táctil **escondida** (con un botón para traerla), o en una esquina. Ninguna mitad depende de la otra. |
| ¿Anda la mitad del juego en nuestro NRO? | **No.** La opción está, pero **no se activa con nuestra biblioteca de código EUR v1.1.0**: `GameFunctionsKnown()` da falso. Medido en la PC: con `MH4U_SINGLE_SCREEN=1` las 46 capturas son idénticas byte a byte a las de sin la opción (sección 6.2). |
| ¿Hay que regenerar la tabla `onescreen_table.h`? | **No.** Regenerada en local desde los RomFS EUR del director, en los cinco idiomas del juego, sale **igual** a la que trae el árbol (0 líneas distintas). Se usa la del árbol y no se commitea nada (sección 3.2). |
| ¿Anda la mitad de la presentación? | **Parcial.** `screen_layout` ya tiene `single` (arriba entero, sin abajo) y `overlay` (abajo en una esquina, con recortes). Falta: que el presentador le diga al *renderer* que la de abajo está escondida (hoy **nunca** lo dice, y se sigue dibujando), y cambiar de diseño en marcha. |
| ¿Anda el tacto? | **No para este caso.** Nuestra entrada manda **todo el panel de 1280×720 a los 320×240 de la pantalla de abajo**, sin pasar por `screen_layout` (sección 5). Con un diseño donde abajo es chica o escondida, el tacto no coincide. Los menús movidos arriba se manejan con los botones, como en 4u-native: ahí tampoco se tocan. |
| Costo esperado | En la aldea (donde la táctil queda con el mapa) la mitad del juego no cambia nada; **esconder la de abajo ahorra sus dibujos** (CPU del hilo del *renderer* y GPU). Cuánto, **no está medido en la consola**; hay una medición sin código (`--env MH4N_TOUCH_HIDDEN=1`, sección 7). |
| Licencia | La disposición es de Heavenfall (popzol y BlitzWOLF, GPL-3.0). Hay que nombrarla en los créditos de la versión que la use; hoy el NRO no la nombra (sección 8). |
| Recomendación | **Opción A** (sección 9): primero la dirección del juego (arreglar el reconocimiento de versión), después esconder la de abajo con un diseño `single`, el tacto por `screen_layout` y un gesto para traerla. Los recortes (opción B) vienen después, si hacen falta. |

Dos correcciones a lo que traía el encargo, con su evidencia:

- **`second_screen.cpp` no es parte de la pantalla única.** Es la «segunda pantalla del dispositivo» de Android (AYN Thor, Retroid Duo): pone la táctil en un segundo monitor (`app_native/second_screen.h`, `CHANGELOG.md:177`). No existe en el árbol `mh4n/` ni en nuestro volumen. [V]
- **Los «recortes de la táctil compuestos sobre la de arriba» no son automáticos con `single_screen`.** En 4u-native son dos funciones opcionales de la app: el *quick items* (un trozo de la táctil, `quick_items.h`, apagado por defecto) y la *vista de la aldea* (`town.h`: la táctil grande en el centro). El compositor de `native` sí sabe dibujar recortes (`Layout::views`), pero la app de 4u-native no lo usa (la nota `4u-native-fuente.md:70` ya decía que la app dibuja con GL y no con `present/`). [V]

## 2. Las dos mitades, en una figura

```
 EL JUEGO (port/src/onescreen.cpp, en el hilo del juego)         LA APP (app_native/, o nuestro horizon_display)
 ───────────────────────────────────────────────────────         ───────────────────────────────────────────────
 sMhLayout: grupos raíz, cada uno con su pantalla                top = ventana entera (5:3, centrada)
   (grupo+0x44 bits 14-17: 0 arriba, 7 táctil)                   táctil = escondida (botón) o esquina
 Frame(): tabla -> pantalla "en vigor" -> escribe esa pantalla   ScreenHidden(1) = true -> el renderer no dibuja
   en cada grupo colocado y su prioridad                           la táctil (ahorra CPU y GPU)
 ObjectConstants(): copia de las constantes de la pasada con     tacto: un dedo DENTRO del rectángulo de la táctil
   la proyección escalada y movida (el grupo y todos sus           -> (x,y) en 320x240; fuera, no es del juego
   paneles siguen)
 Heavenfall (GPL-3.0): qué menú va dónde, a qué escala           opcional: recortes (quick items, vista de aldea)
```

## 3. La mitad del juego (pregunta 1)

### 3.1 Cómo decide qué va dónde

| Paso | Qué hace | Fuente |
|---|---|---|
| Interruptor | `single_screen` en `mh4u.ini` o la variable `MH4U_SINGLE_SCREEN` (la variable manda; vale `1/on/true/yes`). Apagado por defecto en el runtime. | `mh4n:port/src/hooks.cpp:224-226`, `:455-456`, `:573`, `:578-583` [V] |
| Puerta | `OneScreen::Frame(ctx, options.single_screen && GameFunctionsKnown(), …)` antes del cuadro del juego. | `hooks.cpp:857-859` [V] |
| `GameFunctionsKnown()` | `!effects_unknown`: es el resultado de comprobar que las tablas de funciones virtuales (*vtables*) del juego guardan las funciones que las direcciones del puerto nombran. Si alguna no coincide («otra versión del juego») el modo se queda apagado, porque llama a dos funciones del juego. | `hooks.cpp:2273-2299` [V] |
| Qué grupos mira | Recorre `sMhLayout.main.groups[]` (`onescreen.cpp:80-88`, `:405-430`). El nombre de cada grupo se busca por *hash* en `kNames`; los que tienen bloque son «colocables». | [V] |
| Qué pantalla está «en vigor» | Tres canales; en cada uno vale **la primera regla de `kScreens`** cuyos grupos «todos/alguno/ninguno» están mostrados. Además dos nombres falsos: una pregunta sí/no abierta y la escena de misión. | `onescreen.cpp:454-464`, `:420-452` [V] |
| Qué escribe | Por grupo: la pantalla (arriba, escondida=15, abajo=7), la prioridad de dibujo y, para los que se mueven, una escala y un desplazamiento. Lo que cambia lo anota y lo devuelve **como el juego lo tenía** cuando el grupo ya no está colocado o la opción se apaga. | `onescreen.cpp:477-546`, `:236-256` [V] |
| Cómo mueve | `nLayout::objectConstants` (hook por nombre, `config/hooks.txt:20`): da al grupo una copia de las constantes de la pasada con la proyección escalada y movida. Si el cuarto de constantes del dibujo está lleno, pide otro al asignador del juego. | `onescreen.cpp:571-656` [V] |
| Qué oculta | `kHides`: algunos paneles internos de un grupo se ocultan mientras está colocado. | `onescreen.cpp:296-328` [V] |

El juego no se toca en disco ni en memoria de datos: «Nothing is read from or written to the game's files» (`onescreen.cpp:17`). La disposición viene de `config/onescreen.json` (3369 líneas): 18 *layouts* que pasan a arriba, 32 con ajuste propio, 80 bloques y 34 reglas de pantalla, más 2 «marcos». [V]

### 3.2 ¿Sirve la tabla enviada para cualquier idioma y región?

| Qué | Resultado |
|---|---|
| Qué entra a `tools/onescreen_table.py` | `config/onescreen.json` y los *layouts* (`<idioma>/data/*.arc`) de **los RomFS del propio jugador** (`--romfs romfs.bin --romfs update_romfs.bin --lang xxx`). Sale `port/src/onescreen_table.h` con sólo *hashes* de nombres de grupo y números. [V] |
| Lo que dice la herramienta | «Los *layouts* son iguales en los cinco idiomas salvo unos píxeles de tres (comprobado en USA v1.3.0)». [V] `tools/onescreen_table.py:12-13` |
| **Experimento 1 (PC, 1 de diciembre)** | Con los RomFS **EUR v1.1.0** del director (`mh4g-s609:/game`, sólo lectura), la herramienta corrida desde el árbol `:ro` y con la salida en `artifacts/S7-06a-20261201/regen/`: idiomas `eng spa fre ger ita` dan **327 bloques, 461 nombres, 72 pantallas, 341 lugares**, y `diff` contra la tabla del árbol: **0 líneas distintas** (salvo los 4 renglones de cabecera que nombran el idioma). `jpn` no existe en el RomFS EUR (la herramienta escribe una tabla parcial, 94 bloques; no sirve ni se usa). [V] |
| Conclusión | **La tabla del árbol vale para el juego EUR v1.1.0 en sus cinco idiomas.** Regenerar en local no es necesario; sólo queda como comprobación si algún día cambia la versión. Coincide con la regla del README (`patches-mh4n/README.md:77`): no se regenera ni se commitea una nuestra. [V] |
| Región/versión del *código* | Distinto de la tabla: las **direcciones** de funciones y datos que `onescreen.cpp` usa son de USA v1.3.0 (`onescreen.cpp:79-118`) y se traducen con `GameAddr` (`mh4n:port/src/game_addr.h`) **si la biblioteca trae su tabla** (`rc_game_version`, `rc_port_addr_*`) o con las tablas de corrimientos del propio puerto (`game_shifts.h`, `config/shifts/eur_v110.txt`: «31364/31409 funciones listadas, mapeadas»). [V] |

### 3.3 Qué menús se mueven y cuáles se quedan (de la documentación y de la tabla, no de capturas con la opción activa)

- **Se mueven a la pantalla de arriba** (README de 4u-native, «Step 2», líneas 239–249): el menú del título, los mostradores de misiones y sus listas, la cantina, las tiendas, los menús del Palico, las páginas de ayuda y las preguntas sí/no. Los botones de «Confirmar/Volver» y las preguntas van junto a las cajas, no encima. [V, documentación]
- **Se quedan en la táctil** (`TOUCH_ONLY` de `tools/onescreen_table.py:46`, seis *layouts*; y el README: «el mapa de la aldea, el mapa del mundo, el teclado y la creación de personaje»). Son lo que sólo se maneja con el dedo; Heavenfall les da el pad con código propio, que 4u-native **no** trae (`onescreen.json`, descripción: «lo que Heavenfall cambia en los ficheros… queda fuera»). [V]
- **En una cacería no cambia nada** (README). [V, documentación]
- Lo que vi en las capturas **sin** la opción efectiva (sección 6.2): en la pantalla «Elegir personaje» la lista de partidas está abajo; en la aldea, abajo van el botón de menú, Tarjeta del gremio, Gestos, Amigos, el mapa de la aldea, Cazadores a sueldo y el mapa del mundo. Todo eso es lo que la opción movería (la lista) o dejaría (el mapa). La comprobación con la opción activa **no se pudo hacer** (sección 6).

## 4. La presentación en 4u-native (pregunta 2)

### 4.1 Qué hay en el repositorio y qué no

| Pieza | Qué es | ¿La usa la pantalla única? |
|---|---|---|
| `app_native/android_main.cpp`, `app_native/pc/pc_main.cpp` | Ventana SDL3, composición con GL/SDL, interfaz Dear ImGui. Calculan el diseño con **su propia** `ComputeLayout` (`android_main.cpp:517-575`, `pc_main.cpp:445-460`). | **Sí.** |
| `app_native/shared_screens.cpp`, `pc/pc_screens.cpp` | Las imágenes del *renderer* a la ventana (EGLImage en Android, memoria compartida NT en PC). | Sí, como transporte. |
| `app_native/second_screen.cpp` | La táctil en un segundo monitor (Android). | No (otra función). |
| `app_native/quick_items.cpp`, `town.cpp` | Recortes: el panel de atajos de objetos y la táctil grande en el centro. | Opcional. |
| `mh4n/native/src/screen_layout/`, `present/` | Los diseños de Azahar y el compositor Vulkan, **idénticos a `native`** (`4u-native-fuente.md:70`). | **No en la app de 4u-native.** Sí en **nuestro** `horizon_display`. |

### 4.2 El diseño que usa la app cuando `single_screen` está encendido

| Aspecto | Qué hace | Fuente |
|---|---|---|
| Quién lo decide | **No es automático por el diseño.** `single_screen` hace dos cosas en la app: pone la variable al juego y **arranca la táctil escondida** (`ui_set_bottom_default(false)`), y sólo con el juego USA (`content_title() == kContentTitle`; con otra región no la esconde). Apagar la opción vuelve a mostrarla. | `android_main.cpp:726-753`, `pc/pc_main.cpp:1165-1175`, `settings_panel.cpp:1128-1135` [V] |
| Valor por defecto | **Encendido en Android, apagado en PC** («su ventana tiene lugar para las dos»). Se escribe en `mh4u.ini` en el primer arranque y se completa en los archivos viejos. | `first_run.h:30-37`, `first_run.cpp:178` [V] |
| Diseño con la táctil escondida | `Overlay` sin esquina: la de arriba «tan grande como deje la ventana» (`scale = min(w/tw, h/th)`), centrada. En 1280×720: **1200×720** con 40 píxeles de borde a cada lado. | `android_main.cpp:567-568` [V] |
| Táctil en una esquina (cuando se la trae) | **Superpuesta** en la esquina elegida (inferior derecha por defecto; las cuatro), **alto = 42 % del de la ventana** (rango 20–60 %), margen 8 px, opacidad 30–100 %. Se configura: `[Display] Layout/Corner/Size/Opacity` de `mh4u-app.ini`. Los otros diseños son `stacked`, `side` y `second`. | `android_main.cpp:441-460`, `:567-575`, `settings_panel.cpp:143-148`, `:938-942` [V] |
| Cómo se trae | Un botón de la interfaz (en la izquierda) y la opción *Touch screen*; la elección se recuerda aparte con controles táctiles y sin ellos. | `ui.h:79-88`, `touch.cpp:5136-5147` [V] |
| Ayudas de la app con los menús arriba | Los botones táctiles de la pantalla que cubran más de la mitad de un menú se dibujan tenues; el engranaje de ajustes se corre a la esquina inferior izquierda; en una pantalla más ancha que 16:9 los menús se recortan a los 400 px de la consola (la propia mitad del juego, `onescreen.cpp:354-391`). | `touch.cpp:1576-1630`, `CHANGELOG.md:290-296` [V] |
| Recortes (opcionales) | **Quick items** (`quick_items` en `mh4u.ini`, apagado): en una misión, el panel de atajos de objetos de la táctil como un trozo propio sobre la de arriba, movible y de tamaño ajustable; un toque ahí es un toque en esa parte de la táctil (`quick_items_touch`). **Vista de aldea** (`town.cpp`): las acciones de aldea sin la táctil (Tarjetas, Gestos, Amigos, Cazadores a sueldo) abren la táctil **grande en el centro**. Para el trozo, la táctil se dibuja sólo 8 cuadros de cada 30 (`WindowSink::ScreenHidden`), porque dibujarla siempre costó una cacería de 103 a 86 FPS en un teléfono con Adreno 830 a 3×. | `quick_items.h:1-13`, `town.h:1-8`, `android_main.cpp:253-306` [V] |

**Lo importante para nosotros:** 4u-native no usa un compositor propio para la pantalla única: su «una pantalla» es **la de arriba a ventana completa + la táctil escondida y un botón**. La táctil en una esquina y los recortes son extras de la app. Esto simplifica el trabajo: el diseño `single` de `screen_layout` ya es eso.

## 5. La entrada táctil (pregunta 3)

| Qué | Cómo está | Fuente |
|---|---|---|
| 4u-native: del dedo al toque de la 3DS | Un dedo que **baja dentro del rectángulo de la táctil** (`layout.bottom`, si se muestra) es el lápiz: `x = (px − b.x)/b.w × 320`, `y` igual × 240, recortado a 0–319 / 0–239; movimiento y soltar siguen al mismo dedo. Un dedo en el trozo de *quick items* se mapea por el recorte de ese trozo. Cualquier otro dedo es de los controles de la app (cámara, botones). | `android_main.cpp:1075-1086`, `:1216-1238` [V] |
| ¿Se pueden tocar los menús **movidos arriba**? | **No.** El mapeo sólo mira el rectángulo de la táctil, y los menús movidos están a otra escala y posición en la de arriba. La app los maneja con el pad: «el pad de menús» (cruz, L/R como pestañas, el stick mueve el cursor), `touch.cpp` `menu_area` y el aviso del *CHANGELOG* «el pad que sale en los menús del juego». Lo que sigue necesitando el dedo (mapa de la aldea, mapa del mundo, teclado, creación de personaje) es lo que trae de vuelta el botón de la táctil. [V] por el código; **[I]** que el juego navegue sus menús con el pad en todos los casos: es lo que declara el README («Nothing changes in a hunt», «the menu pad»), no lo comprobé en el juego. |
| Nuestro NRO (`--input-source horizon`) | `hidGetTouchScreenStates`, primer dedo, y `MapTouch(raw_x, raw_y)`: `x·320/1280`, `y·240/720`. **Todo el panel es la pantalla de abajo**, estirada 4×3 por píxel. El comentario lo dice: «hasta que el *renderer* dé un diseño… el mapeo de `screen_layout` lo reemplazará». | `native/src/horizon_devices/input_map.cpp:42-50`, `input_map.h:9-12`, parche `0042` [V] |
| Qué hay hecho para el reemplazo | `screen_layout::TouchTracker` (`Press/Move/Release`, de Azahar): usa el rectángulo de abajo, el recorte, los recortes extra (`views`) y recorta un movimiento que sale de la pantalla. **Nadie lo llama** fuera de sus pruebas. | `native/src/screen_layout/touch.cpp`, `screen_layout.h:111-138` [V] |
| Qué cambiaría en Horizon | El mapeo del panel pasa por `TouchTracker` con **el diseño vigente** (el mismo que calcula el presentador), así que el toque sólo cuenta dentro del rectángulo de abajo cuando se muestra. Esto además corrige el diseño `large` de hoy, donde tocar la táctil chica no coincide. **Un toque en el panel con la de abajo escondida no es del juego**: queda libre para un gesto que la traiga (sección 9, opción A). | [I], por el código |

Dato cruzado: el comentario de `0071` dice que con `single` «los dibujos de la pantalla de abajo escondida ya se dejan fuera (la regla de la pantalla escondida)». **Eso no ocurre en Horizon hoy**: ver sección 6.3. [V]

## 6. Qué anda en nuestro NRO y qué falta (pregunta 4)

### 6.1 Tabla por pieza

| Pieza | Estado | Evidencia |
|---|---|---|
| Opción `single_screen` / `MH4U_SINGLE_SCREEN` en el NRO | **Llega** al código de 4u-native: la lee `LoadOptions`. La `mh4u.ini` también sirve (carpeta de usuario). **Corregido (E129):** aquí decía que `--env NAME=VALUE` (parche `0065`) pone la variable antes de arrancar; **es falso en Horizon**: `--env` sólo acepta nombres `MH4N_` y con `MH4U_…` el NRO sale enseguida. En la consola se usa `--set 0:single_screen=on` (`port/src/schedule.cpp`, compilado en el NRO `view`), probado en la [sesión 1](../testing/s7-06-consola-1.md). En la PC, `tools/s7_view_pc.sh` pasa `MH4U_SINGLE_SCREEN` por el entorno del proceso, y ahí sí anda. | `hooks.cpp:506-583`; `0065`; E129 [V en consola] |
| Mitad del juego | **Bloqueada** por `GameFunctionsKnown()` (6.2) | Experimento 2 |
| Tabla | **Lista**, vale para el EUR del director | Experimento 1 |
| Diseño `single` (arriba entera, sin abajo) | **Existe** (`--layout single`) | `horizon_display.cpp:265-267`, `bottom_scale.h` [V] |
| El *renderer* deja de dibujar la de abajo escondida | **Falta** el aviso del presentador (6.3) | [V] |
| Diseño `overlay` (abajo en una esquina, 0,67×) | **Existe** (`--layout overlay --bottom-height 0.2222 --bottom-corner br`), fijo por argumentos | `horizon_display.cpp:271-273`, `:283-317` [V] |
| Cambiar de diseño en marcha (el botón de 4u-native) | **Falta.** `LayoutSource` se evalúa en cada presentación (`horizon_display.cpp:401-412`), así que cambiar es leer un átomo, pero nadie lo escribe. | [V] el *hook*; [?] que el cambio sea limpio |
| Recortes (`views`, `crop`) | El compositor **los dibuja** (`present/compositor.cpp:445-452`) y `screen_layout` los calcula; **nadie los alimenta** (6.4) | [V] |
| Tacto por el diseño | **Falta** (sección 5) | [V] |
| Opciones y valores por defecto | **Faltan**: no hay `--onescreen` ni valor por defecto; `--layout` es la única perilla y es fija | [V] |
| Créditos de Heavenfall | **Faltan** en el NRO (sección 8) | `0030`, `PrintCredits` [V] |

### 6.2 La mitad del juego no se activa (Experimento 2, PC)

**Qué:** G2 hasta el cuadro 2300 (título → «Elegir personaje» → carga → aldea) con y sin `MH4U_SINGLE_SCREEN=1`, a `--scale 1`, `--render-thread off --screens-zero-copy off`, una captura cada 100 cuadros, con `MH4N_ONESCREEN_TRACE=1` en la corrida activa. Biblioteca `g1-det` de `mh4g-s7pc`, juego EUR v1.1.0.

```
MH4U_SINGLE_SCREEN=1 MH4N_ONESCREEN_TRACE=1 SCALE=1 EXTRA_ARGS="--render-thread off --screens-zero-copy off" \
  MH4N_SCREEN_WAIT=1 USER_BASE=/mh4g/artifacts/S7-05-20261129/sd/switch/mh4g/native/playbase \
  INPUT_FILE=/mh4g/tools/inputs/g2-aldea.txt SHOT_EVERY=f100 VIEW=os-on OUT=artifacts/S7-06a-20261201/os-on \
  tools/s7_view_pc.sh run 2300        # y lo mismo sin las dos variables, VIEW=os-off
VIEW=os-off OUT=artifacts/S7-06a-20261201/cmp tools/s7_view_pc.sh compare os-on
```

(El *script* necesitó un pase de variables: sección 10.)

**Resultado [V]:**

- La corrida activa **no imprime** ninguna línea `one screen: on (...)` ni `one screen: screens ...` (con la traza encendida deberían salir). Sí imprime, en las dos corridas: `effects: uEffect's vtable 00e6b990 holds 00affd04 where 00affcb4 was expected (another version of the game): the Effects option does nothing`.
- `compare`: **46 ficheros iguales, 0 distintos** entre las capturas de arriba y de abajo, con y sin la opción (los demás 80 son volcados compuestos que la corrida activa no conserva).
- Dos corridas de 2300 cuadros terminaron con el cierre normal de la PC.

**Por qué (de la lectura del código, [V] cada eslabón):**

1. La biblioteca de código EUR de este proyecto se hizo con el C generado en S1 (`/g04/s1/new/src`, herramientas de MH4UltimateDC con los corrimientos EUR), **no** con `tools/build_game.py --game-version eur_v110` de 4u-native. `nm -D g1-det.so` sólo muestra `rc_build_mode`: **no tiene** `rc_game_version` ni `rc_port_addr_*`.
2. Sin tabla, `GameAddr` deja cada dirección como la de USA v1.3.0 y la da por «conocida» (`game_addr.h`: `known_ = table.empty() || …`), y `SetGameAddresses` sólo completa con los mapas propios si la tabla ya traía algo y la versión (`game_addr.h:111-133`).
3. En EUR esas direcciones están corridas (la `render` de `uEffect` está en `00affd04`, no en `00affcb4`). `EffectsApply` lo detecta, marca `effects_unknown` y `GameFunctionsKnown()` da falso: `OneScreen::Frame(ctx, false, …)` no hace nada. El mismo origen explica otra línea de la corrida: `gather everything in one press: off with this code library: it has no function at 005B95B0`.
4. El diseñador de 4u-native lo preveía: «false para una biblioteca de otra versión hecha sin sus direcciones (EUR v1.1.0 hecha antes de 1.0)… el modo, que llama a dos funciones del juego, queda apagado» (`hooks.cpp:2292-2298`).

**[?]** No pude comprobar que con las direcciones bien puestas los menús **se vean** arriba: no se puede cambiar el árbol, y regenerar la biblioteca (EUR, ~8 min de emisión y compilación según E31, más el NRO) es el experimento 3 de la sección 9. Tampoco que el mapa de corrimientos EUR contenga las cinco direcciones nuevas del puerto (`FN_GROUP_CHANGED`, `FN_PANE_REDRAW`, `FN_ROOM_MORE`, `PROMPT_OWNER`, `SMHLAYOUT_INSTANCE`; sólo se ve que el mapa cubre 31364 de 31409 funciones).

### 6.3 El presentador nunca dice que la de abajo está escondida

- `present::ScreenSink::ScreenHidden(screen)` existe para que un presentador le diga al *renderer* «nadie muestra esta pantalla: no dibujes» (`present.h:255-265`). `DisplayMemGpu` lo pregunta cada VBlank y, si hay un sink que lo dice, `SetTouchScreenShown(false)` hace que el *renderer* **deje fuera los dibujos de la táctil** (`display_mem.cpp:245-252`; `native_gpu.cpp:1369-1376`, `:1426-1429`; activo en todas las GPU salvo `MH4N_TOUCH_SKIP=0`, `:2098-2100`). [V]
- Quien lo dice hoy: la app de 4u-native (`WindowSink::ScreenHidden`, `android_main.cpp:293`) y el sink de capturas (sólo para medir). **`swapchain::Presenter` no lo redefine** (`grep ScreenHidden` en `native/src`: sólo `present.h`, `display_mem.*` y `shots.*`). [V]
- Consecuencia: con `--layout single` el compositor no muestra la de abajo, pero el *renderer* **la sigue dibujando entera**. Es lo contrario de lo que afirma el texto de `0071`. [V]
- Mientras no exista: `MH4N_TOUCH_HIDDEN=1` (variable que sí llega con `--env`) fuerza la regla (`native_gpu.cpp:8602-8606`). [V]

### 6.4 Los recortes de nuestro compositor no están conectados

`NativePlatform::SetScreenOverlay` guarda el `touch_overlay` y, en misiones, el recorte del mapa y de la cámara de objetivo (`hooks.cpp:2044-2100`, `QuestOverlay`), y `NativePlatform::Overlay()` lo devuelve (`platform_native.cpp:427`). `horizon_display` arma el diseño con **su propio** `config.overlay` (de `--bottom-height`, `--bottom-corner`) y no lee el de la plataforma (`horizon_display.cpp:401-412`). Es decir, la opción `touch_overlay` y los recortes de MH4UltimateDC **no hacen nada** en nuestro NRO. [V] En 4u-native tampoco los usa la app (usa los suyos), así que no hay una «referencia» a copiar para ellos.

## 7. Costo esperado (pregunta 5)

| Pieza | Efecto esperado | Evidencia |
|---|---|---|
| Mitad del juego, en la aldea | **Ninguno**: el mapa, el botón de menú y los de la aldea quedan en la táctil (3.3). | README; capturas (6.2) [I] |
| Mitad del juego, en menús | **Más dibujos arriba** (listas, cajas) y menos abajo; los menús son pantallas quietas con pocos dibujos comparados con una cacería. | [I]; **[?]** no medido |
| Esconder la de abajo (la parte que da tiempo) | Se dejan **fuera sus dibujos**: CPU de grabación y GPU. Cuánto vale con el 1× de `0071` ya puesto: **no medido**. Referencias de otro hardware: «en un Adreno 830 a 3× los dibujos de la táctil escondida eran el **18 %** de los ciclos de la GPU por cuadro» (`native_gpu.cpp:2099`); Mali: 66,2 → 48,2 ms y 19,8 → 16,7 ms (`:8598-8601`); en nuestro híbrido el 1× ahorraba −8,3 ms de 54 a 3× (E73–E75). | [V] las citas, **[?]** el valor en la X1 con `0071` |
| `0070`/`0071` (la de abajo a 1×) | La regla de `0071` se decide **una vez al arrancar** con el diseño de `--layout`. Con `single` da «no se ve → apagado» (`bottom_scale.h`); si el jugador luego trae la táctil a la esquina a 0,67× se dibujaría a 3× (el costo que `0070` quitó). Hay que evaluar el aviso con el tamaño **de la esquina** aunque el diseño de arranque sea `single`. | `0071`; [V] el mecanismo, [I] el efecto |
| Diseño `single` a 3× | La de arriba mide 1200×720 y la ventana la muestra a 1200×720: **1:1**, sin reducción (en `large` se reduce a 1066×640 con muestreo `nearest`). Es una mejora de imagen gratis, no de costo. | `screen_layout.cpp:67-98`; aritmética [V] |
| Recortes (opción B) | Dibujar la táctil 8 de 30 cuadros para un recorte cuesta un poco; 4u-native midió 103 → 86 FPS a dibujarla siempre (Adreno 830, cacería). Para nosotros: **[?]** | `android_main.cpp:256-257` |

**Medida que no necesita código (propuesta):** en la aldea a 3×, el NRO de hoy con `--env MH4N_TOUCH_HIDDEN=1` contra sin la variable, ABBA, con `MH4N_GPU_COUNTERS=60`. Da el techo del ahorro de esconder la de abajo (sin el aviso del presentador, que sólo falta para que el *renderer* se entere en serio). Es seguro: la imagen de abajo queda congelada, que en la aldea no se ve en el diseño `large` sin mirar la chica.

## 8. Licencias y créditos (pregunta 6)

| Qué | Dato | Fuente |
|---|---|---|
| Origen | La disposición («qué menú va dónde, a qué escala») es de **Heavenfall Beta, de popzol y BlitzWOLF, GPL-3.0**, commit `7eebb7a3…`, repositorio `github.com/popzol/4u-heavenfall-mod-beta`. 4u-native la tomó «sin los cambios de Heavenfall al juego» y escribió `onescreen.cpp` y la herramienta. | `config/onescreen.json` (campo `source`), `onescreen.cpp:17-18`, `onescreen_table.py` [V] |
| Qué pide 4u-native | En su sección «Credits»: «Single-screen mode places the menus where Heavenfall's single-screen mode puts them, by popzol and BlitzWOLF (GPL-3.0), without Heavenfall's changes to the game.» Además nombra a popzol y BlitzWOLF entre quienes contribuyeron. Y su `ADDITIONAL-TERMS` pide conservar sus «Credits» y «License» tal cual y los créditos de la página «Credits & Licenses». | `README.md:1066-1076`; `ADDITIONAL-TERMS` (lista de cumplimiento en `patches-mh4n/README.md:61-70`) [V] |
| Estado hoy | `PrintCredits` (parche `0030`) nombra a khorne-hub, MH4UltimateDC y Azahar. **No nombra** a Heavenfall, porque hasta ahora ninguna versión usa la tabla. | `0030` [V] |
| Qué hay que mostrar al activarla | Una línea más en `PrintCredits`, y en la futura página de créditos (S7-03): «La disposición de los menús de la pantalla única es de Heavenfall (popzol y BlitzWOLF, GPL-3.0), sin sus cambios al juego», con el enlace. Y mantener el aviso de la sección 7 de siempre. La tabla generada ya lleva el crédito en su cabecera (`onescreen_table.h:1-4`). | [I] mi lectura del texto, **sin revisión legal** |
| Compatibilidad | GPL-3.0 con GPL-3.0-or-later más los términos adicionales de khorne-hub: nada nuevo. La tabla no contiene datos del juego (sólo *hashes* de nombres y números): se queda en el árbol como hoy, y **no** se regenera ni se commitea una nuestra. | `patches-mh4n/README.md:77`, PLAN §18 [V] |

## 9. Opciones para el director (pregunta 7)

Dos hechos ordenan las opciones: **(a)** sin arreglar el reconocimiento de versión, nada de la mitad del juego anda; **(b)** nuestro presentador ya trae `single` y `overlay`, así que seguir el camino de 4u-native (arriba entera, abajo escondida, botón para traerla) es **poco código nuevo**.

### Opción A (recomendada): la pantalla única como 4u-native, sin recortes

**Alcance** (parches 0075 y siguientes, un asunto por parche, cada uno con su prueba primero):

| Parche | Qué | Archivos y tamaño (estimado) |
|---|---|---|
| **0075** reconocimiento de versión | Cuando la biblioteca no trae `rc_game_version`, el *runner* la deduce de la carpeta del juego (programa `…126100` y versión 1040 de la actualización → `eur_v110`, `versions.json`) y llama a `SetGameAddresses` con esa clave y una tabla vacía rellenada por `ShiftedAddress`. Hoy `SetGameAddresses` sólo rellena si la tabla ya traía algo (`game_addr.h:117-124`). Es el **cambio con más riesgo**: toca la traducción de *todas* las direcciones del puerto, no sólo las de `onescreen` (cambia `gather`, `JOB_POLL_SLEEP_RET`, efectos…); se acepta con G1 determinista (los *hashes* de E92 no deben moverse: G1 usa `--gpu null`) y con que las líneas «no function at…» desaparezcan. | `platform_native.cpp` (~40 líneas), `game_addr.h` (~15), prueba nueva (~80) |
| **0076** aviso de pantalla escondida | `Presenter::ScreenHidden(1)` = «el diseño vigente no muestra la de abajo». Un `std::atomic` que escribe el hilo de presentación al calcular el diseño. | `swapchain/presenter.h` y `.cpp` (~30), prueba (~60) |
| **0077** tacto por el diseño | `MapTouch` se reemplaza por `screen_layout::TouchTracker` con el diseño vigente (un átomo/ranura compartida entre `horizon_display` y `horizon_devices`). Arregla también `large`. | `horizon_devices/horizon_input.cpp` (~60), un encabezado compartido (~40), prueba (~100) |
| **0078** perilla y gesto | `--onescreen on\|off` (pone `MH4U_SINGLE_SCREEN` y el diseño `single`); un **toque en una zona fija del panel** (p. ej. la esquina inferior izquierda, ~140×140 px) trae/esconde la de abajo: diseño `overlay` a 0,67× esquina inferior derecha ↔ `single`. El aviso de `0071` se decide con el tamaño **de la esquina** (sección 7). Créditos de Heavenfall en `PrintCredits`. | `horizon_display.cpp` (~100), `bottom_scale.h` (~20), `switch_entry.cpp` (~5), prueba (~80) |

**Banderas y valores por defecto:** `--onescreen` **apagada por defecto** hasta que el director acepte; después, encendida en Horizon (como `0064` y `0071`), con `--onescreen off` para comparar. Se respeta el orden de 4u-native: la opción de juego manda el diseño, no al revés.

**Desviaciones de 4u-native, y por qué:**

- El gesto de traer la táctil es una zona del panel, no un botón de interfaz: nuestro NRO no tiene interfaz. [I]
- 4u-native lo apaga con otra región que USA (`content_title()`); nosotros lo encendemos con EUR cuando **0075** pasa, porque es la región del director y la tabla es idéntica (experimento 1). [V la tabla; I el resto]
- Sin el pad de menús: el juego trae el pad nativo en los menús. [I]

**Pruebas en la PC (TDD):**

1. *Unidades*, antes del código (que fallen contra *stubs*, como en `0071`): (0075) con una biblioteca sin versión y una carpeta EUR, `GameAddress(0x00affcb4) == 0x00affd04`; con una biblioteca con versión, no cambia; con una carpeta desconocida, `Known()` queda falso. (0076) `Presenter` con diseño `single` → `ScreenHidden(1) == true`; con `overlay` → falso. (0077) `TouchTracker` en `single` no da toque, en `overlay` da el punto del rectángulo, en `large` también. (0078) la decisión de `bottom_1x` con la esquina; la zona del gesto no se cruza con el rectángulo de abajo.
2. *G1 determinista* igual que E92 (prueba de que 0075 no mueve la traza).
3. *G2 con captura*, `SCALE=3`, el mismo comando de la sección 6.2 con `MH4U_SINGLE_SCREEN=1` y `MH4N_ONESCREEN_TRACE=1`, contra sin la opción: **debe salir** `one screen: on (327 groups placed by 72 rules)` y `one screen: screens …`; las capturas de «Elegir personaje» deben tener la lista de partidas **arriba** y la de abajo vacía de ella; las de la aldea, iguales a las de sin la opción (el mapa queda abajo). Esto prueba la mitad del juego por primera vez.
4. G2 con `--layout single` y el aviso de `0076`: en el registro del *renderer* «the touch screen is hidden: its draws are left out».

**Sesión de consola que lo acepta** (la guía la escribe el agente antes; una corrida por pregunta): (i) arranque en frío con `--onescreen on`: título y «Elegir personaje» **con los botones** (el director mira que la lista esté arriba, completa, sin recortes ni solapes); (ii) la aldea: el mapa **no** está (abajo escondida), el director **toca la esquina** y aparece la de abajo a 0,67×, y **toca el mapa** y la aldea responde (prueba del tacto por el diseño); (iii) un mostrador de misiones, una tienda y la cantina con los botones; (iv) ABBA de la aldea a 3× con y sin `--onescreen`, con los contadores de siempre (el ahorro del punto 5, y el 1:1 del punto 4). El director tiene que **mirar** los menús de (i) y (iii) y **tocar** en (ii).

**Esfuerzo y riesgo:** ~700 líneas con pruebas, ~10 ficheros, 4 parches. Riesgo medio-alto en **0075** (traduce muchas direcciones), bajo en los demás. Si **0075** no anda por un mapa de corrimientos incompleto (6.2, **[?]**), la salida es la opción B-bis de abajo.

### Opción B: A más los recortes de 4u-native (quick items y vista de aldea)

Todo lo de A, más: leer `Port::Hooks::CurrentGameState()` (`items_slot`, `items_wide`, `town_panel`; `hooks.h:126-170`) desde `horizon_display` y alimentar `Layout::views` (el compositor ya dibuja el recorte, `present/compositor.cpp:445-452`) con el trozo del panel de atajos de la táctil sobre la de arriba, más el toque por la vista (`TouchTracker::PressInView` ya existe). Para que el trozo tenga imagen el *renderer* tiene que dibujar la táctil **8 de cada 30 cuadros** (4u-native) o siempre: `ScreenHidden` con ciclo de trabajo, y en 4u-native hubo un error de «la táctil mostrando la de arriba en chico» al volver a dibujarla que corrigieron con 8 cuadros de margen (`android_main.cpp:258-265`; nuestro árbol ya trae esa corrección de `ScreenLeftOut`). **+400 a 500 líneas, +3 parches; riesgo medio** (imagen vieja en la vista, costo de GPU sin medir en la X1). **Sesión:** además, en una misión, tocar el trozo y comprobar que el objeto se usa. Sólo tiene sentido si el director **usa** los atajos de objetos con el dedo hoy; yo no tengo evidencia de que lo haga. [?]

### Opción C (la más barata): sólo la mitad del juego, diseño `large` como hoy

Sólo **0075** (y la línea de créditos). Los menús aparecen arriba a 2,67×; la de abajo sigue a 0,67× como hoy, dibujada, con el tacto como hoy. Es la prueba más rápida de que la mitad del juego anda en la consola y qué tan bien se ven los menús arriba, ~150 líneas, 1 parche, y no toca la presentación. **No cumple el encargo** («la pantalla principal ocupando toda la Switch»): la de arriba sigue en 1066×640. Sirve de **primer paso de A** con su propia sesión corta.

### B-bis (si 0075 se encalla)

Regenerar la biblioteca con `tools/build_game.py --game-version eur_v110` de 4u-native sobre los volcados del director (la ruta de E31: 40 562 funciones, ~27 s de análisis + 19 s de emisión + ~420 s de compilación x86-64 `-O1`, y la compilación para Horizon aparte) y rehacer la línea base de G1. Cuesta una tarde de PC y toca todo el C generado (privado en `mh4g-g04`, **nunca a Git**); lo bueno es que sale con su tabla de direcciones, sin parche. Se decide **después** de la prueba de unidad de **0075**.

### Recomendación

**A, con C como primer escalón.** En orden: (1) la prueba de unidad y **0075**, comprobada en la PC con G2 (punto 3 de las pruebas); (2) una sesión corta de consola sólo con eso (opción C); (3) **0076–0078** y la sesión completa. B se abre sólo si el director pide el dedo sobre el panel de atajos. Cada paso se mide antes del siguiente.

## 10. Cambios de herramientas y sobrantes

- `tools/s7_view_pc.sh`: pase de `MH4U_SINGLE_SCREEN`, `MH4N_ONESCREEN_TRACE` y `MH4N_ONESCREEN_NO_CUT` a la corrida (tres `-e` en `docker run`; tres líneas `[ -n … ] || unset …` en `stage_run`; no pasadas, no se fijan, así que nada cambia para las corridas existentes). Sin edición mientras corría nadie.
- Sobrantes **privados** (ignorados por Git, en `artifacts/S7-06a-20261201/`): `os-off/`, `os-on/` (capturas PPM y PNG del juego), `cmp/`, `regen/` (las tablas regeneradas, incluida la parcial `table-jpn.h`, que se puede borrar), `run2.sh`. Volúmenes de Docker y la copia de lectura del árbol en el *scratchpad* de la sesión: ninguno nuevo en Docker; los de la PC `/w/os-off`, `/w/os-off-user`, `/w/os-on`, `/w/os-on-user` de `mh4g-s7pc` se pueden borrar (miles de volcados). **No se borró nada.**

## 11. Riesgos y lo que no se sabe

1. **[?]** Que el mapa de corrimientos EUR contenga las direcciones nuevas del puerto, y que con ellas los menús se vean bien. Es el primer experimento de la opción A.
2. **[?]** El ahorro real de esconder la de abajo en la X1 con `0071`.
3. **[?]** Que todos los menús movidos se manejen con el pad en EUR y en español (el README de 4u-native dice que probó en inglés y español en teléfonos; la cantina y la herrería «no se alcanzaron»).
4. **[I]** `0075` cambia la traducción de las demás direcciones del puerto (`gather`, efectos, etc.): hoy están «desconocidas» y apagadas en EUR; después quedarán encendidas. Es un cambio de comportamiento de la partida del director, no sólo de la pantalla; hay que anunciarlo y medirlo en la consola.
5. **[V]** El comentario de `0071` («single: los dibujos ya se dejan fuera») no se cumple hoy; conviene corregir esa afirmación en el registro de experimentos cuando el orquestador anote.
6. Privacidad: nada de esta nota contiene datos del juego; las capturas con la partida del director se quedan en `artifacts/`.
