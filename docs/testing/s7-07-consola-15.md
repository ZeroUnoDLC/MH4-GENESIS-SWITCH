# S7-07, sesión de consola 15: ¿a dónde va la GPU a 3×?

Estado: **hecha** (10 de diciembre; [E195](../EXPERIMENTOS.md)). **La imagen, bien.** **E85 baja la GPU a 3× entre 1 y 1,7 ms** (el campo con suavizado, 26,2 → 24,5 ms). En el campo, la escena es ~77 % de la GPU, y **el 100 % de los dibujos parecía tener un `discard` posible** (corregido en E196: era un error de la sonda). El depósito a 4 MiB no alcanza. **R3 no corrió**: el NRO no deja pasar `NVK_` por `--env`. **RJ:** sacando el panel del mapa, el minimapa aparece arriba. Guía del 10 de diciembre para la única sesión del decimoquinto bloque de S7-07 ([E194](../EXPERIMENTOS.md)).

La meta de 3× subió a **60 parejos** (el director, 9 de diciembre), con 30 parejos como piso. En la [sesión 14](s7-07-consola-14.md) ([E193](../EXPERIMENTOS.md)), a 3× faltaban:

- en la aldea, ~6,3 ms de GPU (va en 23,0) y ~2–3 ms de CPU del *renderer* (16,3–17,5);
- en el campo con suavizado, ~16 ms de GPU (va en 30,2, y en 32,7 a la llegada).

60 parejos quiere decir que **cada** cuadro entra en 16,7 ms: la pantalla no tiene refresco variable, y un cuadro tarde dura el doble.

El decimoquinto bloque trae, todo apagado por defecto:

- **E85** (`MH4N_TEV_ROUND`): el color del TEV sin el redondeo de cada etapa. En el híbrido bajaba ~4 ms la GPU a 3× en el campo. **La imagen no es idéntica**: en la PC difiere en promedio 1 nivel de 255 por canal.
- **Sondas de la GPU a 3×:** el tiempo por destino de dibujo, las estadísticas del compilador de cada *pipeline*, y en qué memoria quedó cada recurso.
- **El depósito del *renderer*** baja de 8 a 4 MiB.

Lo que ya se sabe por el código: ZCULL está apagado en toda nuestra profundidad, y los filtros fuera de pantalla se dibujan a 3×. Lo que falta saber lo dice la consola.

La sesión tiene cuatro preguntas:

1. **¿E85 baja la GPU a 3×, y la imagen sigue bien?** Lo dice R1, con E85 alternando.
2. **¿A dónde va el tiempo de la escena?** Lo dice R2, con las sondas: por destino, por *shader* y por memoria.
3. **¿La perilla de *subtiling* de la Tegra cambia algo?** Lo dice R3.
4. **Tu partida:** RJ, para sacar el panel del mapa de la táctil (ver abajo).

## Qué hay que tener

- **El NRO**, `artifacts/S7-07n-20261209/view/send/dekopon-game.nro`. Empieza por `f80a9887…`, lleva `0075`–`0166` sin `0111`, y es privado. Su ELF (`a44dfda1…`) está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~35 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **E85.** El recorrido **dos veces**: la aldea a 3× (1 ida y vuelta) y el campo a 3× con el suavizado (~2 min girando la cámara), y otra vez lo mismo. Mirá la imagen todo el tiempo. HOME → **Cerrar** | La línea **R1** | ~12 min |
| R2 | **Arranque en frío.** El recorrido **una vez**. HOME → **Cerrar** | La línea **R2** | ~7 min |
| R3 | **Arranque en frío.** El recorrido **una vez**. HOME → **Cerrar** | La línea **R3** | ~7 min |
| RJ | **Arranque en frío.** Tu partida (ver abajo) | La línea **RJ** | ~5 min |
| Fin | Copiá tu partida a la PC (ver abajo), volvé las frecuencias a lo normal y apagá el *hotspot* | — | 3 min |

**Por qué R1 va dos veces:** E85 hace otros *shaders*, y la consola los compila la primera vez que los ve. En la primera vuelta la GPU todavía compila; el agente lee sólo la segunda, cuando la línea `view:` dice `pipelines pending 0`.

**En R1 no tenés que tocar nada más:** E85 se prende y se apaga solo cada 300 cuadros del juego (~7–10 s a 3×). Si en algún tramo ves la imagen rara (colores corridos, bandas, manchas), decíselo al agente con el lugar y el momento.

R1 y R3 van **sin ninguna sonda**: de ahí salen los cuadros/s y los ms de GPU. R2 lleva las sondas, y de ahí no se leen los cuadros/s.

Si una corrida se cuelga o se cierra, avisale al agente en el momento.

## RJ: tu partida, para sacar el mapa de la táctil

Esta corrida usa **tu partida** (`user-play`) **sin `--fresh-user`**: lo que hagas queda guardado. Las dos pantallas van lado a lado, y la táctil se puede tocar.

1. Entrá a una misión.
2. **Start**, y en la táctil (la de la derecha) tocá la opción para personalizar los paneles.
3. **Arrastrá el ícono del mapa a la papelera.**
4. Guardá y salí del editor. **Fijate si el minimapa aparece arriba.**
5. Guardá la partida en el juego y salí con HOME → **Cerrar**.

**Después, copiá tu partida a la PC:** por MTP, la carpeta `switch/mh4g/native/user-play` de la SD, entera, a `d:\PERSONAL\MH4 GENESIS\artifacts\partida-citra\despues-paneles\`. Con eso, el bloque S7-08 ve en tu propia partida qué escribe el juego al sacar el mapa, en lugar de adivinarlo.

## Las líneas de `nxlink` (desde `artifacts/S7-07n-20261209/view/send/`)

**R1:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_TEV_ROUND=alt:300
```

**R2:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_GPU_TARGETS=60 --env MH4N_SHADER_STATS=1 --env MH4N_MEM_TYPES=1 --env MH4N_GPU_PASSES=60
```

**R3:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env NVK_DEBUG=no_t210_subtiling
```

**RJ:**

```
switch/mh4g/native/game --code static --user switch/mh4g/native/user-play --play --view --pipeline-dir switch/mh4g/native/cache --layout side --frames 4294967295 --scale 2 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --env MH4N_FSR=0
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en todas |
| **`pica front:`** | `on (default)` | Si dice `off`, la corrida no sirve |
| **`tev round: on\|off at game frame`** (R1) | Un cambio cada 300 cuadros | — |
| **La GPU a 3×** en R1, E85 encendido contra apagado, sólo en la segunda vuelta | Con E85, menos ms. Lo que baje es lo que da | E193: la aldea 23,0 ms; el campo con suavizado 30,2 |
| **La imagen con E85** (R1) | Igual a simple vista | Lo que veas vos |
| **`alloc pool: thread=mh4n-render … fallback/f=`** (R1) | 0 con 4 MiB | En la PC, ~6 en la escena más pesada |
| **`rhi: m1 device:`** (R2) | `shaderFloat16=no`; los dos tipos de memoria | M0 lo da por el código |
| **`gpu targets:` y `gpu target:`** (R2) | El tiempo por destino; los filtros a 3× y su peso | `gpu passes:`, el tiempo total de la escena |
| **`shader stats:` y `shader census:`** (R2) | Los *shaders* más pesados y cuántos dibujos apagan la profundidad temprana | — |
| **`mem types:`** (R2) | Todo lo que la GPU lee en el tipo con caché; cuántas reservas son dedicadas | En la PC, ningún destino dedicado |
| **La GPU a 3× en R3** | Si baja o sube contra la parte de R1 con E85 apagado | — |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **E85 baja la GPU y la imagen se ve bien** | E85 pasa a encendido por defecto (el director decide) |
| **E85 no baja nada** | Queda apagado, y la GPU se busca en lo que diga R2 |
| **Los filtros a 3× pesan en R2** | El bloque siguiente los dibuja a menos escala |
| **Los dibujos que apagan la profundidad temprana pesan** | Se estudia limpiar la profundidad dentro del pase, para encender ZCULL |
| **El *subtiling* cambia la GPU** | Se fija el mejor valor por defecto |
| **`fallback/f` lejos de 0** | El depósito pasa a 5 MiB |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, las estadísticas y las capturas se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
