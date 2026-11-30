# S7-04: la sesión única de consola. G1 y S6-11 con la base mh4n, y la primera imagen

Estado: **ejecutado en la consola el 29 de noviembre de 2026 (E95–E98); los resultados están [al final](#resultados-29-de-noviembre).** Los NRO que corrieron al final llevan los arreglos de la sesión (`0036`, `0056`–`0058`). Este documento es el guion de la sesión de consola de la tarea S7-04 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) (etapa 2, opción N2): lo mismo que las sesiones de [S6-09](s6-09-g1-consola.md) y [S6-11](s6-11-audio-entrada.md), ahora sobre el `mh4n/` de 4u-native (khorne-hub), **más la primera imagen**: el *renderer* de 4u-native dibuja el juego y lo muestra en el panel de la Switch por el `swapchain/` y el `present/` de `native` sobre una superficie de VI con NXVK (nada de OpenGL). Parches `0050`–`0055` de [`runtime/switch_native/patches-mh4n`](../../runtime/switch_native/patches-mh4n/README.md); la receta, en [native-switch-build-mh4n](../platform/native-switch-build-mh4n.md).

Los créditos de la sección 7 salen en las primeras líneas de cada NRO (khorne-hub y su página oficial; «MH4 Genesis (modified)»). No los toques.

## Qué se prueba, en tres bloques

1. **G1 determinista, sin imagen, con la base mh4n** (NRO `g1`). Control: tienen que salir los mismos hashes que en la PC y que en la sesión de S6-09 (E92). Si salen, lo nuevo de la base no rompió el camino determinista en la consola.
2. **S6-11 con la base mh4n** (NRO `g1rt`, `--play`): (a) la música del título ~100 s sin cortes y (b) cada botón, las palancas y la pantalla táctil. Los mismos pasos de S6-11, con letras nuevas de carpeta de usuario.
3. **La primera imagen** (NRO `view`): el juego, en tiempo real, con el *renderer* y la presentación, con el audio y la entrada de `--play`. Lo que tenés que ver en el panel: primero negro, después las pantallas de arranque y la de carga (marco dorado, un emblema), y a los ~1700 cuadros **el título** (el logo «Monster Hunter 4 Ultimate», fondo azul turquesa) en la pantalla grande; la de abajo, chica, con el «PRESS A». Y las capturas que quedan en la SD aunque el panel falle.

## Los NRO

Todos son privados (llevan el código del juego): quedan en `artifacts/S7-02-20261129/` y en tu SD, no en Git. El nombre que se manda es siempre `dekopon-game.nro` (así pisa el anterior). 0 avisos de compilación en los tres.

| NRO (carpeta de `artifacts/S7-02-20261129/`) | Qué lleva | Tamaño | SHA-256 |
|---|---|---|---|
| `g1/send/dekopon-game.nro` | el juego, determinista, sin imagen: **el control** | 121 673 925 B | `e7ebf890baa1ec98ee99edd4972bb16909d49b1c040d3795e5dd971024ee5df4` |
| `g1rt/send/dekopon-game.nro` | el juego, tiempo real, sin imagen, con `--play`: **audio y entrada** | 121 227 461 B | `a662f9b35f3e8eeeaaff5dae80fb357de36a6e38db1ecfba823ebb5a3159fd5b` |
| `view/send/dekopon-game.nro` | el juego, tiempo real, **con el *renderer*, NXVK y la presentación**: la primera imagen | 140 306 629 B | `f79136ab0edf452ae7fab568b562feab1b25c862b51be2cd01ac7d7ff58d2ee2` |

(Los mismos hashes están en `SHA256SUMS` de la carpeta y de cada subcarpeta.)

**Los que corrieron al final**, en `artifacts/S7-04-20261129/`:
- `g1rt/send/dekopon-game.nro` es `fbc06705…`, con `0036`;
- `view/send/dekopon-game.nro` es `9637cffb…`, con `0036` y `0056`–`0058`;
- `g1` es el de S7-02, `e7ebf890…`. Su camino determinista no pasa por ninguno de los arreglos.

## Antes de la sesión

Nada nuevo en la SD: la carpeta del juego, `userbase/` y `g1/G1.txt` son las de S6-09 y S6-11. La carpeta de usuario la crea el NRO copiando `userbase/` (`--fresh-user`). Por pedido del director, para no acumular archivos en la SD, todas las corridas usan **una sola carpeta, `user-h`**: `--fresh-user` la borra y la vuelve a copiar, y en la consola eso tarda ~150 ms (E95). Las de S6-09 y S6-11 (`user-a` a `user-g`) y la `user-i` de un intento de hoy quedan en la SD, con ~35 KB cada una; se pueden borrar por MTP.

Los NRO crean solos, con `mkdir`, `sdmc:/switch/mh4g/native/cache/` (la caché de *pipelines* y de SPIR-V, que **se queda** entre corridas: es lo que hace que la segunda vez sea rápida) y `sdmc:/switch/mh4g/native/shots/` (las capturas). Las capturas van todas a `shots/view/`, con el mismo intervalo (`f500`), así que cada corrida pisa a la anterior. Hay espacio de sobra: las capturas pesan ~0,5 MB cada par; la caché, unos pocos MB.

Volumen de la consola a mitad (el audio sale por los parlantes en portátil). **Portátil**, siempre: el panel es de 1280×720.

## La sesión, en orden

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | Encendé el *hotspot* de la PC y conectá la Switch **en portátil**, con el reposo en «Nunca». **Si hbmenu quedó suspendido de otra sesión, cerralo primero:** HOME, **X** sobre el ícono, **Cerrar**. Mantener **R** sobre un software suspendido sólo lo reanuda, y el NRO recibe el *heap* sucio de los anteriores (E95). hbmenu **en modo aplicación**: mantené **R** al abrir un juego desde HOME (el Álbum abre el modo *applet*, que no alcanza). **Y** (netloader). Avisale al agente | — | 3 min |
| 1 | **G1 determinista ×1 en frío** (el control). No toques nada | la línea **(1)** | ~4 min |
| 2 | **Audio.** Cerrá el juego desde HOME, abrí hbmenu con **R**, **Y**. No toques nada: escuchá cortes, chasquidos, tartamudeo, velocidad rara, o que no suene nada | la línea **(2a)** | ~3 min |
| 3 | **Entrada.** Cerrar, **R**, **Y**. Cuando lleguen líneas `INPUT`, apretá lo de la lista de S6-11 (un botón por vez, medio segundo cada uno), y el combo de salida al final ([la lista](s6-11-audio-entrada.md#qué-apretar-en-la-prueba-b-en-este-orden)) | la línea **(2b)** | ~4 min |
| 4 | **La primera imagen, caché fría.** Cerrar, **R**, **Y**. **Mirá el panel**; no toques nada hasta que se vea el título. Es la corrida lenta: cada *shader* nuevo se compila en el momento | la línea **(3a)** | ver abajo |
| 5 | **La imagen otra vez, caché tibia.** Cerrar, **R**, **Y**. Mismo juego, con la caché de la corrida anterior | la línea **(3b)** | ~4 min |
| 6 | (Opcional, sólo si el paso 5 anduvo) **el *renderer* en su propio hilo.** Cerrar, **R**, **Y** | la línea **(3c)** | ~4 min |
| 7 | **Apagá el *hotspot*** (corta la VPN). Si el agente lo pide, sacá la SD y copiá `switch/mh4g/native/shots/` y `switch/mh4g/native/logs/view.txt` a la PC (lector de tarjetas) | — | 3 min |

Si algo se cuelga: mantené HOME, cerrá el software y seguí desde ese paso. Si el paso 4 deja el panel negro o congelado, **no mantengas apretado nada**: el agente lee el `nxlink` y te dice si esperar o cerrar. Para terminar una corrida de la imagen sin HOME: **ZL + ZR + L + R + + + −** a la vez (termina bien y se imprime el informe).

"En frío" quiere decir lo de siempre: cerrar el juego desde HOME y volver a abrir hbmenu con **R** antes de cada corrida, para que la memoria arranque limpia. Un NRO nuevo hace falta sólo cuando cambia de variante: el agente manda `g1` en el paso 1, `g1rt` en los 2 y 3, y `view` del 4 en adelante.

### Las líneas de `nxlink` (el agente, desde la carpeta de cada NRO, en segundo plano y sin *timeout*)

**(1) G1 determinista** (NRO de `g1/send/`; la línea de S6-11 (c), `user-h`, sin `--play`). Tiene que dar los hashes de E92:

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 1700 --input-file switch/mh4g/native/g1/G1.txt --trace-svc switch/mh4g/native/logs/svc.txt --trace-ipc switch/mh4g/native/logs/ipc.txt --trace-ipc-full --state-trace switch/mh4g/native/logs/state.txt --observable switch/mh4g/native/g1/observable.txt --perf-log switch/mh4g/native/logs/perf.csv --deterministic" dekopon-game.nro
```

**(2a) Audio** (NRO de `g1rt/send/`; la línea de S6-11 (a) con `user-h`):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --play --audio-print 300" dekopon-game.nro
```

**(2b) Entrada** (el mismo NRO `g1rt`; la línea de S6-11 (b) con `user-h`, sin *script*):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 7000 --observable switch/mh4g/native/g1/observable.txt --play --input-dump 300 --input-dump-changes" dekopon-game.nro
```

**(3a) La primera imagen, caché fría** (NRO de `view/send/`). `--view` es `--gpu native-display --display` (sólo lo entiende el NRO); `--play` es el audio y la entrada de la consola; `--pipeline-dir` pone la caché en la SD; `--pipeline-wait` hace que un dibujo cuyo *pipeline* todavía no está lo espere (la imagen sale **correcta desde el primer cuadro**, a costa de que el juego se frene en cada *shader* nuevo; sin eso, esos dibujos se omiten hasta que un hilo los compila); `--shots` guarda las dos pantallas cada 500 cuadros del juego (`f0000500_top.ppm`, `f0000500_bottom.ppm`...: PPM, 400×240 y 320×240), siempre en `shots/view`:

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 4000 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --pipeline-wait --shots switch/mh4g/native/shots/view --shot-every f500" dekopon-game.nro
```

**(3b) La imagen, caché tibia** (el mismo NRO `view`; sin `--pipeline-wait`, que es como va a andar el juego de verdad: un dibujo sin su *pipeline* se omite y la caché de la corrida anterior ya los tiene casi todos; `--frames 6000` para ver el título un rato largo):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 6000 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --shots switch/mh4g/native/shots/view --shot-every f500" dekopon-game.nro
```

**(3c) El *renderer* en su propio hilo** (opcional; probado en la PC con *lavapipe*: corre y sale 0; el mismo NRO; `--render-thread on` saca el dibujo del hilo del planificador, que es el del núcleo 2: el juego y el *renderer* dejan de competir por él; `--render-queue 2` son los cuadros que el juego puede adelantarse):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 6000 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --render-thread on --render-queue 2 --shots switch/mh4g/native/shots/view --shot-every f500" dekopon-game.nro
```

Opciones de la imagen que el agente puede cambiar en una corrida de más (no hacen falta en el guion): `--layout overlay|stacked|side|single|large` (por defecto `large`), `--scale N` (resolución interna, 1 a 10; por defecto 1), `--filter nearest|linear`, `--vsync off`, `--stats SEGUNDOS`, `--present-log ARCHIVO`.

## El diseño de la imagen

`--layout large` (el de la imagen): la pantalla de arriba grande y la de abajo chica **a su derecha**, las dos enteras, ninguna sobre la otra. En 1280×720 la de arriba sale a **2,67×** (1066×640) y la de abajo a **0,67×** (213×160), con 40 píxeles de negro arriba y abajo: es el «Large top» de tu configuración (la proporción 4 de Azahar; la función es la de `screen_layout` de `native`). La resolución interna es 1×, la de la 3DS (`--scale 1`), y se presenta en **FIFO**. La pantalla táctil **todavía no sigue este diseño**: el toque sigue tomando todo el panel como la pantalla de abajo (S6-11); no lo uses para nada en la prueba de la imagen.

## Qué se espera

Al principio de cada NRO, como siempre: los créditos, `applet type 0`, `memory total ~3189 MiB`, `scheduler thread pinned to core 2: yes`, la prueba del temporizador y la arena.

**(1) G1 determinista.** Tres líneas `TRACE` con **SVC `083bb72d…` (1 082 146 entradas), IPC `221f8e01…` (18 933), estado `3263684a…` (1701)**, `arena: ... failed calls 0`, `EXIT status=0`. Los mismos que en la PC (S7-01, y otra vez con los parches de S7-02) y que las corridas de la consola de S6-09. Ni `audio:` ni `input:`.

**(2a) y (2b).** Igual que S6-11: sin *underruns* ni *overflows* en el audio, los 16 botones y el táctil en el informe de entrada. Lo nuevo es la base: el agente compara los contadores con los de S6-11 por si el cambio de base los movió.

**(3) La imagen.** Después de las líneas de siempre, en este orden (los textos son aproximados):

```
[Info] HorizonDisplay: Vulkan device over the VI surface: NVK ... made in N ms; it is the renderer's and the presenter's
[Info] Swapchain: present wait: on
[Info] Swapchain: display time: ...
[Info] Swapchain: swapchain 1280x720, N images, present mode FIFO
[Info] HorizonDisplay: presenter: swapchain 1280x720, present mode 2, made in N ms; layout large
[Info] NativeGpu: the host's Vulkan device is used (shared with the presenter)
[Info] NativeGpu: device: ... (NVK ...)
[Info] NativeGpu: lighting fix-up: vertex stage
[Info] NativeGpu: pipeline check: the driver built a compute and a graphics pipeline (N ms)
[Info] Pipelines: 1 worker, background compilation behind the ubershader ...
[Info] NativeGpu: textures: images up to 192 MB (the device's memory 3189 MB), decoded copies let go once uploaded
```

y desde ahí **una línea por segundo** (también en `sdmc:/switch/mh4g/native/logs/view.txt`, que se pisa en cada corrida):

```
view: t=42 s game frame 1234 (+31, 30.8/s), presented +60 (2512), published +31, dropped +0, redraws 3, swapchain 1280x720 mode 2, GPU 11.20 ms/frame, pipelines pending 0 (list 0/0), free 1650 MiB, maps 410
```

Cómo la lee el agente:

- **`game frame` y su ritmo** (`+N, X/s`): lo que el juego avanza (en la PC, ~31 por segundo en el título). Con la caché fría y `--pipeline-wait` el ritmo cae a 0 cada vez que aparece un *shader* nuevo y el juego espera (`pipelines pending` pasa a 1 o más): en la PC, con *lavapipe*, un *shader* nuevo tardó de 1,5 a 19 s; en la X1 **no se sabe**.
- **`published`** son los cuadros que el *renderer* le dio al presentador (uno por cuadro del juego; con `--render-thread on` el hilo del *renderer* puede publicar más de uno por cuadro: en la PC, tres); **`presented`**, los que se compusieron y se mandaron a VI (en FIFO, cada uno se muestra en el próximo retrazo del panel, a 60 Hz); **`dropped`**, los que se pisaron en el buzón sin mostrarse porque llegó uno más nuevo antes de que el presentador terminara el anterior. Tienen que ir parejos: `presented` ≈ `published`, `dropped` cerca de 0. Si `presented` se queda atrás y `dropped` sube, el presentador (la composición y el *present* de VI) no da abasto.
- **`GPU ... ms/frame`**: el tiempo de GPU por cuadro del juego si el dispositivo da *timestamps*; `n/a` si no (un resultado en sí mismo).
- **`pipelines pending N (list a/b)`**: los *shaders* que se están compilando o esperan; `list a/b` es la lista que la corrida anterior dejó (en la caché fría es `0/0`).
- **`free` y `maps`**: la memoria que le queda al proceso (el *heap* de newlib menos lo reservado) y las entradas de mapeo de memoria.
- Al final: `view: end: published N, composed N, presented N, dropped N ...` y el resto de siempre (`arena:`, `scheduler thread CPU ...`, `EXIT status=0`).

**Lo que tenés que ver en el panel (4, 5 y 6).** Negro unos segundos mientras arranca la superficie y el juego; después las pantallas de arranque y la de carga («NOW LOADING» abajo a la derecha de la pantalla de arriba) y, cerca de los ~1700 cuadros, **el título**: «MONSTER HUNTER 4 ULTIMATE» sobre fondo turquesa; la pantalla de abajo (chica, a la derecha) con el «PRESS A». Con el audio de `--play`, tendría que sonar la música del título. Anotá: si la imagen es la correcta o tiene cosas raras (colores, texturas, partes que faltan, parpadeo, tearing), y si el panel se queda en negro, congelado, o va a saltos.

**Cuánto tarda la primera corrida (paso 4).** Es la incógnita. Lo que se sabe es que en la PC, con un *Vulkan* por software (*lavapipe*, 4 hilos de compilación) y sin caché, el juego hasta el título (1750 cuadros) necesitó **27 *pipelines***, y la corrida tardó 80 s; el costo real de cada *shader* en NXVK con un solo hilo de compilación en un A57, **no se midió nunca**. El agente lo mide en esta corrida (`pipelines pending`, el ritmo de cuadros y las líneas `Pipelines:`). Esperá **de 3 a 15 minutos** hasta el título (una estimación, no una medida); si pasados 15 min el contador de cuadros no sube, el agente te pide terminar con el combo.

## Qué decide el agente con lo que ve

| Lo que se ve | Qué quiere decir | Qué sigue |
|---|---|---|
| El título en el panel **y** en las capturas | La imagen anda: el *renderer* corre sobre NXVK, la presentación por VI también | S7-05 (mejoras de GPU, una por una con A/B) |
| Capturas bien, panel negro o congelado | El *renderer* dibuja; falla la presentación (la superficie, el *swapchain*, `present`) | las líneas `Swapchain:` y `presented` dicen dónde |
| Capturas negras o a medias, `presented` sube | El *renderer* no dibuja bien en NXVK | `pipeline check`, errores de *pipeline*, `NativeGpu: ... refused` |
| `Vulkan device ...` no aparece, `EXIT status=2` | NXVK no arrancó con la superficie | el mensaje: `vkCreateViSurfaceNN` o el dispositivo |
| `UNHANDLED` / `crash.txt` | falla de CPU o de memoria del anfitrión | `sdmc:/switch/mh4g/native/logs/crash.txt`: `pc`, `lr` y `far` |

## Si falla

Pegale al agente las últimas líneas del `nxlink` (y, si la consola se colgó, lo que haya en `sdmc:/switch/mh4g/native/logs/run.txt` y `view.txt` cuando saques la SD).

| Síntoma | Qué es | Qué mirar |
|---|---|---|
| `applet type 2` o «not enough memory» | hbmenu en modo applet | repetí el paso 0 con **R** |
| `no Vulkan instance over NXVK` / `no Vulkan device that presents to the VI surface` | NXVK no arrancó o el dispositivo no presenta a VI | el texto trae el `VkResult`; en S6-10 el dispositivo se creó sobre VI, así que esto sería nuevo |
| `the presenter could not be made: ...` | el *swapchain* o los *shaders* del compositor fallaron | el mensaje: formato de superficie, modo de presentación, compilación |
| `--display shows the screens of the renderer: it needs --gpu native-display` | falta `--view` o `--gpu native-display` | la línea `args:` del arranque |
| panel negro y `presented` en 0 | el presentador no recibe cuadros | `published`; si también 0, el juego no llegó a mostrar (mirá `game frame`) |
| `memory short (...)` o `TrimForMemory` | menos de 350 MB libres en el *heap* | la línea `free ... MiB` |
| el juego va a saltos con la caché tibia | el *renderer* y el juego compiten por el núcleo 2, o la GPU no da abasto | `GPU ... ms/frame`, y la corrida (3c) |
| `EXIT status=2` | opción mal escrita o falta una | el mensaje dice cuál |

## Qué prueba y qué no

Prueba (si todo sale): el control de G1 de la base mh4n en la consola, el audio y la entrada de S6-11 con la base nueva, y **la primera imagen**: el *renderer* de 4u-native sobre NXVK en la X1, presentado por el `swapchain/` de `native` sobre VI, con el título en el panel y en las capturas. **No prueba:** el rendimiento (los tiempos de la primera corrida se miden, no se comparan con nada), la corrección del *renderer* más allá del título, la sombra sin *interlock*, las resoluciones internas mayores que 1×, la pantalla táctil sobre el diseño de la imagen, ni el juego más allá del título.

**Lo que ya se vio en la PC (sin consola):** con *lavapipe* (Vulkan por software de la imagen de la PC), G1 hasta los 1750 cuadros con `--gpu native-display` dibuja el título («Monster Hunter 4 Ultimate», fondo turquesa) y la composición de 1280×720 con este diseño queda como se describe arriba; las capturas están en `artifacts/S7-02-20261129/pc-view/` (privadas: derivan del título). Sólo prueba que el *renderer* y la presentación están bien conectados y que el diseño es el que se quiere; nada de rendimiento.

## Resultados (29 de noviembre)

Una sola sesión, del paso 0 al 7, con la consola de E06 en portátil y conectada por el *hotspot*. El detalle está en [E95–E98](../EXPERIMENTOS.md). Hubo cuatro fallas que la PC no da. Las cuatro se diagnosticaron y se arreglaron en la misma sesión ([troubleshooting](../troubleshooting/horizon-cierre-sin-volcado-2168-0001.md)).

| Paso | Resultado |
|---|---|
| 1 · G1 determinista (`g1` `e7ebf890`) | El primer intento falló por el *heap* heredado de una sesión anterior. **En frío**, SVC `083bb72d`, IPC `221f8e01` y estado `3263684a`, **iguales a E92**; `EXIT status=0` (E95) |
| 2 · Audio (`g1rt`) | `a662f9b3` cayó por la lectura de `CNTVCT_EL0`, que se arregló con `0036`. **`fbc06705`** dio 131 s de sonido, con el lado de la consola perfecto y 3 *underruns* en el arranque y las cargas, ninguno en el título. El director lo escuchó bien (E96) |
| 3 · Entrada | Los 16 botones, las palancas hasta ±156, el táctil y el combo de salida; `EXIT status=0` (E96) |
| 4 · La imagen, caché fría (`view`) | La primera presentación cayó por `present_wait` (`0056`). Después, el cierre sin volcado por `pthread_detach` (`0058`; antes se probó `0057`). **`9637cffb`** dio `EXIT status=0`, y el director vio **el título en el panel, «perfecto»**. Fueron 5227 cuadros presentados, con 1–2 ms de GPU a 1× y 27 *pipelines*, y el juego nunca se frenó (E97) |
| 5 · La imagen, caché tibia | 21 *pipelines* desde la caché en 43 ms, y 9084 presentados con 14 perdidos. La GPU, con mediana de 1,29 ms. 12 *underruns*. «Se vio bien y más rápido» (E98) |
| 6 · El *renderer* en su hilo | 9046 presentados. **6 *underruns***, la mitad. 4 *pipelines* de la lista quedan atascados, sin dibujos omitidos después de los 20 s (E98) |
| 7 · Cierre | Las 11 capturas de la SD están en `artifacts/S7-04-20261129/shots/` (privadas), y en PNG en `shots-png/`. Se abrieron tres de las 22 imágenes: el logo de CAPCOM en el cuadro 1000, y el título con «ver 1.1» arriba y «PRESS A» abajo en el 2000. Los tiempos de GPU de esta tabla están sin corregir: van multiplicados por 1,628 (E104). El *hotspot* se apaga |

**Criterio de S7-04: se cumple.** Los hashes de E92 en el control, los contadores de audio sin cortes en el título, el volcado de entrada con cada botón, y el título en el panel y en las capturas.

**Pendientes**, revisados en la PC el mismo día (E99):
- **los *underruns*:** no se sabe en qué momento caen, porque las corridas de la imagen no llevaban `--audio-print`. Se miden en la próxima sesión;
- **la lista atascada con `--render-thread on`:** era un error de cuenta, ya arreglado en `0059`;
- **los NRO:** recompilados con la serie completa, en `artifacts/S7-04b-20261129/`. `g1` es `ce13a324…`, `g1rt` es `a5ea1c54…` y `view` es `6f196995…`.
