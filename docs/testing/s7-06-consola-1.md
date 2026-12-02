# S7-06, sesión de consola 1: la pantalla única, primer paso (las direcciones del juego y los menús arriba)

Estado: **hecha** el 2 de diciembre (E129). Resultado al final.

Una sola pregunta: **con el NRO de este paso, ¿el NRO reconoce el juego del director (EUR v1.1.0) y, con la opción `single_screen` encendida (`--set 0:single_screen=on`), los menús que 4u-native mueve a la pantalla de arriba se ven ahí, sin romper la aldea?** De dónde sale la pregunta:

- La opción de pantalla única de 4u-native es de dos mitades. **La mitad del juego** (`onescreen.cpp`) cambia en cada cuadro la pantalla de cada grupo del GUI y escala su proyección: los menús de la pantalla táctil pasan a la de arriba. **La mitad de la presentación** (esconder la de abajo) viene después, en el paso 2 ([nota S7-06](../research/s7-06-onescreen.md), opción B). Aquí **no se toca el diseño**: sigue «Large top» (arriba a 2,67×, abajo a 0,67×).
- La mitad del juego estaba **apagada** en nuestro NRO: la biblioteca de código no trae la versión del juego ni las direcciones del puerto, así que el puerto usaba las de USA v1.3.0 y su comprobación de las *vtables* lo apagaba («effects: uEffect's vtable 00e6b990 holds 00affd04 where 00affcb4 was expected (another version of the game)», E127 y Q1 de la sesión 14).
- El parche `0075` hace que el *runner* deduzca la versión del programa que cargó (el *program id* del exheader y el tamaño del texto) y traduzca las direcciones con el mapa propio del puerto. `0076` agrega el crédito de Heavenfall al arranque.

**Lo que se vio en la PC** (G2 hasta el cuadro 2300 a 3×, lavapipe; `artifacts/S7-06b-20261201/`, privado):

- Con la opción: `one screen: on (327 groups placed by 72 rules)` y las líneas `one screen: screens …`. Sin la opción, ninguna. En las dos corridas **ya no** salen «another version of the game» ni «gather everything in one press: off … no function at 005B95B0».
- **«Elegir personaje»:** la lista de partidas pasa a la pantalla de **arriba**, a la izquierda, con la caja de cada partida entera (la primera con el nombre, el sexo, el tiempo y el dinero; las otras dos «Sin datos»). **Abajo quedan el texto de ayuda («Elige los datos del juego que quieres usar») y los botones Aceptar y Atrás**, sobre fondo negro.
- **El título:** abajo queda **negro**; el «PULSA A» de la pantalla de abajo no se ve ahí. En las dos capturas del título (cuadros 800 y 900) **tampoco se ve arriba**. Puede ser que parpadee y las capturas lo hayan perdido: es lo primero que hay que mirar en la consola.
- **La aldea:** la pantalla de abajo (el mapa, los botones) **igual que sin la opción**, píxel por píxel, desde el cuadro 2000. La de arriba es la misma escena; sólo difieren las cosas que se animan (el felino junto al fuego, las llamas, los banderines: ~1 % de los píxeles), porque las pantallas anteriores duran distinto con la opción y la animación queda unos cuadros corrida.
- **Control:** dos corridas sin la opción dan 44 de 44 capturas iguales; sin la opción y con `--game-version none` (las direcciones de antes), también 44 de 44. Con la opción, 18 iguales y 26 distintas, todas explicadas arriba. Es decir: `0075` solo no cambia ningún píxel.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-06b-20261201/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-06b-20261201/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego. Lleva `0075` y `0076`: el registro debe traer, al arrancar, la línea de créditos de Heavenfall y la de la versión.
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 8 a 14. No es una prueba de ritmo, pero así los dos arranques son iguales.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**.

## La sesión (~15 min)

Dos corridas, **cada una con arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**), en este orden: R1 (con la pantalla única) y después R2 (sin ella). Las dos con la **misma ruta**, para que se puedan comparar de memoria.

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío.** Pasale al agente la IP que muestra el cargador | — | 3 min |
| R1 | **Jugá la ruta de abajo** mirando la pantalla de arriba y la de abajo | La línea de **R1**: con `--set 0:single_screen=on` | ~5 min |
| R2 | **Arranque en frío otra vez.** La misma ruta | La línea de **R2**: sin la opción | ~5 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot*. El agente copia los registros y los borra de la SD | — | 2 min |

### La ruta (la misma en R1 y R2)

1. **El título.** Esperá ~10 s sin apretar nada, mirando las dos pantallas. Después **A**.
2. **«Elegir personaje».** Quedate ~10 s. Mové la cruz arriba y abajo (**no toques el panel**). **A** para aceptar la partida.
3. **La aldea.** Esperá a que cargue y quedate ~15 s. Después **abrí el menú de la aldea con +** (Start; `input_map.cpp:17`) y **cerralo**. **No lo abras tocando el panel:** hoy el tacto estira todo el panel a la pantalla de abajo, y en «Large top» un toque en la pantalla chica no cae donde se ve (lo arregla el paso 2). Si + no lo abre, saltá este paso y anotalo.
4. **Un mostrador** (el del gremio, el de las misiones): entrá y abrí la lista de misiones. Mirá las dos pantallas. **B** para salir.
5. **Una tienda** o la cantina, si te queda cerca: abrí el menú, mirá, **B** para salir.
6. Volvé a la aldea, y cerrá el juego (HOME y **Cerrar**).

No hace falta llegar a todo: si un paso no sale, seguí con el siguiente y anotá cuál.

## Por qué una corrida libre y no la G2

La G2 de las sesiones anteriores (`--input <G2>`) pulsa **A** cada 150 cuadros y **no se toca nada**: pasa por el título (cuadro ~1360) y por «Elegir personaje» (~1500) en unos segundos cada uno y cae en la aldea, quieto. Sirve para medir ritmo, no para **mirar** un menú; y no llega a ningún mostrador ni tienda. Aquí lo que importa es lo que **se ve** en cada menú, así que el director juega la ruta con el mando. La línea no lleva `--input`, ni `--input-file`: sólo `--play`.

## Las líneas de `nxlink` (desde `artifacts/S7-06b-20261201/view/send/`)

Las dos sin traza y sin `--gpu-bottom-1x` (el valor por defecto de `0071` ya lo enciende). `--frames 18000` es un tope (la sesión termina antes, cuando la cerrás).

**R1** (pantalla única, con la traza de la opción):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_ONESCREEN_TRACE=1 --set 0:single_screen=on --set 0:bow_aim=off
```

**R2** (sin la opción):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --set 0:bow_aim=off
```

Las dos llevan `--set 0:bow_aim=off`: el director decidió (1 de diciembre) que la ayuda de puntería del arco de 4u-native quede **apagada por defecto** en nuestro NRO. Hasta que un parche cambie ese valor por defecto, se apaga con `--set`. En esta sesión no se entra a una cacería, así que la opción no actúa.

**Por qué `--set` y no `--env MH4U_…`** (corregido el 2 de diciembre, después del primer intento de R1): en Horizon, `--env` (de `0065`) **sólo acepta nombres `MH4N_`**; con `--env MH4U_BOW_AIM=off` el NRO dijo `only variables of the runner are set, and their names start with MH4N_` y salió enseguida. Las opciones del puerto (`MH4U_*`) se fijan con `--set WHEN:KEY=VALUE` de 4u-native (`port/src/schedule.cpp`; el NRO de view lo compila con `MH4N_HAVE_SCHEDULE=1`); `0:` las aplica en el cuadro 0. `single_screen` y `bow_aim` son opciones vivas. Probado en la PC (300 cuadros): el registro dice `set single_screen = on at 0 ms`, `set bow_aim = off at 0 ms` y `one screen: on (327 groups placed by 72 rules)`. En la PC el `docker -e MH4U_SINGLE_SCREEN=1` de `tools/s7_view_pc.sh` sí funciona, porque ahí la variable entra por el entorno del proceso y no por `--env`.

(La línea de la G2 de la sesión 14 es la misma con `--frames 5400 --input <G2>` en lugar de `--frames 18000`.)

## Qué tiene que decir el registro de texto (`nxlink`)

Al arrancar, en las dos corridas:

- `credits: the single-screen mode (MH4U_SINGLE_SCREEN) places the menus where Heavenfall's single-screen mode puts them, by popzol and BlitzWOLF (GPL-3.0, https://github.com/popzol/4u-heavenfall-mod-beta), without Heavenfall's changes to the game` (de `0076`, entre las líneas de créditos);
- `Platform: game version: eur_v110 (the code library has no rc_game_version; the program 0004000000126100 has a text of 0x00CEC784 bytes, as config/versions.json says of eur_v110): 139 of the port's addresses translated with the port's map of eur_v110 (config/shifts)` (de `0075`; **la clave y el *program id* son los del juego del director**). Si sale `game version: not known (…)`, el juego del director no es lo que dice la tabla: el agente mira los números de la línea;
- **ninguna** línea «another version of the game», ni «gather everything in one press: off …»;
- `effects: the game's particle effects drawn (6 classes)`;
- `set bow_aim = off at 0 ms`.

Sólo en **R1**:

- `set single_screen = on at 0 ms`;
- `one screen: on (327 groups placed by 72 rules)`;
- varias líneas `one screen: screens …` (con la traza: una cada vez que cambia la pantalla que está «en vigor»).

En **R2** ninguna línea `one screen`.

## Qué mirar (R1 contra R2)

| Pantalla | R1 (pantalla única) | R2 (sin la opción) | Qué quiere decir |
|---|---|---|---|
| **El título** | Abajo queda **negro**; el «PULSA A» tendría que verse **arriba** | «PULSA A» abajo, arriba el título | En la PC no se vio el aviso arriba (puede parpadear). Si no está en ningún lado, anotalo: el A anda igual |
| **«Elegir personaje»** | La **lista de partidas arriba**, entera, sin recortes ni solapes con el cazador; **abajo** el texto de ayuda y los botones **Aceptar** y **Atrás** | La lista abajo | Lo principal de esta sesión. Los **botones se quedan abajo** en R1: miralos |
| **La aldea** | **El mapa, el botón de menú y los de la aldea, abajo, como en R2** | Igual | La opción no tiene que mover nada de la aldea (el mapa se maneja con el dedo) |
| **El menú de la aldea** | Si se abre arriba, anotá qué se ve y dónde | Abajo | Es lo que 4u-native mueve |
| **Un mostrador de misiones, una tienda, la cantina** | La lista **arriba**, con los botones | Abajo | Lo que más falta ver: la nota de la PC no lo alcanzó |
| **La cacería** | (no hace falta entrar) | — | 4u-native no cambia nada en una cacería |

- **Cómo se maneja:** lo que pasa arriba se maneja con los **botones** (cruz, A, B, L y R); **no toques el panel**: el toque sigue siendo el de la pantalla de abajo entera (320×240 estirados al panel) y arriba no hace nada. Sólo el mapa de la aldea y lo de abajo se tocan.
- **Qué mirar en cada menú de arriba:** que esté **entero** (ninguna caja cortada por el borde), que **no se pise** con el cazador ni con el texto de ayuda, que el cursor **se vea** y se mueva con la cruz, que la ayuda y los botones estén donde dice la tabla, y que el texto se lea (a 2,67×).
- **Si algo está mal**, anotá **en qué pantalla y cuándo** y decile al agente. No hay que juzgar el estilo: es la disposición de Heavenfall, y lo que importa es qué anda.

## Qué confirma

| Qué | Confirma | No confirma |
|---|---|---|
| La línea `game version: eur_v110 …`, sin «another version of the game» | `0075` reconoce el juego del director **en Horizon** (el mismo código que la PC) | — |
| R1 con `one screen: on …` y la lista de partidas **arriba** | La mitad del juego anda en la consola | Que se vea **bien** en todos los menús (eso es lo que mira el director) |
| La aldea igual en R1 y R2 | La opción no toca lo que debe quedarse abajo | El ritmo (no se mide aquí; el paso 2 lo hará con el diseño `single`) |
| Las otras funciones del puerto (efectos, el cierre normal del juego) siguen igual | Que traducir **todas** las direcciones no rompió nada | — |

**Lo que cambia además** (hay que mirarlo, aunque no sea la pregunta): con las direcciones bien puestas, **todo lo del puerto que usa direcciones del juego** pasa a usar las de EUR en las dos corridas: los efectos (la comprobación pasa y los dibuja como siempre), `bow_aim` (sólo actúa con un arco en una cacería, y aquí va apagada con `--set 0:bow_aim=off`), `dlc_flags` (sólo con el DLC instalado; el registro dice «DLC titles: none»). Ninguna opción del puerto cambió de valor por defecto. Si el juego se comporta distinto de R2 en algo que no sea un menú (un cuelgue, un sonido, la aldea), anotalo: es el efecto del parche `0075`, no de la pantalla única.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con las líneas de arranque de cada registro y lo que el director vio.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas en la consola. Los registros se copian a `artifacts/S7-06b-20261201/consola-1/` (privado) y se borran de la SD.

## Resultado (2 de diciembre, E129)

- **El primer intento de R1 salió enseguida**, porque `--env` sólo acepta nombres `MH4N_`. Al salir del menú de homebrew, Atmosphère mostró un error; el informe de `crash_reports/` está pendiente. Las líneas de arriba ya llevan `--set`.
- **R1, R2 y R3** arrancaron con `game version: eur_v110 …` y la línea de créditos. R1 y R3 tenían la pantalla única (`one screen: on (327 groups placed by 72 rules)`); R2 no. R3 se agregó a pedido del director, con la misma línea que R1.
- **Lo que vio el director:** la lista de partidas **arriba** en R1 y R3, y abajo en R2. La lista de misiones, en la pantalla grande.
- **Los parpadeos de R1** (texturas mal un rato y negros de ~0,5 s) los causaron las 244 *pipelines* que faltaban en la caché. R3, con la caché que dejaron R1 y R2, no compiló ninguna y no parpadeó.
- **El costo de la opción**, igual en R1 y R3: «Elegir personaje» a ~50 cuadros/s, contra 60 en R2; la lista de misiones a 25 cuadros/s, con la GPU en ~30,4 ms.
- Ninguna corrida terminó con error; las tres se cerraron con HOME.
