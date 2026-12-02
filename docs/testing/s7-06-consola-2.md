# S7-06, sesión de consola 2: la pantalla única, paso 2 (la de abajo escondida, el tacto por la disposición, el arco apagado)

Estado: **hecha** el 2 de diciembre, con A y B; C quedó en suspenso (E131, resultado al final). Antes: **por hacer** (guía revisada el 2 de diciembre: el revisor repitió en la PC las pruebas de unidad de `0077`–`0080` y la corrida con `--layout single`, que dice «left out while it is hidden», contra la de `large`, que no lo dice; y comprobó que `--layout` es una opción de `horizon_display`, válida en Horizon). Nada de esto se probó en la consola; lo que se vio en la PC está abajo.

Tres preguntas, una por corrida. Cada corrida con **arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**):

- **A. Disposición por defecto («Large top»), sin pantalla única.** ¿Un toque en la pantalla chica (la de abajo, a la derecha) **cae donde se ve**, en la aldea? ¿Un toque en la pantalla grande **no hace nada**? ¿El arco queda con la ayuda de puntería **apagada** sin pasar nada en la línea? (parches `0080` y `0077`)
- **B. `--layout single` + `--set 0:single_screen=on`.** ¿Los menús se ven **arriba**, la de abajo ya **no existe** (ni se dibuja), y se puede jugar el título, «Elegir personaje», la lista de misiones y la cantina con **los botones** (A para aceptar, B para volver)? ¿Cuánto cuesta la lista de misiones, **comparada con los ~30 ms de GPU de E129**? (parches `0079` y `0080`, y el paso 1: `0075`)
- **C. (OPCIONAL, lo decide el director)** **El discriminante de la salida temprana.** Un `--env MH4U_X=1` que el NRO rechaza a propósito, y salir de hbmenu, **dos veces**: C1 con el NRO **de la sesión 1** (sin `0078`) y C2 con el nuevo. Sólo si C1 reproduce el error de Atmosphère y C2 no, la causa es lo que arregla `0078`. (parche `0078`)

## Qué cambió desde la sesión 1

| Parche | Qué cambia en la consola | Se nota en |
|---|---|---|
| `0077` | `bow_aim` **apagada por defecto**: ya no hace falta `--set 0:bow_aim=off` (se puede encender con `--set 0:bow_aim=on`) | el registro, al arrancar |
| `0078` | las salidas tempranas (poca memoria, un `--env` rechazado, un `--fresh-user` que falla, sin argumentos) cierran el servicio de *sockets* como la salida normal | la corrida C |
| `0079` | con `--layout single` el *renderer* deja de dibujar la pantalla de abajo (nadie la ve) | el registro y el costo de la lista de misiones |
| `0080` | el toque pasa por la disposición: sólo el rectángulo de la pantalla de abajo toca; en `single` no hay toque | la corrida A |

**Lo que se vio en la PC** (G2 hasta el cuadro 2300 a 3×, lavapipe, la base de usuario de S7-05; `artifacts/S7-06c-20261202/pc/`, privado):

- La disposición por defecto (`large`): `bow auto-aim: off (…)`, **ninguna** línea de «touch screen is hidden», y la pantalla de abajo a 1× como en `0071`.
- `--layout single --set 0:single_screen=on`: `one screen: on (327 groups placed by 72 rules)`, las dos líneas de la pantalla táctil oculta (abajo), 22 capturas de la pantalla de arriba y **ninguna** de la de abajo; el 1× de la pantalla táctil **no** se crea, aunque se pida `--gpu-bottom-1x on` (la regla de la pantalla oculta gana).
- Los dos números del tacto de la tabla de abajo (el rectángulo de `large`) salen de `screen_layout::Compute`, la función del presentador, en 1280×720.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-06c-20261202/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-06c-20261202/view/SHA256SUMS`). Es privado, porque lleva código generado a partir del juego. Lleva `0075` a `0080`.
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego (`switch/mh4g/native/playbase`, `…/game`, `…/g1/observable.txt`, `…/cache`). `user-h` lo rehace `--fresh-user` en cada corrida.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 8 a 14 y la 1. La lista de misiones se compara con E129, que midió así.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**. *Hotspot* encendido durante la sesión y apagado después.

## La sesión (~35 min, la C aparte)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío.** Pasale al agente la IP que muestra el cargador | — | 3 min |
| A | **Jugá la ruta A** | La línea de **A** | ~8 min |
| B | **Arranque en frío otra vez.** La ruta B | La línea de **B** | ~15 min |
| C1 | (Opcional) **Arranque en frío.** Sin ruta: la corrida sale sola. Salí de hbmenu (HOME o **+**). Si Atmosphère muestra un error, anotá el código y reiniciá la consola | La línea de **C**, con el NRO **de la sesión 1** | ~3 min (+ reinicio) |
| C2 | (Sólo si C1 dio el error) **Arranque en frío.** Lo mismo | La línea de **C**, con el NRO **nuevo** | ~3 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot*. El agente copia los registros y los borra de la SD | — | 2 min |

## Las líneas de `nxlink` (desde `artifacts/S7-06c-20261202/view/send/`)

Ninguna lleva `--set 0:bow_aim=off` (ya es el valor por defecto), ni `--gpu-bottom-1x` (el valor por defecto de `0071` lo decide solo), ni `--env MH4U_…` (**el `--env` de `0065` sólo acepta nombres `MH4N_`**; las opciones del puerto van con `--set WHEN:KEY=VALUE`, que el NRO de `view` trae compilado). `--frames 18000` es un tope: la sesión termina cuando la cerrás.

**A** (la disposición por defecto, sin pantalla única):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60
```

**B** (una sola pantalla: `--layout single` y la opción del puerto):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --layout single --set 0:single_screen=on
```

**C** (opcional; el rechazo es a propósito: `MH4U_X` no empieza con `MH4N_`). C1 se manda desde `artifacts/S7-06b-20261201/view/send/` (el NRO de la sesión 1, `5d1591dd…`) y C2 desde `artifacts/S7-06c-20261202/view/send/`:

```
--env MH4U_X=1
```

## Las rutas

### Ruta A (la de la sesión 1, más el tacto)

1. **El título** ~10 s y **A**. **«Elegir personaje»**: **A** para aceptar la partida (sin tocar el panel todavía).
2. **La aldea**: esperá a que cargue, ~15 s quieto. La pantalla chica de la derecha es la de abajo (el mapa, los botones): en el panel ocupa **x 1066 a 1278, y 280 a 439** (213×160 píxeles de los 1280×720).
3. **El tacto, lo principal de esta corrida.** Con el dedo, **sobre la pantalla chica**:
   - tocá **el botón de menú de la aldea** (el que se ve ahí) y fijate que **se abre el menú** y no otra cosa; cerralo con **B**;
   - tocá **un punto del mapa** y mirá si el juego reacciona **ahí**, no en otro lado;
   - arrastrá el dedo desde dentro de la pantalla chica hacia **afuera** (a la pantalla grande) y soltá: el toque se tiene que quedar **pegado al borde**, sin saltar.
4. **Tocá la pantalla grande** (la de arriba) en tres lugares: **no tiene que pasar nada**. Y empezá un toque en la grande y arrastralo **hacia adentro** de la chica: tampoco tiene que contar.
5. Anotá si algún toque cae **desplazado** (en la sesión 1 caía en otro lado) y por cuánto, a ojo.
6. Cerrá el juego (HOME y **Cerrar**).

### Ruta B (una sola pantalla)

1. **El título.** Mirá que **la pantalla de abajo no existe** (la de arriba ocupa el medio del panel, con franjas negras a los lados). El «PULSA A» tendría que verse **arriba**: en la PC no se vio en las capturas, así que mirá con atención y anotalo. **A**.
2. **«Elegir personaje».** ~10 s: la lista **arriba**, entera. El texto de ayuda y los botones **Aceptar** y **Atrás** estaban abajo en la sesión 1 y ahora **no hay abajo**: anotá si aparecen arriba o no. Cruz arriba y abajo; **A** para aceptar. **No toques el panel**: en `single` el toque no hace nada.
3. **La aldea.** ~15 s. **El mapa y los botones de la aldea estaban abajo: ahora no se ven** (es lo esperado de `single`). Abrí el menú de la aldea con **+** y cerralo con **B**.
4. **Un mostrador de misiones:** abrí la lista de misiones y **quedate ~20 s mirándola** (es lo que se mide). **B** para salir.
5. **La cantina:** entrá, mirá el menú ~10 s, **B** para salir.
6. Cerrá el juego (HOME y **Cerrar**).

Si un paso no sale, seguí con el siguiente y anotá cuál.

### Ruta C (opcional)

Sin ruta: el NRO rechaza el argumento y sale. **Esperá a que `nxlink` termine** (el registro corto de abajo) y **salí de hbmenu** (HOME). Lo que se mira: si **Atmosphère muestra un error** (en la sesión 1 lo mostró después de un `--env MH4U_…` rechazado, una sola vez). Si lo muestra, anotá el código y reiniciá; al final, copiá los informes nuevos de `atmosphere/crash_reports/` (el nombre de fichero lleva la fecha).

- **C1 da el error y C2 no:** la causa era la salida temprana sin `socketExit()`, y `0078` la arregla.
- **C1 no da el error:** el error de la sesión 1 no se reproduce así; C2 no prueba nada y no hace falta. Queda el informe de la sesión 1.
- **C1 y C2 dan el error:** la causa es otra; el agente mira los dos informes.

Antes de decidir si se hace C, el agente mira el informe de la sesión 1 si el director ya lo copió: puede bastar.

## Qué tiene que decir el registro de texto (`nxlink`)

(Cada línea lleva delante la categoría del registro, `[Info] Core.ARM11: hooks: …`, `[Info] NativeGpu: …`; se copió de la PC.)

**Al arrancar, en A y en B:**

- `credits: the single-screen mode (MH4U_SINGLE_SCREEN) places the menus where Heavenfall's single-screen mode puts them, by popzol and BlitzWOLF (GPL-3.0, https://github.com/popzol/4u-heavenfall-mod-beta), without Heavenfall's changes to the game` (de `0076`);
- `Platform: game version: eur_v110 (the code library has no rc_game_version; …)` (de `0075`);
- **`hooks: bow auto-aim: off (bow_aim = on in mh4u.ini, or --set 0:bow_aim=on, turns it on)`** (de `0077`). **No** tiene que salir `set bow_aim = off at 0 ms`: la línea ya no lo pide;
- `effects: the game's particle effects drawn (6 classes)`;
- ninguna línea «another version of the game».

**Sólo en A** (disposición `large`):

- `NativeGpu: gpu bottom 1x: on (the default on Horizon: the bottom screen is shown at 0.67x)` (de `0071`; el texto sale de la función de su prueba, no de una corrida de la PC);
- `touch: the layout puts the bottom screen at x 1066..1278, y 280..439 of the panel` (de `0080`; **línea nueva de la consola**: los números son el rectángulo de arriba), una vez, al primer cuadro. **Corregido después de la sesión (E131):** antes sale una vez `touch: no display layout, the whole panel is the bottom screen`, porque el tacto lee la ranura antes de que se componga el primer cuadro; **no es un fallo**. Es un fallo sólo si la línea `the layout puts …` no llega nunca;
- **ninguna** línea `one screen`, **ninguna** «the touch screen is hidden».

**Sólo en B** (`--layout single` y `single_screen`):

- `HorizonDisplay: presenter: swapchain 1280x720, present mode …; layout single`;
- `Platform: set single_screen = on at 0 ms`;
- `Frontend: one screen: on (327 groups placed by 72 rules)`;
- `NativeGpu: gpu bottom 1x: off (the default: the bottom screen is not shown by this layout; its draws are left out already)` (de `0071`; sin `--gpu-bottom-1x` explícito);
- **`NativeGpu: the touch screen is hidden (its draws are still made)`** y, enseguida, **`NativeGpu: the touch screen's draws into 180d4800 are left out while it is hidden`** (de `0079`). **La primera dice «still made» aunque no sea así**: por el orden de las líneas, el presentador avisa antes de que el *renderer* lea `MH4N_TOUCH_SKIP` (encendido por defecto); lo que vale es la segunda. El número `180d4800` es la dirección del framebuffer del juego: si es otro, vale igual;
- `touch: the layout hides the bottom screen: no touch` (de `0080`);
- **ninguna** línea `go to its own 1x image`;
- cada tanto, las líneas `view: t=…` de la estadística (cuadros del juego por segundo y **`GPU … ms/frame`**) y, por `MH4N_GPU_COUNTERS=60`, los contadores del *renderer*.

**Sólo en C:**

- el arranque (créditos, `mh4n-switch: S6-09 entry; nxlink stdio connected`, la línea de memoria y la del tipo de aplicación);
- `mh4n-switch: --env 'MH4U_X=1': only variables of the runner are set, and their names start with MH4N_`;
- **nada más**: el rechazo sale antes de las líneas `args:` y `EXIT status=`.

## Qué mirar

| Pantalla | A (`large`) | B (`single` + pantalla única) | Qué quiere decir |
|---|---|---|---|
| **El tacto en la aldea** | Un toque en la chica **cae donde se ve** (menú, mapa); en la grande no hace nada | No hay toque | `0080`. **Lo principal de A** |
| **La pantalla de abajo** | Chica, a la derecha, como siempre | **No existe**: la de arriba ocupa el medio | `--layout single` |
| **El título** | «PULSA A» abajo | «PULSA A» arriba (si no está, anotalo) | Pasó en la PC: no se vio en las capturas |
| **«Elegir personaje»** | La lista abajo | La lista **arriba**, entera; ayuda y botones: ¿arriba o no hay? | A y B del juego para aceptar y volver |
| **La lista de misiones** | La de siempre (abajo) | **Arriba, entera** | Lo que se mide |
| **La cantina** | Abajo | Arriba | Lo que 4u-native mueve |
| **El tiempo de la lista de misiones** | — | **cuadros/s y GPU ms/frame** de `view: t=…` | Contra E129: **25 cuadros/s y ~30,4 ms**, con la pantalla de abajo dibujándose |

- **Cómo se maneja en B:** sólo con los **botones** (cruz, A, B, L, R, +). El panel no hace nada en `single`; si hace algo, anotalo: es un fallo.
- **El costo (B):** si la lista de misiones **mejora** (menos de ~30 ms de GPU, más de 25 cuadros/s) es lo que se esperaba de dejar de dibujar la pantalla de abajo; si **queda igual**, el costo no estaba en esos dibujos y hay que mirar otra cosa. Anotá los números de 3 o 4 líneas `view: t=…` seguidas.
- **Si algo está mal**, anotá **en qué pantalla y cuándo** y decile al agente. No hay que juzgar el estilo: es la disposición de Heavenfall.

## Qué confirma

| Qué | Confirma | No confirma |
|---|---|---|
| En A, el toque en la chica cae donde se ve; en la grande no hace nada; la línea `touch: the layout puts the bottom screen at x 1066..1278 …` | `0080` en Horizon | Los bordes de píxel de un rectángulo de 213×160 (±1 píxel) |
| En A, `bow auto-aim: off (…)` sin ningún `--set` | `0077` en Horizon | Un tiro de arco (no se entra a una cacería) |
| En B, las dos líneas de la pantalla táctil oculta, ninguna del 1×, y la lista de misiones con menos GPU | `0079`: el *renderer* deja fuera lo que nadie ve | El ritmo de otras escenas (aldea, cacería) |
| En B, los menús arriba y manejables con A y B | La pantalla única en Horizon, paso 2 | Que todos los menús se vean bien |
| C1 con el error de Atmosphère y C2 **sin** él | `0078` arregla la causa de lo de la sesión 1 | Que no haya otro camino al mismo error |
| C1 sin el error | Nada: el error no se reproduce así | La causa (queda el informe de `crash_reports/`) |

**Lo que cambia además** (hay que mirarlo, aunque no sea la pregunta): `bow_aim` apagada es **el valor por defecto de este NRO**, así que un jugador que la quiera la enciende con `--set 0:bow_aim=on`. En una cacería con arco, sin la ayuda, el tiro **sale donde apuntás**.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con las líneas de arranque de cada registro y lo que el director vio.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas en la consola. Los registros se copian a `artifacts/S7-06c-20261202/consola-2/` (privado) y se borran de la SD.

## Resultado (2 de diciembre, E131)

- **A** (`large`, 155 s): al arrancar, `bow auto-aim: off (…)` sin ningún `--set`, y `touch: the layout puts the bottom screen at x 1066..1278, y 280..439 of the panel`. Antes salió una vez `touch: no display layout …`, que no es un fallo (ver arriba). **El director:** «la pantalla grande no hizo nada, y la chica respondió normal como debía». Sin errores; Atmosphère no falló al cerrar.
- **B** (`single` + pantalla única, 242 s; el primer envío falló con `Connection … failed` porque el cargador todavía no esperaba, y el segundo entró): `layout single`, `set single_screen = on`, `one screen: on (327 groups placed by 72 rules)`, `touch: the layout hides the bottom screen: no touch`, `gpu bottom 1x: off (…)` y `the touch screen's draws into 180d4800 are left out while it is hidden`. **El director:** la corrida salió bien; en el título no aparece el «PULSA A», sólo la portada; en «Elegir personaje» aparece la lista de partidas, pero no la ayuda ni el «B para volver», que estaban en la pantalla de abajo; volver con B se entiende solo.
- **El ritmo de B**, con las líneas `view:` y los contadores (`MH4N_GPU_COUNTERS=60`), contra R3 de la sesión 1 (la misma opción, con la de abajo dibujada):
  - **la aldea:** 31 cuadros/s en las dos. GPU ~16,9 ms contra ~18; `render_cpu` ~24 contra ~29. Los dibujos que pasan por el *geometry shader* en CPU bajan de ~350 a **~39 por cuadro**, y su CPU de ~3,7 a **~0,6 ms por cuadro**: son los de la pantalla de abajo, que ya no se dibuja;
  - **la lista de misiones** (el tramo con su firma, t=126–137): **25 cuadros/s y GPU 29,6 ms**, contra 24,5 y 30,5. ~576 dibujos por la CPU por cuadro, ~7 ms de CPU. Esconder la de abajo casi no la cambia;
  - **«Elegir personaje»** (t=74–91): ~50 cuadros/s, GPU ~15,2 ms, `render_cpu` ~10,9; en R3, ~50, ~15,6 y ~12,5.
- **C** no se hizo: queda en suspenso hasta ver el informe de `crash_reports/` de la sesión 1.
