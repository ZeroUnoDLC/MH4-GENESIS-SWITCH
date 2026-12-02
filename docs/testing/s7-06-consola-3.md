# S7-06, sesión de consola 3: la pantalla ancha (paso 2b)

Estado: **hecha** (2 de diciembre, W1 y W2; [E133](../EXPERIMENTOS.md)). El resultado está al final. Guía revisada el 2 de diciembre: el revisor repitió las pruebas de unidad de `0081` y `0082` y miró las capturas de la PC con y sin la opción.

Una pregunta principal: **con `--layout single`, la pantalla única y la pantalla ancha de 4u-native (`widescreen = 16:9`, `wide_render = 1`), ¿la de arriba llena el panel sin deformarse, y cuánto cuesta?** De dónde sale:

- El director pidió (2 de diciembre) que la pantalla de arriba ocupe todo el ancho de la consola **sin estirar la imagen**. 4u-native ya lo trae, y es lo que propone por defecto en su plantilla de opciones. Abre el campo de visión de la cámara (Hor+) y **dibuja la de arriba más ancha**: 424×240, o sea 1272×720 a 3×. La opción `hud_edges` (encendida por defecto) lleva a los bordes los costados del HUD de caza (la vida, la estamina, el grupo y la selección de objetos). 4u-native marca `wide_render` como **experimental**.
- **`0081`:** el juego avisa un ancho de 427, pero la imagen mide 424. El diseño ahora usa el ancho **real** de la imagen; con 427 quedaba estirada un 0,6 %.
- **`0082`:** `widescreen` y `wide_render` se leen **una sola vez**, al instalar los *hooks*, desde `mh4u.ini` o desde las variables `MH4U_WIDESCREEN` y `MH4U_WIDE_RENDER`. No son opciones vivas, así que **`--set` no las acepta**, y editar `mh4u.ini` sería un cambio en la SD. Por eso el `--env` de Horizon ahora acepta **también** nombres `MH4U_`, con las mismas reglas que tenía para `MH4N_`.

**Ojo:** `--env MH4U_…` vale **sólo desde este NRO** (`0082`). Los NRO anteriores lo rechazan y salen enseguida, como en el primer intento de la [sesión 1](s7-06-consola-1.md). Para forzar a propósito una salida temprana con este NRO (la corrida C de la [sesión 2](s7-06-consola-2.md)), ahora hay que usar un nombre que no empiece con ninguno de los dos prefijos, por ejemplo `--env FOO=1`.

**Lo que se vio en la PC** (G2 hasta el cuadro 2300 a 3×, lavapipe, `--layout single --set 0:single_screen=on`; `artifacts/S7-06d-20261202/pc/`, privado):

- **Sin la opción** (`w0-base`): la de arriba mide 1200×720, con franjas negras de 40 píxeles a cada lado del panel.
- **Con la opción** (`w2-wide`): la de arriba mide **1272×720**, con 4 píxeles a cada lado del panel.
  - **En la aldea se ve más escenario a los costados, y el cazador tiene el mismo tamaño y la misma forma**: no se estira.
  - **El título y «Elegir personaje»** son imágenes 2D de 400 de ancho. Quedan **centradas, con franjas negras de ~36 píxeles a los lados dentro de la imagen**, sin estirar. La lista de partidas queda en su lugar, corrida unos 36 píxeles a la derecha junto con todo lo demás.
- **G1** no se mueve: svc `083bb72d`, ipc `221f8e01`, state `3263684a`.
- **El costo en la PC** (lavapipe; sólo orientativo): la mediana de la GPU pasa de 29,01 a 31,34 ms por cuadro.

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-06d-20261202/view/send/dekopon-game.nro` (SHA-256 completo en `artifacts/S7-06d-20261202/view/SHA256SUMS`; empieza por `2967b8e5…`). Es privado, porque lleva código generado a partir del juego. Lleva `0075` a `0082`.
- **En la SD**, lo de siempre.
- **La GPU a 460,8 MHz con sys-clk**, como en las sesiones 1 y 2: el costo se compara con la corrida B de la sesión 2.
- **Sin `--shots`** y **sin `MH4N_PACING_TRACE`**. *Hotspot* encendido durante la sesión y apagado después.

## La sesión (~15 min; la W2 aparte)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP que muestra el cargador | — | 3 min |
| W1 | **La ruta W1** | La línea de **W1** | ~8 min |
| W2 | (Opcional) **Arranque en frío.** Una cacería corta | La línea de **W1** otra vez | ~10 min |
| Fin | Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 2 min |

## La línea de `nxlink` (desde `artifacts/S7-06d-20261202/view/send/`)

**W1** (y W2: la misma):

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 18000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4U_WIDESCREEN=16:9 --env MH4U_WIDE_RENDER=1 --layout single --set 0:single_screen=on
```

`hud_edges` no se pasa porque ya está encendida por defecto. `bow_aim` arranca apagada (`0077`).

## La ruta W1 (la de la corrida B de la sesión 2)

1. **El título** ~10 s y **A**. Mirá que la imagen **no esté estirada**: el logo tiene que verse igual que siempre, con franjas negras finas a los costados.
2. **«Elegir personaje»** ~10 s: la lista arriba. Mirá **el cazador**: la misma figura de siempre, ni más ancho ni más gordo. **A**.
3. **La aldea** ~15 s quieto. Lo principal: **la imagen llena el panel de punta a punta**, se ve **más escenario a los costados**, y **lo redondo sigue redondo** (el cazador, los faroles, el globo). Abrí el menú con **+** y cerralo con **B**.
4. **La lista de misiones** del mostrador: **quedate ~20 s** (se mide). **B**.
5. **La cantina:** un menú ~10 s, **B**.
6. Cerrá el juego (HOME y **Cerrar**).

## La ruta W2 (opcional: el HUD de caza)

Una misión corta, la más rápida que tengas. Al entrar, mirá **el HUD**: la vida, la estamina y el grupo tienen que estar **pegados a los bordes** de la imagen ancha, y la selección de objetos también. Nada cortado. Cerrá el juego cuando quieras (HOME y **Cerrar**). Si no hay tacto (en `single` no lo hay), los objetos se eligen con los botones.

## Qué tiene que decir el registro de texto (`nxlink`)

Copiado de la PC (`w2-wide`), salvo lo que se indica:

- `mh4n-switch: env MH4U_WIDESCREEN=16:9` y `mh4n-switch: env MH4U_WIDE_RENDER=1` (**sólo del código fuente**: la PC no pasa por `--env`; la forma es la de `mh4n-switch: env MH4N_GPU_COUNTERS=60`, que sí sale en la consola). **Si en lugar de eso sale `only variables of the runner …` y el NRO termina, no es este NRO**: mirá el SHA;
- `HorizonDisplay: presenter: swapchain 1280x720, …; layout single`;
- `hooks: widescreen: top screen rendered 424x240 (experimental)`;
- `hooks: screen layouts show the top screen at that aspect ratio`;
- `hooks: widescreen: 3 of the code's top-screen sizes set to 424`;
- `hooks: widescreen: the hunting HUD's sides moved 12 pixels out to the edges`;
- `hooks: bow auto-aim: off (bow_aim = on in mh4u.ini, or --set 0:bow_aim=on, turns it on)`;
- `Frontend: wide render: scene target 424x240` y `Frontend: wide render: top screen transferred from row 88 of 512`;
- `HorizonDisplay: layout: the top picture is 424 wide (the platform says 427): the layout shows it at its own width` (de `0081`);
- `Frontend: one screen: on (327 groups placed by 72 rules)`;
- `NativeGpu: the touch screen's draws into 180da800 are left out while it is hidden` (con la pantalla ancha, la dirección cambió de `180d4800` a `180da800`: si es otra, vale igual).

**Si no salen las líneas `widescreen:`**, la variable no llegó a los *hooks* antes de que se instalaran: anotalo, es un fallo de `0082`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **La aldea** | Llena el panel; más escenario a los costados; nada estirado | La corrida B de la sesión 2: 1200 de ancho, con franjas de 40 píxeles |
| **Título y «Elegir personaje»** | La imagen 2D centrada, con franjas negras finas adentro; nada estirado | Igual que antes, pero un poco más ancho |
| **Los menús de la pantalla única** | Donde estaban, corridos ~36 píxeles con el resto | La sesión 2 |
| **El ritmo de la aldea** | Cerca de **31 cuadros/s, GPU ~16,9 ms** (B de la sesión 2). Más escenario: algo más de GPU | `view: t=…` y los contadores |
| **El ritmo de la lista de misiones** | Cerca de **25 cuadros/s, GPU 29,6 ms** (B de la sesión 2) | Ídem |
| **W2, el HUD de caza** | Los costados en los bordes, nada cortado | — |

## Qué confirma

| Qué | Confirma | No confirma |
|---|---|---|
| Las líneas `env MH4U_…` y `widescreen:` | `0082` en Horizon: la variable llega a los *hooks* | — |
| La línea de `0081` y la imagen sin estirar | `0081`: el diseño usa el ancho real | Los bordes al píxel |
| La aldea a ~31 cuadros/s | El costo es aceptable en la aldea | Una cacería (salvo W2) |
| W2 con el HUD en los bordes | `hud_edges` en Horizon | Todas las armas y todos los HUD |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con las líneas de arranque y lo que el director vio. La pantalla ancha queda **apagada por defecto** hasta que el director la acepte.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. No se sacan capturas en la consola. Los registros se copian a `artifacts/S7-06d-20261202/consola-3/` (privado).

## Resultado (E133)

- **Las líneas de arranque salieron todas, en W1 y en W2,** empezando por `env MH4U_WIDESCREEN=16:9`. `0082` y `0081` quedan confirmados en Horizon.
- **El director:**
  - la imagen llena el panel sin deformarse, y el título y «Elegir personaje» quedan centrados;
  - en la cacería, el HUD queda en los bordes, sin cortes;
  - los parpadeos aparecen sólo la primera vez que se entra a una zona (la caché fría).
- **El ritmo contra B de la sesión 2:**
  - la aldea, 31,5 cuadros/s con GPU 18,2 ms, contra 31,1 y 16,9;
  - la lista de misiones, 24,3 cuadros/s con GPU 30,9 ms, contra 24,9 y 29,7.
- **W2, la cacería:** 36,5 cuadros/s de mediana y GPU 19,1 ms, sin referencia sin la opción.
- **Corrección:** los «729 builds» de los primeros 20 s no eran una caché fría. Son la lista guardada, que se compila al arrancar.
- **Queda abierta una línea fina arriba de la imagen,** que ya estaba sin la pantalla ancha. La primera fila del 3DS muestra el color del borde de abajo, y ya sale así en la captura del *renderer*.
