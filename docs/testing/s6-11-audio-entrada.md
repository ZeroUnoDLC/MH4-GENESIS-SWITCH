# S6-11: audio y entrada en la consola, todavía sin imagen

Estado: los NRO de S6-11 están **compilados y enlazados en la PC; nada corrió en la consola.** Este documento es el guion de la sesión de consola de la tarea S6-11 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md) (etapa 1, lo que falta antes de la imagen): el mismo *runner* de S6-09, sin imagen, ahora con el **dispositivo de audio** de la Switch (`audout`, 48 kHz) y la **entrada** (botones, palancas, pantalla táctil). Parches `0040`–`0043` de [`runtime/switch_native`](../../runtime/switch_native/README.md); recetas de `tools/s6_native.sh`. Se apoya en la sesión de [S6-09](s6-09-g1-consola.md) (misma SD, mismos pasos de arranque en frío).

## Qué hay de nuevo

| Pieza | Opción | Qué hace |
|---|---|---|
| Audio | `--audio horizon` | El DSP de `native` produce 32 728 Hz estéreo. El *stream* de `native` (cola, sin bloqueos) lo recibe en el hilo del planificador; un hilo propio (núcleo 1, prioridad 38, como Dekopon) rellena 4 *buffers* de 1024 cuadros de `audout` a 48 000 Hz. El `DriftController` de `native` corrige la deriva entre el reloj del juego y el del dispositivo (±0,5 %) y un remuestreador cúbico (Catmull-Rom, nuestro: `native` no trae uno fuera de SDL) convierte 32 728 → 48 000 Hz. |
| Entrada | `--input-source horizon` | En cada cuadro del juego (el juego ve un cambio sólo entre dos cuadros, D59) lee `padUpdate` (portátil y jugador 1) y `hidGetTouchScreenStates` y llena el `InputState`: A B X Y, L R, ZL ZR, cruceta, **+ es Start, − es Select**, palanca izquierda = *circle pad* (±156, zona muerta 15 %), palanca derecha = C-stick. |
| Las dos juntas | `--play` | Atajo **sólo del NRO**: se expande a `--audio horizon --input-source horizon`. |
| Diagnóstico | `--input-dump N`, `--input-dump-changes`, `--audio-print N` | Líneas `INPUT ...` cada N cuadros (o en cada cambio) y `AUDIO ...` cada N cuadros, por `nxlink`. |
| Salir sin HOME | combo | Mantener **ZL + ZR + L + R + + + −** a la vez termina la corrida con estado 0 y se imprime el informe final. |

**Qué no cambia.** Sin `--play` (ni `--audio horizon` / `--input-source horizon`) el NRO se comporta como el de S6-09: audio `null`, entrada `script`. Con `--deterministic` los dos dispositivos **no hacen nada**: no hay audio y la entrada es sólo el *script* si lo hay. Así las trazas de G1 no dependen de la consola. En la PC la traza determinista de G1 con el *runner* parcheado dio los mismos bytes que la referencia de S6-09b (abajo).

**Dos limitaciones deliberadas de esta etapa.**
- **Táctil provisional:** sin imagen todavía, **toda** la pantalla táctil (1280×720) es la pantalla de abajo de la 3DS (320×240): x = x_táctil / 4, y = y_táctil / 3. La pantalla 16:9 queda estirada sobre una de 4:3. El diseño real viene con el *renderer* (etapa 2).
- **Giroscopio y acelerómetro:** no se leen (valen 0). MH4U no los necesita para llegar al título. Queda como `TODO(S6-11b)` en `input_map.h`.

**Latencia de audio:** unos 125 ms entre que el DSP produce un sonido y suena (40 ms de `stream` + 85 ms de los 4 *buffers*). No importa sin imagen; en la etapa 2 se ajusta con `--audio-latency MS` (10 a 200) si hace falta.

## Los NRO

Todos son privados (llevan el código del juego): quedan en `artifacts/` y en tu SD, no en Git. El nombre que se manda es siempre `dekopon-game.nro`. Los tres son el mismo programa de S6-09 con los parches `0040`–`0043`; **no hace falta una variante nueva**: `g1-rt` ya es el modo tiempo real (`rc_build_mode` 1, `RC_PREEMPT_DIRECT`) y es el que lleva el audio y la entrada. 0 avisos de compilación en todos.

| NRO (carpeta de `artifacts/S6-11-20261129/`) | Qué lleva | Tamaño | SHA-256 |
|---|---|---|---|
| `g1-rt/send/dekopon-game.nro` | el juego, tiempo real: **las pruebas de audio y entrada** | 120 223 941 B | `57fc3d4a4b60252e2ce3bf82005300dd9b42872f5b3120ea1d596f30d4104572` |
| `g1/send/dekopon-game.nro` | el juego, determinista: la comprobación de que nada cambió | 120 666 309 B | `4b117b0cbf2609c1fd31c045c6a522d6f8e51f215932eec515a5b02316ec0d28` |
| `svc/send/dekopon-game.nro` | `svc_test` (sin datos del juego) | 4 430 021 B | `b8df69e9acc040aa3cebb4ab827a0f4e069f6070157dbc73d21152a950592918` |
| `vkprobe/send/dekopon-game.nro` | la sonda de Vulkan, reconstruida con la misma serie de parches (sin cambios de comportamiento; no está en el plan) | 15 194 309 B | `5eba6b1af09e56c6f6877a8a7d645639c6d9023ea4778ed4549241807bab1e96` |

(Los mismos hashes están en `SHA256SUMS` de cada carpeta y en el de `artifacts/S6-11-20261129/`.)

## Antes de la sesión

Nada nuevo en la SD: la carpeta del juego, `userbase/` y `g1/G1.txt` son las de S6-09. Cada corrida usa su carpeta de usuario propia, que el NRO crea copiando `userbase/` (`--fresh-user`): esta vez **`user-e`** (audio), **`user-f`** (entrada) y **`user-g`** (G1 determinista). Las que dejó S6-09 (`user-a` a `user-d`) no se tocan. Si vas a repetir un paso, usá la letra siguiente (`user-h`...): así no dependemos de que el borrado de una carpeta existente ande (sigue sin probarse en la consola).

Volumen de la consola: a mitad. Vas a escuchar por los parlantes en portátil.

## La sesión, en orden

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | Igual que S6-09: *hotspot* de la PC encendido, la Switch conectada **en portátil**, reposo en «Nunca», hbmenu **en modo aplicación** (mantené **R** al abrir un juego), **Y** (netloader). Avisale al agente | — | 3 min |
| 1 | **Audio.** No toques nada (los ocho toques de A para llegar al título los pone el *script*). Escuchá desde que arranca: el juego tarda unos 35 s en llegar al título y desde ahí quedan ~65 s. Fijate en **cortes, chasquidos, tartamudeo, velocidad rara** (más aguda o más grave de lo normal) y en si **no suena nada** | la línea **(a)** | ~2 min |
| 2 | **Entrada.** Cerrá el juego desde HOME, abrí hbmenu con **R**, **Y**. Cuando empiecen a llegar líneas `INPUT`, apretá lo de la lista de abajo, **un botón por vez y sosteniéndolo medio segundo**. Al final, el combo de salida | la línea **(b)** | ~4 min |
| 3 | **G1 determinista, ×1 en frío** (no cambió nada): cerrar, **R**, **Y** | la línea **(c)** | ~5 min |
| 4 | **Apagá el *hotspot*** (corta la VPN) | — | — |

Si algo se cuelga: mantené HOME, cerrá el software y seguí desde ese paso.

### Las líneas de `nxlink` (el agente, desde la carpeta del NRO)

**(a) Audio** (NRO de `g1-rt/send/`). Es la línea `g1-rt` de S6-09 con `--frames 5400` (~100 s de juego: 1700 cuadros hasta el título y ~3700 después, ~65 s de título), la carpeta `user-e`, sin `--perf-log`, y `--play --audio-print 300` (una línea `AUDIO` cada ~6 s):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-e switch/mh4g/native/game --code static --user switch/mh4g/native/user-e --frames 5400 --input-file switch/mh4g/native/g1/G1.txt --observable switch/mh4g/native/g1/observable.txt --play --audio-print 300" dekopon-game.nro
```

Con `--input-file` y `--play` juntos, el *script* de G1 manda los toques de A y vos todavía podés apretar cosas (se suman), pero **en esta prueba no toques nada**.

**(b) Entrada** (el mismo NRO `g1-rt`, otra carpeta de usuario, **sin** *script*, `--frames 7000` ≈ 2 min 15 s; `--input-dump 300` es un latido cada ~6 s y `--input-dump-changes` imprime cada cambio):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-f switch/mh4g/native/game --code static --user switch/mh4g/native/user-f --frames 7000 --observable switch/mh4g/native/g1/observable.txt --play --input-dump 300 --input-dump-changes" dekopon-game.nro
```

**(c) G1 determinista** (NRO de `g1/send/`, la línea de S6-09 con `user-g`; **sin** `--play`):

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/userbase switch/mh4g/native/user-g switch/mh4g/native/game --code static --user switch/mh4g/native/user-g --frames 1700 --input-file switch/mh4g/native/g1/G1.txt --trace-svc switch/mh4g/native/logs/svc.txt --trace-ipc switch/mh4g/native/logs/ipc.txt --trace-ipc-full --state-trace switch/mh4g/native/logs/state.txt --observable switch/mh4g/native/g1/observable.txt --perf-log switch/mh4g/native/logs/perf.csv --deterministic" dekopon-game.nro
```

(Si querés comprobar que con `--deterministic` los dispositivos no hacen nada aunque se pidan, agregale `--play` a esta línea: el resultado tiene que ser el mismo y el informe de audio y entrada tiene que faltar.)

### Qué apretar en la prueba (b), en este orden

Esperá a ver la primera línea `INPUT`. Después, **uno por vez**, medio segundo cada uno (cada cambio imprime una línea marcada con `*`):

1. **A, B, X, Y.**
2. **L, R, ZL, ZR.**
3. **+ y −.** (Salen como `Start` y `Select`.)
4. **Cruceta:** arriba, abajo, izquierda, derecha.
5. **Palanca izquierda:** a fondo en las cuatro direcciones y una vez en diagonal; después suave, a medias. (Sale como `circle=(x,y)`, hasta ±156.)
6. **Palanca derecha**, igual. (Sale como `cstick=(x,y)`.)
7. **Clic de las dos palancas** (L3 y R3). No son botones de la 3DS: no salen en `buttons=`, pero el informe final los lista como `StickL` y `StickR`.
8. **Pantalla táctil:** un dedo en cada **esquina** (lo más pegado al borde que puedas: arriba-izquierda, arriba-derecha, abajo-izquierda, abajo-derecha) y en el **centro**; después arrastrá el dedo de una esquina a la otra. Salen como `touch=down(x,y)` y `raw_touch=(x,y of 1280x720)`.
9. **Salir:** mantené **ZL + ZR + L + R + + + −** a la vez. Tiene que salir `quit combo held` y el informe final. Si no lo lográs, esperá a `--frames 7000`.

## Qué se espera

Al principio, igual que S6-09 (`applet type 0`, `scheduler thread pinned to core 2: yes`, la prueba del temporizador, la arena), más las líneas del *runner*, algo como:

```
[...] AudioOut: stream sink: target 40 ms (1309 frames), ring 8192 frames
[...] AudioHorizon: audout: 48000 Hz, 2 channels, 4 buffers of 1024 frames (21.3 ms each); stream target 1309 frames
[...] InputHorizon: horizon input: pad + touch (the whole 1280x720 panel is the 320x240 bottom screen); quit with ZL+ZR+L+R+Plus+Minus
```

**(a) Audio.** Cada ~6 s una línea:

```
AUDIO f=900 fill=1310/1309 underruns=0 overflows=0 dropped=0 factor=1.00112 peak=0 late=0
```

`fill` tiene que andar cerca del segundo número (el objetivo: 1309 cuadros = 40 ms), `underruns` y `overflows` en 0, `factor` entre 0,995 y 1,005. `peak` es 0 mientras el juego no suena y pasa a decenas de miles cuando suena. Al final, después de las líneas `arena:`:

```
mh4n-switch: audio: device audout 48000 Hz, 2 ch, 4 x 1024 frames; thread core 1 (pinned), priority 38 (set)
mh4n-switch: audio: N blocks (S s of sound); device late: 0 refills with several buffers released at once, 0 with all 4 released (silence possible), 0 wait timeouts; worst gap between refills ~22 ms (a block lasts 21.3 ms)
mh4n-switch: audio: stream queued Q, pulled P, UNDERRUNS 0, OVERFLOWS 0, dropped 0; discarded after overflow 0 (0 resets); fill at the end ~1309 of target 1309 frames
mh4n-switch: audio: sound from the game: R source frames, Z non-zero (xx %), peak P of 32768; drift factor min ... max ... last ...
```

Cómo lee el agente esto: **un `UNDERRUN` es un corte audible**; un `OVERFLOW`, que el dispositivo se atrasó y se tiraron cuadros; «all 4 released» y un hueco entre recargas muy por encima de 21,3 ms, que el hilo de audio no tuvo CPU a tiempo. Lo ideal es todo en 0. Si hay cortes, el agente cruza las líneas `AUDIO` con lo que oíste («a los 20 s, un chasquido») para ver si fue en la carga del título o en régimen. «Sound from the game» con 0 % no cero o `peak 0` quiere decir que el juego no mandó audio al DSP (no un fallo del dispositivo): entonces la prueba de oído no dice nada y se cambia a otra escena. `EXIT status=0`.

**(b) Entrada.** Líneas como:

```
INPUT f=2310 * buttons=A zl=0 zr=0 circle=(0,0) cstick=(0,0) touch=up
INPUT f=2325 * buttons=- zl=0 zr=0 circle=(0,0) cstick=(0,0) touch=up
INPUT f=2900 * buttons=Start zl=0 zr=0 circle=(0,0) cstick=(0,0) touch=up
INPUT f=3100 * buttons=- zl=0 zr=0 circle=(156,0) cstick=(0,0) touch=up
INPUT f=3500 * buttons=- zl=0 zr=0 circle=(0,0) cstick=(0,0) touch=down(2,3) raw_touch=(9,10 of 1280x720)
INPUT f=3800 * buttons=L+R+Start+Select zl=1 zr=1 circle=(0,0) cstick=(0,0) touch=up
INPUT f=3800 quit combo held (ZL+ZR+L+R+Plus+Minus): ending the run
```

La cuenta del táctil se comprueba sola: `touch_x = raw_x / 4` y `touch_y = raw_y / 3` (hacia abajo). Esquinas, con el dedo pegado al borde: arriba-izquierda cerca de `(0..5, 0..5)`, arriba-derecha cerca de `(315..319, 0..5)`, abajo-izquierda cerca de `(0..5, 235..239)`, abajo-derecha cerca de `(315..319, 235..239)`, centro cerca de `(160, 120)`. Y el informe final:

```
mh4n-switch: input: F frames read, C changes; buttons seen: A B X Y StickL StickR L R ZL ZR Plus Minus Left Up Right Down; stick max circle 156 cstick 156; touch frames T (raw x 0..1279 y 0..719 -> bottom x 0..319 y 0..239)
```

Tienen que estar los 16 nombres en `buttons seen`, los dos máximos de las palancas en 156 (o muy cerca) y los rangos del táctil abarcando casi toda la pantalla. **Lo que el agente da por probado:** que cada control de la Switch llega al `InputState` con el bit y el valor correctos, en el cuadro en que se aprieta. **Lo que no prueba:** que el juego reaccione (no hay imagen y el juego, sin *script*, se queda en las primeras pantallas); eso es del servicio HID de `native`, que la PC ya ejercita con el *script*.

**(c) G1 determinista.** Igual que S6-09: tres líneas `TRACE` con los mismos hashes que la PC y que las tres corridas del 29 de noviembre: **SVC `083bb72d…` (1 082 146 entradas), IPC `221f8e01…` (18 933), estado `3263684a…` (1701)**, `EXIT status=0`. Si sale igual, S6-11 no rompió nada de lo anterior. No tiene que aparecer ninguna línea `mh4n-switch: audio:` ni `input:`.

## Qué verificó el agente en la PC (nada en la consola)

- `switch-modules`: 53 bibliotecas (la nueva es `mh4n_horizon_devices`), **0 avisos**; `link-check`: OK con todos los módulos enteros; `vkprobe` y los tres `runner-nro` (`svc`, `g1`, `g1rt`): compilan y enlazan con **0 avisos**; ninguno define `dlopen`.
- `devices-test` (nuevo, en la imagen de la PC, `clang -Wall -Wextra -Werror`): **16 casos, 55 884 aserciones, todo bien.** El remuestreador: con paso 1 devuelve la entrada igual; una constante sigue constante en cualquier razón; un segundo de salida consume 32 728 cuadros de entrada; un tono de 1 kHz conserva su nivel (dentro de 0,1 dB) y su imagen queda más de 40 dB abajo; uno de 10 kHz pierde 1,1 dB y su imagen queda 17 dB abajo (es el punto más flojo de un cúbico; para música de juego alcanza, un sinc con ventana es decisión de la etapa 2); no hay *clicks* al cambiar el paso bloque a bloque. La bomba de audio, sobre un reloj simulado (el DSP de 160 cuadros cada 1 310 720 ticks contra un dispositivo de 48 kHz con su propio cristal): dos minutos con +100 ppm, −300 ppm y exacto sin ningún *underrun* ni *overflow*, la ocupación entre la mitad y el doble del objetivo y el factor de deriva dentro de ±0,5 %; con ±2000 ppm (un cristal diez veces peor que cualquiera) tampoco; si el DSP se detiene se cuenta un *underrun* y el sonido termina en silencio; un dispositivo que abre tarde tira lo viejo hasta el objetivo. La entrada: los 12 botones, ZL/ZR, el combo, la zona muerta y el rango de las palancas, el táctil (esquinas, centro, recorte fuera de la pantalla, los 320×240 alcanzables) y la suma con el *script*.
- **Trazas deterministas sin cambios:** el *runner* de la PC construido con la serie completa (`0001`–`0043`), G1 con `--deterministic` y el código dinámico de S6-09b (`b-det`), dos corridas: SVC `083bb72d…`, IPC `221f8e01…` y estado `3263684a…`, **byte a byte iguales** a la referencia de S6-09b (con el *runner* sin parches) salvo la primera línea. `pc-check`: PASS (los 15 renglones de `svc_test`, tiempo real y determinista, las dos trazas deterministas iguales). Lo que la PC **no** puede ver es la rama de Horizon de «con `--deterministic` no se hace nada» (el sumidero y la fuente `horizon` sólo existen en la Switch): por eso el paso (c) de la sesión.
- Qué falta que sólo la consola dice: que `audoutInitialize` ande desde un NRO de hbmenu en modo aplicación, que el hilo logre el núcleo 1 y la prioridad 38 (el informe lo dice), que el juego realmente mande audio al DSP en el título, y que `padUpdate` y el táctil devuelvan lo esperado.

## Si falla

Pegale al agente las últimas líneas.

| Síntoma | Qué es | Qué mirar |
|---|---|---|
| `audoutInitialize failed: 0x...` y `NO DEVICE` en el informe | `audout` no arrancó (modo *applet*, o el servicio ocupado) | repetí el paso 0 con **R**; el juego sigue corriendo sin sonido |
| `thread core 1 (NOT pinned)` o `priority 38 (NOT set)` | el proceso no tiene ese núcleo o prioridad | el audio anda igual pero es más frágil: anotá si hay cortes |
| `UNDERRUNS` > 0 | el juego (la CPU del planificador) no produjo audio a tiempo | las líneas `AUDIO` dicen cuándo; probablemente la carga del título |
| `OVERFLOWS` > 0 | el dispositivo se atrasó | `late` y `all 4 released` del informe |
| suena pero lento o agudo | la razón de remuestreo está mal | `drift factor` y `device audout ... Hz` del informe |
| no llega ninguna línea `INPUT` | el juego todavía no empezó a contar cuadros, o `--input-source horizon` no se aplicó | esperá unos segundos; `args:` del arranque tiene que decir `--audio horizon --input-source horizon` |
| `buttons=-` aunque apretás | `padUpdate` no ve el control (otro modo, o el jugador 1 no es el portátil) | probá con los Joy-Con en portátil, sin otro mando conectado |
| el táctil no sale | `hidGetTouchScreenStates` sin permiso o sin foco | las líneas `touch=up` con `raw_touch` ausente; avisale al agente |
| `EXIT status=2` | opción mal escrita | el mensaje dice cuál |

Todo lo que imprime el agente de más empieza con `mh4n-switch:`, `INPUT` o `AUDIO`; también queda en `sdmc:/switch/mh4g/native/logs/run.txt` lo que imprime la entrada (el informe final, no las líneas `INPUT` ni `AUDIO`).

## Qué prueba y qué no

Prueba (si todo sale): el audio del DSP de `native` suena en la Switch sin cortes durante ~65 s con el reloj del juego y el de `audout` distintos; cada control llega bien al `InputState`; y los dos dispositivos no alteran el modo determinista. **No prueba:** imagen, la correspondencia real del táctil con la pantalla de abajo (llega con el *renderer*), el giroscopio, el audio con el juego jugando (sólo el título), ni la CPU con audio y entrada activos más allá de lo que imprime `scheduler thread CPU ...` (la línea final de (a) sirve para ver si el audio le costó algo al hilo del planificador: se compara con los 5,69 ms por cuadro de E92).
