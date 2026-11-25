# Sprint 4 · 2× a 30 FPS parejos

**Estado al 24 de noviembre de 2026.** El [sprint 3](SPRINT-03.md) cerró con el juego a tiempo real a 1× y 30 cuadros parejos en la aldea y en el mapa grande: CPU emulada al 100 % y tope del propio juego en 29,92 FPS (E52, E53). Lo que se sabe de la GPU al subir la resolución:
- **GPU real por cuadro en el punto fijo del mapa grande:** ~20 ms a 1×, ~36 a 2× y ~65 a 3×. La aldea pesa más: ~27, ~44 y ~71 (E51, E52).
- **La pantalla de arriba** se lleva el ~80 % a 3×. De su tiempo, ~24 ms en la aldea (~14 en el punto fijo) no dependen de la resolución (E52).
- **El *geometry shader* de cuaterniones** explica un tercio de esa parte fija, pero quitarlo cambia el sombreado del arma, así que queda encendido (E53).
- **La pantalla de abajo** cuesta ~8–9 ms por cuadro a 3× (E52), pero comparte el destino de dibujo con la de arriba, así que no se puede escalar aparte con un ajuste (E54).
- **A 2×** (E54): el punto fijo va a 27,2 FPS (le falta un 8 % de GPU) y la aldea a ~21,7 (le falta un 27 %).

**Objetivo del sprint:**
- **2× a 30 FPS parejos**, a tiempo real, en la aldea y en el mapa grande, sin cambios visibles en la pantalla de arriba. Es el paso intermedio hacia 3×, la meta del director.
- **Lo pendiente de 1×:** la tercera pasada de nivel 7, G09 y los modelos que aparecen tarde.
- **Al final**, el NRO de producción, que se lanza sin la PC.

## Encargo para copiar ahora

> **Director + agente.** S4-03b con el NRO del perfilador de S4-03b y `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100 --ab 30 --ab-res 2,3 --ab-states 100/29.92/1/1,100/29.92/1/2,100/29.92/1/0 --shots 2,20`.
> - **El A/B:** a 2× y 3×, cada 30 s, la iluminación por fragmento pasa por el GS de Dekopon, los vectores y ninguno, con capturas de las dos pantallas a los 2 s y a los 20 s de cada estado. A 1× queda el de Dekopon.
> - **Los vectores:** el VS entrega el normal y la tangente ya rotados, y el *fragment shader* arma con ellos su marco. No hay GS, y el sombreado debe ser el del GS de Dekopon.
> - **Ninguno** repite el techo de E58, con el sombreado cambiado.
> - **Arranque:** como cambiaron los generadores de *shaders*, el primer arranque los regenera y tarda más.
> - **Antes de empezar:** el reposo automático de la consola en "Nunca".
>
> El director:
> 1. **Aldea:** 1 min caminando a 1×. Después, quieto y mirando hacia el mismo lado: 4,5 min a 2× y 3 min a 3×; vuelta a "Native (1x)".
> 2. **Punto fijo** del mapa grande: quieto, 4,5 min a 2× y 3 min a 3×; "Native (1x)" antes de salir.
>
> Al subir de 1× a 2×, si falta la pantalla de abajo, bajar a 1× y volver a subir (S4-05).
>
> **Criterio:** los vectores con la imagen del GS de Dekopon (capturas dentro de la línea de base) y cerca del ahorro de "ninguno". La meta es que la aldea a 2× entre en los 33,4 ms con margen. Las capturas muestran el juego: el log y los PNG quedan en `artifacts/`, fuera del repositorio.
>
> **Director.** Mientras tanto, se juega y se mide con el NRO de S3-12: `--cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100`. Esas sesiones dan la tercera pasada de nivel 7 (aldea y una misión) y la lista de G09 (S3-04).
>
> Cada NRO que se le envía al director trae las últimas mejoras y los instrumentos; el de producción se arma al final. Las mediciones de GPU usan el NRO del perfilador (`PROF=1`): `mh4g-gpu` y `mh4g-gpu-rt`, cada 10 s, ya en la escala de 614,4 MHz. A 2× y 3×, la GPU es el límite, así que los FPS también miden su costo.
>
> **Envío.** `nxlink -a <IP> -s --args "<ruta del .3ds> --cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100" dekopon-game.nro` ([lanzamiento](../testing/lanzamiento-remoto.md)). El NRO siempre se llama `dekopon-game.nro`, así que pisa al anterior en la SD.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S4-01 · descartada (E54) | Agente + director | E52 | **La pantalla de abajo a escala 1.** El interruptor daba escala 1 a los destinos de 240×320 (y 248×328), y no cambió nada: 9,01 contra 8,94 ms a 3×. Como documenta la investigación de upstream (`docs/research/widescreen.md`), la pantalla de abajo se dibuja en las filas 80–400 del mismo *scene target* de 240×400 que la de arriba; el 240×320 de E52 era el área de dibujo. Escalarla aparte exige partir ese destino: redirigir sus dibujos a otra superficie y rearmar la copia a la pantalla. El código se retiró. |
| S4-02 · cerrada (E56, E57) | Agente + director | E52, E53, E54 | **El resto del costo fijo de la pantalla de arriba**: ~16 ms en la aldea y ~9 en el punto fijo, sin contar el *geometry shader*. Es lo que frena 2× en la aldea, que necesita un 27 % menos de GPU (E54). Son ~7,5 pasadas y ~850 dibujos por cuadro. Medir con el perfilador qué parte es cambiar de pasada, qué parte vértices y qué parte estado, antes de proponer un cambio. `0005` toma, cada 10 s, una ráfaga de ~1500 dibujos seguidos, con una marca de tiempo después de cada dibujo y al empezar cada pasada. Así cada dibujo cuenta desde la marca anterior, sin solaparse. Lo suma por vértices, *geometry shader*, *shaders* y viewport (`mh4g-gpu-draw`). E55 dio ~127 ns por vértice en los dibujos grandes y ~4,5 µs fijos por dibujo. La [lectura de código](../research/s4-02-costo-por-vertice.md) apunta primero a la multiplicación exacta de la PICA, activa en la consola. Hace ~7 instrucciones por cada producto del *shader* de vértices, y NAK puede hacerlo con una (`fmulz`). **E56 lo confirma.** La forma `fmulz` (`zero`) baja la GPU por cuadro un 35–39 % a 1×. A 2× deja el punto fijo a 31,2 FPS y la aldea a 28,0, a la que le falta ~2,5 % de GPU. Las capturas sincronizadas (`--shots`) no muestran diferencias de imagen frente a la regla. El director eligió `zero` por defecto (S4-02c): el decompilador lo escribe y la regla de Azahar queda para `--mul rule` y el A/B. E57 lo valida: a 2× repite E56, y a 3× ahorra ~11 ms en la aldea y ~5 en el punto fijo, sin cambios de imagen. |
| S4-03 · GS flaco descartado (E58) | Agente + director | S3-12, E57 | **Un *geometry shader* más barato que conserve el sombreado.** Revisar qué genera `GenerateFixedGeometryShader` (qué variables copia, el recorte) y si se puede adelgazar sin perder la corrección de signo de los cuaterniones. Criterio: el sombreado del arma igual que con el actual y menos ms a 3×. **Lectura:**<br>• El GS de Dekopon rehace en cada esquina de cada triángulo el mapeo de salidas de la PICA (posición saneada, recorte, color, texturas, vista), que sin GS hace el VS una vez por vértice. Sólo la alineación de signos de los cuaterniones necesita el triángulo.<br>• NAK le da 188–225 instrucciones y hasta 72 registros (28 warps por SM).<br>• Las baricéntricas, con las que Dekopon ya evita el GS, sólo existen desde Turing; el X1 es Maxwell.<br>• Los dibujos con GS son el 55 % de los dibujos y el 61 % del tiempo de la aldea a 2× (E57).<br>**E58:** el GS flaco (101 instrucciones) da la misma imagen y cuesta lo mismo que el de Dekopon. Lo caro es la etapa del GS, no su código. Sin GS, la aldea a 2× baja de 33,3 a 29,5 ms por cuadro (−11,6 %) y queda prácticamente dentro de S4-04 (96,1 % de cuadros de 2 VBlanks, p99 de 40,9 ms), pero con el cambio de sombreado de E53. **S4-03b (en curso):** el director eligió quitar el GS pasando vectores. El VS rota una vez por vértice y entrega el normal y la tangente (`mh4g_vectors`); q y −q dan la misma rotación, así que no hay signo que alinear. El *fragment shader* los normaliza, vuelve a hacer perpendicular la tangente y arma el marco. En cada vértice el resultado es exacto, y dentro del triángulo difiere de interpolar cuaterniones en 0,25° con aristas de 15°. El GS flaco se retiró. |
| S4-05 · pendiente | Agente | E58 | **Falla al subir de 1× a 2×** ([troubleshooting](../troubleshooting/cambio-de-resolucion-escala-1.md)). A veces el HUD, el postproceso y la pantalla de abajo siguen dibujándose a escala 1, así que la pantalla de abajo queda negra hasta repetir el cambio. Ya ocurría en E57. Leer la invalidación de superficies al cambiar la escala en la caché de Dekopon y corregirlo antes del NRO de producción. Criterio: diez subidas seguidas de 1× a 2×, tras un minuto a 1× cada una, sin pasadas `240x400` a 2×. |
| S4-04 · el mapa grande cumple (E57) | Agente + director | S4-02, S4-03 | **2× a 30 parejos.** Sesión a 2× en la aldea, en el punto fijo y jugando, con el ritmo de E52. Criterio: ≥ 99 % de velocidad, ≥ 95 % de cuadros de 2 VBlanks y p99 ≤ 40 ms, sin cambios visibles en la pantalla de arriba. Con `zero`, E57 lo cumple en el mapa grande, quieto (104,9 %, 100 %, p99 de 38,2 ms) y jugando (104,8 %, 99,2 %, p99 de 39,7 ms). En la aldea no: 95,3 %, 90,6 % y p99 de 53,4 ms, a 34,6 ms de GPU por cuadro, ~1,2 ms por encima de los 33,4 que caben. |
| S3-03 · falta una pasada | Director | — | **Nivel 7, tercera pasada:** la aldea y una misión, jugando con el NRO vigente. Las dos primeras están en E50 y E53. |
| S3-04 · lista | Director | — | **G09 y nivel 5:** menú → aldea → equipo → cacería con un monstruo → recompensa → guardado → reinicio, conservando el inventario y el avance; además, una derrota, un cambio de área, el modo TV y el audio. Guardar antes una copia de la partida y de extdata fuera de la consola. |
| S3-08 · pendiente | Agente + director | — | **Modelos invisibles y parpadeos** con shaders asíncronos (E50, E53). Reproducir con la caché de pipelines vacía en una escena conocida y medir cuánto tardan esos pipelines. Una alternativa a evaluar es esperar el pipeline hasta un tope. |
| S3-07 · palancas | Agente | — | **Cargas de zona** (E50), cuando importen: una caché del listado de carpetas para `OpenDirectory`, y decodificar texturas en paralelo. |
| S3-05 · al final | Agente | Todo lo demás | **NRO de producción:** el ritmo de E52, la GPU y los shaders asíncronos por defecto, para lanzarlo desde hbmenu. El rendimiento se guarda en un archivo de la SD. |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 3](SPRINT-03.md) · [Plan maestro](../PLAN.md)
