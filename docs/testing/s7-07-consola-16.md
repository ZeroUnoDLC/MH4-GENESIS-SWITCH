# S7-07, sesión de consola 16 (con S7-08): las palancas de NVK a 3×, R3 y el minimapa

Estado: **hecha en parte** (10 de diciembre; [E198](../EXPERIMENTOS.md)). Corrieron R1, R2 y R3. **R4, T1 y T2 no corrieron:** el director pausó la meta de 3× a 60. Sin compresión no se gana nada que se pueda leer; el *subtiling* trajo errores y parpadeos. R3, el botón, anda, y el minimapa aparece arriba; la esquina es chica para leer. Guía del 10 de diciembre para la única sesión del bloque 16 de S7-07 ([E196](../EXPERIMENTOS.md)) y del bloque 1 de S7-08 ([E197](../EXPERIMENTOS.md)), que comparten el NRO.

**Lo que trae el NRO:**

- **E85 encendido por defecto.** La sesión 15 lo midió: baja la GPU a 3× entre 1 y 1,7 ms, y la imagen se ve bien.
- **El depósito del *renderer*, de vuelta a 8 MiB.**
- **`--env` deja pasar `NVK_`:** las perillas del controlador de Vulkan ya se pueden probar sin recompilar.
- **R3 muestra u oculta la pantalla táctil en vivo**, en una esquina de la de arriba. Oculta, no se dibuja.
- **Una fila nueva en el menú de L3:** «Pantalla táctil: oculta / en una esquina», guardada en `settings.ini` como `tactil=`.
- **Con la táctil oculta, el minimapa aparece arriba en las misiones.** Un gancho saca el panel del mapa del bloque de paneles de la misión, **sin tocar la partida** ([la nota](../research/s7-08-minimapa.md)).

La sesión tiene cuatro preguntas:

1. **¿Cuánto cuesta 3× ahora, con E85 por defecto?** Lo dice R1, sin sondas: es la base de R2 a R4.
2. **¿La compresión, el *subtiling* o ZCULL de NVK mueven la GPU a 3×?** Lo dicen R2, R3 y R4, cada uno con una sola perilla apagada. R4 decide si vale la pena el cambio de ZCULL, que es tu decisión de arquitectura.
3. **¿R3, la esquina y el toque andan en la consola?** Lo dice T1, con tu partida.
4. **¿El minimapa aparece arriba en una misión, y el mapa vuelve con R3?** Lo dice T2, con la partida de las corridas, que todavía tiene los paneles por defecto.

## Qué hay que tener

- **El NRO**, `artifacts/S7-08-20261210/view/send/dekopon-game.nro`. Empieza por `bd0fd42a…`, lleva `0075`–`0174` sin `0111`, y es privado. Su ELF (`dcdfa38f…`) está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y **memoria 1331,2**. El agente revisa `clk=` en la primera línea de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~45 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **La base.** El recorrido **una vez**: la aldea a 3× (1 ida y vuelta) y el campo a 3× con el suavizado (~2 min girando la cámara). HOME → **Cerrar** | La línea **R1** | ~7 min |
| R2 | **Arranque en frío.** El mismo recorrido. HOME → **Cerrar** | La línea **R2** | ~7 min |
| R3 | **Arranque en frío.** El mismo recorrido. HOME → **Cerrar** | La línea **R3** | ~7 min |
| R4 | **Arranque en frío.** El mismo recorrido. Mirá la imagen: si ves geometría que falta o parpadea, avisá. HOME → **Cerrar** | La línea **R4** | ~7 min |
| T1 | **Arranque en frío.** Tu partida (ver abajo) | La línea **T1** | ~5 min |
| T2 | **Arranque en frío.** Una misión con la partida de las corridas (ver abajo) | La línea **T2** | ~8 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 2 min |

R1 a R4 van **sin ninguna sonda**: de ahí salen los cuadros/s y los ms de GPU. Cada una cambia una sola cosa contra R1.

Si una corrida se cuelga o se cierra, avisale al agente en el momento.

## T1: tu partida, R3 y el menú

Esta corrida usa **tu partida** (`user-play`) **sin `--fresh-user`**: lo que hagas queda guardado. Arranca con la táctil oculta, como siempre.

1. En la aldea, apretá **R3** (el clic del stick derecho): la táctil aparece en la esquina de abajo a la derecha. **Tocala** en un botón del menú de la táctil y fijate si responde donde tocaste.
2. **R3** otra vez: la táctil se va.
3. Entrá a una misión. Tu partida ya no tiene el mapa en la táctil, así que el minimapa sale arriba igual que antes. Apretá **R3** dos veces más y fijate si en algún momento la imagen salta o se corta.
4. **L3** abre el menú: tiene que estar la fila «Pantalla táctil». Ponela en «en una esquina» → **Aplicar**: la táctil aparece. Volvé a ponerla en «oculta» → **Aplicar**, o dejala como más te guste: lo que apliques queda en `settings.ini` para cuando abras el juego desde el menú homebrew.
5. Salí con HOME → **Cerrar**.

## T2: el minimapa, con la partida de las corridas

Esta corrida usa la partida **desechable** de las corridas, que tiene el mapa en la táctil. Lo que hagas se pierde al cerrar.

1. Aceptá una misión cualquiera (una fácil alcanza) y salí al mapa.
2. **Con la táctil oculta, fijate si el minimapa aparece arriba.**
3. Apretá **R3**: la táctil aparece en la esquina. **Fijate si tiene el panel del mapa.**
4. **R3** otra vez: fijate si el minimapa vuelve arriba.
5. Jugá un par de minutos en la misión. Salí con HOME → **Cerrar**.

## Las líneas de `nxlink` (desde `artifacts/S7-08-20261210/view/send/`)

**R1:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0
```

**R2:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env NVK_DEBUG=no_compression
```

**R3:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env NVK_DEBUG=no_t210_subtiling
```

**R4:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env NVK_DEBUG=no_zcull
```

**T1:**

```
switch/mh4g/native/game --code static --user switch/mh4g/native/user-play --play --view --pipeline-dir switch/mh4g/native/cache --frames 4294967295 --scale 2 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0
```

**T2:**

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --play --view --pipeline-dir switch/mh4g/native/cache --frames 4294967295 --scale 2 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_PANEL_TRACE=1
```

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` | Igual en todas |
| **`pica front:`** | `on (default)` | Si dice `off`, la corrida no sirve |
| **`tev round: off at game frame 1`** | E85 encendido por defecto (*off* es el redondeo de cada etapa apagado) | — |
| **`mh4n-switch: env NVK_DEBUG=…`** (R2 a R4) | La línea está, con el valor de la corrida | En la sesión 15 el arranque lo rechazaba |
| **`rhi: m1 device:`** (R2 a R4) | `NVK_DEBUG=` con el valor de la corrida | — |
| **La GPU a 3×** en R1, la aldea y el campo con suavizado | Lo de la sesión 15 con E85: el campo ~24,5 ms | E195 |
| **`alloc pool: … fallback/f=`** (R1) | ~0 con 8 MiB | En la sesión 15, con 4 MiB, 300–490 |
| **La GPU a 3× en R2, R3 y R4**, contra R1 | Si sube, la perilla ya ayuda; si baja, conviene apagarla | R1 |
| **`touch screen:`** (T1, T2) | `hidden at the start`, y una línea por cada R3 | — |
| **Los cuadros/s a 2×** en T1, con la táctil oculta y mostrada | Oculta, lo mismo que hoy; mostrada, lo que cuesta | — |
| **`top minimap: auto`** (T1, T2) | La línea de arranque | — |
| **`panels (quest start): block …`** (T2) | `6,6,13,1,1,16 … -> 0,0,13,1,1,16 …` | La nota del minimapa, sección 7 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| **R2 o R3 bajan la GPU** | El arranque pone esa perilla por defecto (lo decidís vos) |
| **R2 o R3 la suben** | La perilla ya ayuda: queda como está |
| **R4 cambia la GPU en menos de ~0,3 ms** | ZCULL no hace nada hoy: se descarta el cambio de ZCULL |
| **R4 la sube más que eso** | ZCULL ya ayuda: el cambio (un parche a `plume`) puede dar más, y lo decidís vos |
| **R3 muestra y oculta la táctil, y el toque cae donde tocás** | S7-08 cumple sus dos primeras metas |
| **En T2 el minimapa aparece arriba y el mapa vuelve con R3** | S7-08 cumple; el minimapa queda en `auto` por defecto |
| **En T2 la traza no muestra el cambio, o el minimapa no aparece, o el juego falla** | `MH4N_TOP_MINIMAP` pasa a `off` por defecto, y se estudia la rama del HUD |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Después de la sesión

El NRO de la SD es este. Abierto desde el menú homebrew, juega tu partida como siempre, con la táctil oculta, y **R3 ya la muestra**. Arranca como diga la fila del menú (`tactil=` en `settings.ini`); si nunca la aplicaste, oculta.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. Las partidas, los registros y las estadísticas se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
