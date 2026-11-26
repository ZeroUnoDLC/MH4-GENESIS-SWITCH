# Sprint 5 · Camino a 3×

**Estado al 26 de noviembre de 2026.** El [sprint 4](SPRINT-04.md) cerró con 2× a 30 cuadros parejos en la aldea quieta, en el punto fijo del mapa grande y en una pelea con un monstruo grande (E60, E61). Por defecto, los *shaders* de vértices multiplican con `fmulz` (E57) y la iluminación por fragmento usa vectores, sin *geometry shader* (E59). Lo que se sabe de la GPU:
- **Caminando por la aldea a 2×**, algunas vistas piden 35–37 ms de GPU por cuadro y el p99 da 55,5 ms (E61). Caben 33,4.
- **A 3×**, un cuadro de la aldea quieta cuesta 57,2 ms de GPU y uno del punto fijo, 55,3 (E64). 30 parejos piden 33,4 ms o menos: un 42 % menos de GPU. La pantalla de arriba se lleva ~43 ms y la de abajo ~9, que no se puede escalar aparte (E54, E57).
- **El costo es por píxel** (E62). Se reparte en tres familias de peso parecido (% del tiempo de las ráfagas de dibujos):
  - geometría iluminada con sombra `Shadow2D`, LUT y niebla: 17–34 %;
  - postproceso a pantalla completa: 17–20 %;
  - partículas con textura procedural: 10–16 %.
- **Dentro de la iluminación** (punto fijo a 2×, E63, E65), que pesa 5,8 de 27,0 ms: la sombra 2,0 ms, de los que las lecturas del mapa son 0,4 y la cuenta ~1,6; las LUT 1,4; el resto de la aritmética ~2,2. La niebla pesa 0,4 ms y la textura procedural, 0,6.
- **La base:** la [revisión de ADR-001](../decisions/ADR-001-base-de-integracion.md) mantuvo la ruta híbrida. S4-07 compara los *renderers* en el mismo hardware y es la prueba que puede reabrirla.

**Objetivo del sprint**, paso a paso hacia 3× a 30 parejos, la meta del director:
- **Decidir la base con datos:** hecho. S4-07 (E66, E67) no encontró una ventaja estable de 1,5× del *renderer* nativo, y la ruta híbrida queda confirmada ([ADR-001](../decisions/ADR-001-base-de-integracion.md)).
- **2× a 30 parejos también caminando** por la aldea, con el criterio de S4-04.
- **3×: un 20 % menos de GPU por cuadro** en la aldea (de ~57 a ~46 ms), sin cambios visibles en la pantalla de arriba. El 42 % que pide 3× a 30 no entra en un sprint.
- **Lo pendiente de antes:**
  - la falla al subir de 1× a 2× (S4-05);
  - los modelos invisibles (S3-08);
  - nivel 7 (S3-03) y G09 (S3-04).
- **Al final del camino**, el NRO de producción (S3-05). No es objetivo de este sprint.

## Encargo para copiar ahora

> **Director, en la consola.** S5-06, la pantalla de abajo a escala 1 ([diseño](../graphics/s5-06-pantalla-de-abajo-escala-1.md)), con el NRO del perfilador de `artifacts/S5-06d-20261126/`, con las correcciones de E68 a E70:
> - una superficie del tamaño exacto del destino;
> - la regla sólo para la pasada principal (viewport 240×320);
> - un freno que pausa el modo 15 informes (`b1=2`) si la pantalla de abajo crea más de 150 superficies en uno, como en el menú.
>
> Se lanza con
> `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100 --ab 30 --ab-res 2,3 --ab-states 100/29.92/1/-1/-1/0/1,100/29.92/1/-1/-1/0/0 --shots 2,20`.
> - **El A/B:** a 2× y 3×, cada 30 s se alterna la pantalla de abajo a 1× (primero) y a la resolución. Fuera de 2× y 3× no hay A/B.
> - **Arranque normal:** no cambia ningún archivo de la caché de *shaders*.
>
> | Paso | Qué hacés | Cuánto tiempo |
> |---|---|---|
> | 1 | Cargá la partida; quedás en la aldea, a 1× | 1 min quieto |
> | 2 | Cambiá a 2× y quedate quieto. Mirá la pantalla de abajo: cada 30 s cambia. Fijate si notás algo distinto. | 4 min quieto |
> | 3 | Cambiá a 3×, quieto | 4 min quieto |
> | 4 | Volvé a 1×, esperá, y subí a 2×. Fijate si la pantalla de abajo queda negra o el HUD se ve raro (S4-05). | Tres veces: 1 min a 1× y 30 s a 2× |
> | 5 | "Native (1x)" antes de salir. Apagá el *hotspot*. | — |
>
> **Agente.** El análisis de S5-06:
> - GPU por cuadro por estado;
> - la pasada de abajo en `mh4g-gpu-rt`;
> - `mh4g-b1`, con los dibujos y los cambios de superficie;
> - `mh4g-load` y las capturas.
>
> **Para jugar y medir en la consola** se usa el NRO del perfilador de S4-06d con `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100`. Esas sesiones dan la tercera pasada de nivel 7 (aldea y una misión) y la lista de G09 (S3-04).
>
> Cada NRO que se le envía al director trae las últimas mejoras y los instrumentos; el de producción se arma al final. Las mediciones de GPU usan el NRO del perfilador (`PROF=1`): `mh4g-gpu` y `mh4g-gpu-rt` cada 10 s, y la ráfaga de dibujos con sus *fragment shaders* (`mh4g-gpu-draw`, `mh4g-fs`). A 2× y 3×, la GPU es el límite, así que los FPS también miden su costo.
>
> **Antes de cada sesión en la consola:** el *hotspot* encendido, con la Switch conectada antes de abrir el netloader; el reposo automático en "Nunca" y la pantalla sin apagar. Al terminar, apagar el *hotspot*, porque corta la VPN del director.
>
> **Envío.** `nxlink -a <IP> -s --args "<ruta del .3ds> --cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100" dekopon-game.nro` ([lanzamiento](../testing/lanzamiento-remoto.md)). El NRO siempre se llama `dekopon-game.nro`, así que pisa al anterior en la SD.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S4-07 · cerrada (E66, E67): el híbrido queda confirmado | Director + agente | E63, ADR-001 | **Comparar el *renderer* de Dekopon con el nativo en el mismo hardware** ([protocolo](../testing/s4-07-comparacion-renderers.md)). En E66, con un tope de 60 cuadros, la GPU de la laptop quedó ocupada un 20–50 %, y su tiempo ocupado no siguió a los píxeles (en Azahar, 3× por debajo de 2×). En E67, sólo la aldea a 6× y sin tope, Azahar no pasa de 60 cuadros: su CPU emulada ya va al máximo. Al mismo ritmo, Azahar cuesta lo mismo o menos en 4 de 5 escenas, y el mejor caso del nativo (1,44) lo favorece con más reloj: no hay una ventaja estable de 1,5×. Es la prueba que decide si se sigue invirtiendo en el *renderer* de Azahar o se reabre la base. 4u-native acepta la copia europea 1.1.0 (`eur_v110` en su tabla de versiones), aunque su guía sólo nombra la USA 1.3.0. |
| S5-01 · paso 1 en curso | Agente + director | E62, S4-07 | **El postproceso a pantalla completa**, 17–20 % del tiempo de las ráfagas en todas las escenas. A 3×, su *shader* de seis etapas (`dde1984c…`) cuesta 1,9 ms por dibujo. **Paso 1 (hecho con el log de E62):** son quads de 4 vértices, dibujados por cinco *shaders*:
- `dde1984c`: 6 etapas sobre una textura; ~3 por cuadro y 0,9 ms cada uno a 2×.
- `da8c8a63`: sólo color de vértice y constante; ~9 por cuadro y 0,22–0,28 ms.
- `a2af7b23`: 3 texturas; ~1 por cuadro y 1,1 ms.
- `1575c9cf` y `ebf2e52e`: los otros dos.

Por viewport, las pasadas con borde (248×400 y 248×328) y la cadena reducida (64×128 y 128×256 a 1×) suman ~7 % de las ráfagas. Es lo que `--no-filters` ahorraba en E51, así que serían los siete filtros del juego. El resto de los quads, ~10–13 %, se dibuja a tamaño completo, y falta saber en qué pantalla: las ráfagas suman por *shader* y por viewport, pero no cruzados. **Paso 2:** cruzar *shader* y viewport en `0005`, y hacer un A/B con `--no-filters` que confirme cuáles son los filtros. **Paso 3:** un A/B que baje su costo sin cambiar la imagen. Por ejemplo, dibujar a menos escala las pasadas de contenido suave, como un desenfoque. Ojo: la caché de Dekopon escala todas las superficies igual, el mismo obstáculo de S4-01. Criterio: menos GPU por cuadro a 3×, con la diferencia de imagen de `--shots` dentro de la línea de base. |
| S5-02 · pendiente | Agente + director | E63, E65 | **La aritmética de la iluminación por fragmento**: 5,8 de 27,0 ms en el punto fijo a 2×. Leer el SPIR-V de los *shaders* más caros con sus estadísticas de NAK (`mh4g-shader`). Buscar cuentas que dependen sólo de valores fijos por dibujo y hoy se repiten en cada píxel, para pasarlas a la CPU como *uniforms*. Por ejemplo, el tamaño del mapa de sombra, que hoy se consulta en cada fragmento (E65). El X1 es Maxwell: NAK no tiene registros uniformes para hacerlas una vez por *warp*. Criterio: menos instrucciones y menos GPU por cuadro, con la misma imagen. |
| S5-03 · pendiente | Agente + director | E62, E63 | **Las partículas con textura procedural**: 10–16 % de las ráfagas en la aldea y en la pelea, 0,6 ms en el punto fijo. Medir primero su peso en la aldea con el corte 16 del A/B de apagado, antes de proponer un cambio. |
| S4-05 · pendiente | Agente | E58 | **Falla al subir de 1× a 2×** ([troubleshooting](../troubleshooting/cambio-de-resolucion-escala-1.md)). A veces el HUD, el postproceso y la pantalla de abajo siguen dibujándose a escala 1, así que la pantalla de abajo queda negra hasta repetir el cambio. Leer la invalidación de superficies al cambiar la escala en la caché de Dekopon y corregirlo antes del NRO de producción. Criterio: diez subidas seguidas de 1× a 2×, tras un minuto a 1× cada una, sin pasadas `240x400` a 2×. |
| S5-04 · a decidir | Director | S5-01, S5-02 | **Escalado como red de seguridad.** Dibujar a 2× (800×480) y escalar la imagen a 3× (1200×720, el alto de la pantalla portátil) con un filtro como FSR 1. AMD publica FSR 1 bajo MIT, y 4u-native ya lo ofrece. No es 3× real: la geometría y las texturas se dibujan a 2×. Revisar primero si Dekopon ya trae un filtro de salida. Se decide si las palancas de S5-01 y S5-02 no alcanzan. |
| S5-06 · funciona (E68–E73) | Director + agente | E54, E62 | **La pantalla de abajo a menos escala** ([diseño](../graphics/s5-06-pantalla-de-abajo-escala-1.md)). **E73:**<br>• a 3×, −8,3 ms de GPU por cuadro (−15 %), con la velocidad de 56 a 66 %;<br>• a 2×, −3,2 ms (−11 %), pero la velocidad baja de 101 a 94 %, porque la superficie de escala 1 se recrea en cada cuadro y eso le cuesta ~1,2 ms al hilo de la GPU;<br>• la pantalla de arriba no cambia.<br>El camino tuvo cinco correcciones: E68 la caída por memoria, E69 la alternancia del menú, E70 el destino de 256×512, E71/E72 la causa de fondo (`CopySurface` sube la escala del destino). **E74:** conservar la superficie de escala 1 entre cuadros elimina las creaciones, pero a 2× el costo sigue (~5 % de velocidad). Lo causan las dos copias por cuadro y los cambios de destino, que cargan al hilo de la GPU, el límite a 2× en la aldea quieta. A 3× la ganancia se confirma: velocidad de 55 a 72 %, de 16,5 a 19,5 FPS. Sigue apagado por defecto (`--bottom-1x` o el campo `b1` del A/B). S4-01 no aplicó porque miraba el tamaño del destino. Lo que distingue a la pantalla de abajo es el viewport de 240×320. Con `mh4g-gpu-rt` de E62, su pasada cuesta 4,07 ms a 2× y 9,0 ms a 3×, y a 1× costaría ~1,1 ms: unos 3 ms por cuadro menos a 2× y ~7,9 ms a 3×. En E62 se lleva el 15–21 % de las ráfagas (en la aldea a 2×, 14 700 dibujos de ~10 vértices), más que los filtros del juego. Se dibuja a la escala de la de arriba porque las dos comparten el destino de 240×400 (S4-01). En la consola portátil (1280×720) casi nunca se ve a ese tamaño, según los presets de Dekopon (`emulation.cpp`):<br>• "Large top, small bottom", con proporción 4: arriba a 2,67× y abajo a 0,67×.<br>• "Vertical stack", el de fábrica: las dos a 1,5×.<br>El director juega en portátil con "Large top", así que dibujarla a 1× no cambia la imagen que ve. Arriba, en cambio, se ve a 2,67×: 3× es la primera escala entera que la cubre, así que la meta del director encaja con su pantalla.<br>**Estimación** con E62: el costo de un dibujo de abajo es fijo más proporcional a los píxeles, ajustado con 2× (0,019 ms) y 3× (0,034 ms). A 1×, la pantalla de abajo ahorraría ~15 % de las ráfagas a 3× y ~9 % a 2×. Exige partir el destino, el trabajo que S4-01 dejó pendiente. |
| S5-05 · al cierre | Agente + director | S5-01, S5-02, S5-03 | **Medida del sprint.** Sesión con el ritmo de E52: la aldea caminando a 2× con el criterio de S4-04 (≥ 99 % de velocidad, ≥ 95 % de cuadros de 2 VBlanks y p99 ≤ 40 ms), y la GPU por cuadro a 3× en la aldea y en el punto fijo, contra E64. |
| S3-08 · pendiente | Agente + director | — | **Modelos invisibles y parpadeos** con shaders asíncronos (E50, E53). En E61, lo que queda en la pelea es la entrada de contenido nuevo. Reproducir con la caché de *pipelines* vacía en una escena conocida y medir cuánto tardan esos *pipelines*. Una alternativa a evaluar es esperar el *pipeline* hasta un tope. |
| S3-03 · falta una pasada | Director | — | **Nivel 7, tercera pasada:** la aldea y una misión, jugando con el NRO vigente. Las dos primeras están en E50 y E53. |
| S3-04 · lista | Director | — | **G09 y nivel 5:** menú → aldea → equipo → cacería con un monstruo → recompensa → guardado → reinicio, conservando el inventario y el avance; además, una derrota, un cambio de área, el modo TV y el audio. Guardar antes una copia de la partida y de extdata fuera de la consola. |
| S3-07 · palancas | Agente | — | **Cargas de zona** (E50), cuando importen: una caché del listado de carpetas para `OpenDirectory`, y decodificar texturas en paralelo. |
| S3-05 · al final | Agente | Todo lo demás | **NRO de producción:** el ritmo de E52, la GPU y los shaders asíncronos por defecto, para lanzarlo desde hbmenu. El rendimiento se guarda en un archivo de la SD. |

**Aplazado:** lo que queda de la sombra es ~1,6 ms de cuenta (E65), y ganarlo pide cambios invasivos. Leer el mapa con `gather` ahorraría como mucho las lecturas, 0,4 ms.

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 4](SPRINT-04.md) · [Plan maestro](../PLAN.md)
