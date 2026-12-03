# Sprint 7 · La etapa 2: el *renderer* de 4u-native en la Switch

**Estado al 29 de noviembre de 2026.** El [sprint 6](SPRINT-06.md#cierre-29-de-noviembre) cerró la etapa 1 de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md): el runtime de `native` corre MH4 en la consola sin imagen, y G1 da las mismas trazas que la PC (E92). Para la etapa 2, el director eligió **N2**: portar a Horizon el *renderer* de 4u-native (`khorne-hub/4u-native` `cd1b36ed`), cumpliendo los términos de su sección 7 ([auditoría](../research/4u-native-fuente.md)).

El híbrido sigue siendo la versión jugable y el NRO de producción, hasta que el nativo lo supere en la misma escena.

**Objetivo del sprint:**
- **La primera imagen:** el *renderer* de 4u-native dibujando G1 hasta el título en la consola, presentado por el `swapchain/` y el `present/` de `native` sobre la superficie VI, no por OpenGL.
- **La sección 7 cumplida desde el primer parche:** atribución, versión marcada como modificada, el nombre, la fuente.
- **La primera sesión de consola** junta esa imagen con la prueba de audio y entrada de S6-11.
- **No es objetivo todavía:** el rendimiento contra el híbrido. Primero hay que portar las mejoras de GPU (S7-05) y después medir (S7-06).

## Encargo para copiar ahora

> **Agente, en la PC: S7-05** (el director eligió A el 29 de noviembre: primero cerrar los pendientes de S7-04 y después S7-05). Los pendientes, según E99:
> - **cerrados:**
>   - los NRO recompilados con la serie completa (`artifacts/S7-04b-20261129/`);
>   - las capturas, copiadas; se abrieron 3 de las 22 imágenes, y muestran el logo de CAPCOM y el título;
>   - la lista atascada, arreglada en `0059`, con su prueba;
> - **los *underruns***: se miden en la próxima sesión de consola, sin recompilar. Es `view` con `--audio-print 300`, con y sin `--render-thread on`, y con `--audio-latency 80`.
>
> **S7-05 en marcha.** El director eligió medir en la aldea a 3× con su partida (A).
> - **Hecho en la PC:**
>   - el [mapa de las mejoras](../research/s7-05-mejoras-gpu-nativo.md), con un orden propuesto: E85, E56, E73–E75, E59, E81. Agrega la copia de las pantallas por la CPU como candidato propio del nativo;
>   - **G2**, del encendido a la aldea con el cazador quieto, automático (E100).
> - **La sesión 1 se hizo (E101, E102).**
>   - **El audio:** con 80 ms de colchón, G1 dio 0 cortes en una corrida; en la aldea a 3× no mejoró (E104).
>   - **La GPU, corregida el 30 de noviembre (E104):** en la aldea a 3×, el nativo y el híbrido gastan casi lo mismo, 32,3 contra 33,85 ms, al borde de los 33,3 de 30 cuadros/s. La primera lectura, un 41 % menos, era falsa: los tiempos de GPU del nativo en la consola van multiplicados por 1,628.
>   - **La CPU:** el juego va a 14–18 cuadros/s. El hilo del planificador está ocupado el 91 % del tiempo, y el 30 % con el *renderer* aparte, así que el límite inmediato es la CPU. Cuánto cuesta la copia de las pantallas no está medido: lo prueba la sesión 2.
> - **Agente, en la PC (el director eligió A):**
>   1. pasarle las pantallas al presentador como imágenes de la GPU, sin la copia por la CPU;
>   2. `--audio-latency 80` por defecto en Horizon.
>
>   El director decidió este orden con cifras que después se corrigieron (E104). Después de la sesión 2 se revisa, porque las mejoras de GPU del híbrido vuelven a importar a 3×.
> - **Hecho en la PC (E103):**
>   - `0060`, el audio a 80 ms;
>   - `0061`, `--screens-zero-copy`: sin la lectura de vuelta. En la comparación del subagente en la PC, la imagen es la misma, salvo el bloque de la esquina a 3×.
> - **La sesión 2 se hizo (E104),** con una corrida de cada configuración, en la aldea a 3×:
>   - **la mejor:** `--screens-zero-copy on` con `--render-thread on` y sin capturas: 23,1 cuadros/s. El director vio bien la imagen y oyó bien el audio. La misma configuración con `off` dio 17,8;
>   - **`0061` sigue apagado por defecto:** con el *renderer* en el hilo principal, el director vio fallas de imagen que no están explicadas;
>   - **el audio:** los cortes con repeticiones también ocurren sin `0061`, y los contadores no los detectan.
> - **Agente, en la PC (el 30 de noviembre, el director eligió arreglar primero las mediciones):**
>   1. **hecho en la PC (E105), falta la consola:** `0062` corrige y mide en cada corrida el período de la GPU, y registra los relojes y la CPU por segundo. `0063` graba el audio en dos puntos, cuenta eventos del DSP y trae un detector. `tools/s7_console_summary.sh` resume los registros y avisa cuando dos corridas no miden un solo cambio;
>   2. **la [sesión 3](../testing/s7-05-consola-3.md) se hizo (E106):**
>      - el factor 1,6276 queda confirmado en el nativo;
>      - nuestro *stream* entrega exactamente el audio del DSP: las repeticiones vienen de antes o de después;
>      - la falla de imagen no apareció;
>      - D2 repite C3, con 22,7 cuadros/s;
>      - **el límite es la CPU del hilo del *renderer***: 42 ms por cuadro, contra 29 de GPU;
>   3. **agente, en la PC (el 30 de noviembre, el director eligió A):**
>      - **hecho en la PC (E107), falta la consola:** `0064` deja `--render-thread on --render-queue 2 --screens-zero-copy on` por defecto en Horizon, con el NRO `view` `1d0a83de…` en `artifacts/S7-05c-20261130/`;
>      - después, perfilar la CPU del hilo del *renderer*, que tiene que bajar de 42 a menos de 33 ms por cuadro:
>        - en la PC (E108, corregida en E109), los contadores de 4u-native resultaron ser de reloj, no de CPU;
>        - **hecho en la PC (E109):** `0065` le da al NRO `--env` y las sumas de esos contadores. NRO `d52e66bd…`;
>        - **la [sesión 4](../testing/s7-05-consola-4.md) se hizo (E110):**
>          - `0064` y `0065` funcionan en la consola;
>          - el *renderer* gasta 35 ms de CPU por cuadro, más 7 de espera de la GPU;
>          - los vértices se llevan ~18 ms, y los programas de PICA se interpretan;
>          - `MH4N_GPU_FRAMES=3` no mejora;
>        - **hecho en la PC (E111), falta la consola:** los programas de PICA compilados en la biblioteca de código, con `0066`. Hay 0 diferencias contra el intérprete y los pasos bajan un 97 %. NRO `1e4ac184…`;
>        - **la [sesión 5](../testing/s7-05-consola-5.md) se hizo (E112):** los programas compilados ahorran 4,7 ms de CPU por cuadro, pero el ritmo sigue en 23, porque la espera de la GPU crece lo mismo. El *renderer* y la GPU se esperan entre sí;
>        - **las sesiones 6 a 11 (1 de diciembre; E114–E120) midieron la cadena completa:**
>          - el registro de tiempos, su lector y el tiempo de cada envío a la GPU, con `0067`–`0069`;
>          - **los cuadros duran exactamente 2 o 3 VBlanks**;
>          - una GPU más rápida sube el ritmo; una CPU más rápida, enviar antes (`0068`) o el modo de presentación, no;
>          - **sin dibujar la pantalla de abajo, la aldea a 3× va a 30,8 cuadros/s, contra 22,8** (E120). Dibujarla a 3× cuesta ~11 ms por cuadro;
>          - por el camino hubo varias lecturas equivocadas, todas corregidas en el registro: el umbral y la regla de la pasada (E116, E117), y «la GPU al 99,8 %» (E119);
>        - **agente, en la PC (el director eligió A):** la pantalla de abajo a escala 1 (`0070`, `--gpu-bottom-1x`). Es la mejora E73–E75 que este plan ya traía (la tercera del orden, con el diseño en la [sección 3.3 del mapa](../research/s7-05-mejoras-gpu-nativo.md)), y la sesión 11 hizo la prueba de campo que el diseño pedía;
>        - **la sesión 12 se hizo (E122):** con `--gpu-bottom-1x on`, la aldea a 3× va a **~29,5 cuadros/s contra 23**, y el director ve bien la pantalla de abajo;
>        - **hecho, y confirmado en la consola (E123, E124):** `0071` la enciende por defecto en Horizon cuando la pantalla de abajo se muestra a 1× o menos. **Sin opciones, la aldea a 3× va a ~29,5 cuadros/s;**
>        - **la CPU del *renderer* (31 ms, cerca del límite), para llegar a 30 parejos:**
>          - el [perfil de la PC](../research/s7-05-cpu-renderer.md) propuso cuatro recortes, y el director aprobó los tres primeros (opción A, 1 de diciembre);
>          - **hechos en la PC (E125):** `0072`–`0074` no cambian la imagen, vienen encendidos por defecto y cada uno tiene un interruptor que lo apaga. En la PC bajan la CPU del hilo un 4–5 %;
>          - **la [sesión 14](../testing/s7-05-consola-14.md) se hizo (E126),** con cuatro corridas en orden ABBA. En la consola, los tres recortes devuelven **~0,85 ms de CPU por cuadro** (31,2 → 30,4), menos de lo estimado. Las texturas (`0072`) explican ~0,5 ms. `vtx_us` sube 0,22 ms, por `0073` o `0074`, sin saber cuál. El ritmo y la imagen no cambian;
>        - **el director decidió (1 de diciembre) no medir más por ahora.** En la aldea a 3×, el nativo ya va a ~30 cuadros/s, el tope del juego, contra 28,0 del híbrido (E82). La propuesta 4, las mejoras de GPU del híbrido que faltan (E85, y las partes de E59 y E81) y la medida formal de S7-06 quedan para cuando una escena las pida;
>        - **pedido del director para la interfaz (1 de diciembre), elegido ese mismo día (A):** la pantalla principal ocupando toda la Switch, con las partes importantes de la de abajo superpuestas donde hacen falta, siguiendo a `onescreen` de 4u-native.
>          - **El estudio en la PC se hizo (E127, [nota](../research/s7-06-onescreen.md)).** La tabla del árbol sirve para el juego del director, así que no hay que generar una propia.
>          - **La mitad del juego no se activa con nuestra biblioteca de código,** porque no trae la tabla de direcciones de su versión.
>          - **Faltan tres cosas en Horizon:** que el presentador avise que la pantalla de abajo está escondida, el tacto según el diseño y una forma de traer la pantalla de abajo.
>          - **El director eligió B paso a paso** (la pantalla única como 4u-native, con los recortes).
>          - **Paso 1, hecho en la PC (E128):** `0075` reconoce la versión del juego y traduce las direcciones del puerto, y `0076` agrega el crédito de Heavenfall. G1 no se mueve. En G2, con `MH4U_SINGLE_SCREEN=1`, la lista de «Elegir personaje» pasa arriba. NRO `5d1591dd…`.
>          - **Paso 1, hecho en la consola (E129, [sesión 1](../testing/s7-06-consola-1.md), 2 de diciembre):** el NRO reconoce el juego del director (`eur_v110`) y, con `--set 0:single_screen=on`, la lista de «Elegir personaje» y la de misiones salen en la pantalla grande. Los parpadeos de R1 eran la caché de *pipelines* fría (R3, con la caché caliente: 0 compilaciones y 0 parpadeos). **El costo de la opción**, igual en R1 y R3: «Elegir personaje» a ~50 cuadros/s (60 sin ella) y la lista de misiones a 25 (GPU 30 ms). El director decidió (1 de diciembre) que `bow_aim` quede **apagada por defecto**; hasta su parche se apaga con `--set 0:bow_aim=off`. Las opciones del puerto se pasan con `--set`, no con `--env` (que sólo acepta `MH4N_`);
>          - **después:** el paso 2 (esconder la de abajo y el tacto según el diseño), el 3 (`--onescreen` y el gesto de la esquina) y el 4 (los recortes). Pendientes que dejó la sesión 1: `bow_aim` apagada por defecto en un parche; que las salidas tempranas de `switch_entry.cpp` cierren el socket (sospecha del cierre de Atmosphère del primer intento, sin confirmar hasta ver su informe); y el costo de la opción en la lista de misiones;
>          - **Paso 2, hecho en la PC (E130, 2 de diciembre; el director eligió A):** `0077` deja `bow_aim` apagada por defecto; `0078` hace que las salidas tempranas cierren el socket; `0079` hace que el presentador diga que la de abajo está escondida con `--layout single`, y el *renderer* deja de dibujarla; `0080` lleva el tacto por la disposición (arregla «Large top»). G1 no se mueve. NRO `626fc3de…`. Falta la [sesión 2](../testing/s7-06-consola-2.md): el tacto en la aldea (A), la pantalla única con la de abajo escondida y la lista de misiones contra los ~30 ms de E129 (B), y, si hace falta, el discriminante del error de Atmosphère (C1 con el NRO viejo, C2 con el nuevo);
>          - **Paso 2, hecho en la consola (E131, [sesión 2](../testing/s7-06-consola-2.md), 2 de diciembre):** el tacto cae donde se ve en «Large top», la pantalla grande no responde y `bow_aim` arranca apagada. Con `single`, la de abajo deja de dibujarse: en la aldea, la CPU de los dibujos que pasan por el *geometry shader* baja de ~3,7 a ~0,6 ms por cuadro, y la GPU de ~18 a ~16,9 ms. La lista de misiones sigue a 25 cuadros/s, y **es pesada de por sí** (corrige E129): sin la pantalla única va a ~27, con ~740 dibujos por la CPU por cuadro. Con `single` no se ven el «PULSA A» ni las ayudas, que estaban abajo; volver con B se entiende solo. C (el error de Atmosphère) queda en suspenso hasta ver el informe de la sesión 1;
>          - **Paso 2b, pedido por el director (2 de diciembre, A): la pantalla ancha.** Es la opción de 4u-native `widescreen = 16:9` + `wide_render = 1` + `hud_edges = 1`: dibuja la de arriba más ancha (~424×240, 1272×720 a 3×) y abre el campo de visión, sin estirar la imagen. Falta que `horizon_display` tome el ancho que pide el juego y una forma válida en Horizon de encenderla; **hecho en la PC (E132):** `0081` hace que el diseño use el ancho real de la imagen (424, no los 427 que avisa el juego), y `0082` hace que `--env` acepte también nombres `MH4U_`, porque `widescreen` y `wide_render` no se pueden pasar con `--set`. En la PC, la de arriba mide 1272×720, la aldea muestra más escenario sin estirarse, y G1 no se mueve. NRO `2967b8e5…`. Apagada por defecto. Falta la [sesión 3](../testing/s7-06-consola-3.md);
>          - **Paso 2b, hecho en la consola (E133, [sesión 3](../testing/s7-06-consola-3.md), 2 de diciembre):** la imagen llena el panel sin deformarse; el título y «Elegir personaje» quedan centrados; en la cacería, el HUD queda en los bordes sin cortes. Cuesta ~1,2–1,3 ms de GPU por cuadro: la aldea sigue a 31 cuadros/s, y la lista de misiones baja de 24,9 a 24,3. Los parpadeos de la cacería son la caché fría, una vez por zona. Sigue apagada por defecto hasta que el director decida. **Queda abierta una línea fina arriba de la imagen**, que ya estaba sin la pantalla ancha: la primera fila del 3DS muestra el color del borde de abajo, y ya sale así en la captura del *renderer*, antes del presentador. Se investiga en la PC;
>          - **La línea de arriba, hecho en la PC (E134, [ADR 006](../decisions/ADR-006-lectura-de-pantalla-desde-arriba.md); el director eligió A):** la causa es la lectura del *renderer* por software de Azahar, que 4u-native copió a propósito: cada columna se leía corrida un píxel, así que la fila 0 mostraba la base de la columna vecina. `0083` corrige lo que se muestra, a 1× y a N×, y deja la lectura de Azahar sólo para comparar capturas. En la PC, la imagen sube exactamente una fila del 3DS y la línea desaparece. G1 no se mueve. NRO `8508b16b…`. **Hecho en la consola (E135, [sesión 4](../testing/s7-06-consola-4.md)):** la línea ya no está en ninguna de las dos pantallas, el tacto no cambia y el ritmo tampoco. Quedan abiertos un corte de ~2 s y un error del infrarrojo que salieron una vez en L1;
>          - **La pantalla ancha por defecto con `--layout single`, hecho en la PC (E136, `0084`; el director dijo que sí el 2 de diciembre):** se apaga con `--env MH4U_WIDE_RENDER=0`. NRO `344d36a8…`. **Vista en la consola (E137, [sesión 5](../testing/s7-06-consola-5.md)):** sale la línea por defecto y la de arriba se dibuja a 424×240;
>          - **Los negros de la caché fría, diagnosticados (2 de diciembre):** el *shader* genérico existe pero viene apagado por defecto, así que el dibujo cuya clave se está compilando se saltea; la imagen anterior se sostiene sólo 50 ms, y cada clave tarda entre 20 y 975 ms en la consola. Además, el compilador parece quedarse sin CPU: en Horizon no se le baja la prioridad y compite con el juego. El director eligió primero B (contadores, la prioridad del compilador y un segundo hilo), y después lo cambió por probar en la consola el *shader* genérico que ya existe y estudiar un paquete precalentado. B queda en espera;
>          - **El *shader* genérico en zonas nuevas, hecho en la consola (E137, [sesión 5](../testing/s7-06-consola-5.md), 2 de diciembre):** con `MH4N_PIPELINE_FALLBACK=8`, los dibujos salteados por tramo de 20 s bajan de 6000–18000 a 335, 124, 34 y 2. El precio son tirones cortos al entrar a una zona: hay 29 segundos por debajo de 25 cuadros/s, contra 5, y un cuadro de 927 ms. El audio no cambia. El director no vio negros, no encontró tirones exagerados y eligió A: `0085` lo enciende por defecto en Horizon; **hecho en la PC (E138)**, NRO `7b3d543b…`, se apaga con `--env MH4N_PIPELINE_FALLBACK=0`. El paquete precalentado lo arma el director jugando, copiando `switch/mh4g/native/cache/` a la PC; queda privado y fuera de Git;
>          - **Suavizar la imagen, medido en la PC (E139–E141, 2 y 3 de diciembre):**
>            - lo borroso es la resolución de las texturas, no el aliasing; el *renderer* no tiene antialiasing y la bandera del juego no cambia ni un píxel;
>            - un paquete HD de la comunidad, que aportó el director y es privado, coincide con el juego: más detalle en objetos y armaduras, nada en el suelo de la aldea;
>            - **el director eligió A1 a 3×:** `0086` convierte el paquete a la mitad con un tope de 2048, y `0087` hace que el *renderer* lea el archivo único en BC7 (1,4 GiB, 24 MB de GPU en la aldea);
>            - los *mipmaps* no se usan todavía;
>            - NRO `6e3996c5…`. **La [sesión 6](../testing/s7-06-consola-6.md) (E142):** confirma `0085`, pero con el paquete la GPU se pierde en la primera textura HD de 2048×2048, con un fallo de MMU;
>            - **E143:** en la PC no se reproduce, ni con validación. `0088` cierra un error real: la imagen cambiada podía liberarse antes de que la GPU la leyera. `0089` agrega dos interruptores de diagnóstico. NRO `15583c98…`. **La [sesión 7](../testing/s7-06-consola-7.md) (E144):** sin fallos en 301 s, así que `0088` alcanza; el director ve una mejora notable, pero granulado en superficies lejanas y los íconos de botones de Xbox;
>            - **E145, el director eligió A:** `0090` deja fuera la carpeta de Xbox al convertir (la hoja pasa a la variante de 3DS; las entradas siguen siendo 31.142), y `0091` usa los *mipmaps* de las HD, con `MH4N_HD_MIPS=0` y `MH4N_HD_ANISO=<n>`. En la PC baja el titileo lejano (0,48 → 0,30) a cambio de algo de nitidez, y no hay claves nuevas. NRO `d2258fae…`. Falta la [sesión 8](../testing/s7-06-consola-8.md);
>   4. **director, cuando pueda:** escuchar `village_game.wav` en los cuatro lugares de E106;
>   5. abiertos: por qué D1 presentó 58 cuadros por segundo y C2b 20, con las mismas opciones; y la falla de imagen de C2.
> - **Regla de medición:** el audio y el ritmo se miden sin `--shots`.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S7-01 · hecha (E93): la serie rebasada en `patches-mh4n/`; 62 módulos sin avisos; G1 determinista con los hashes de E92 ([receta](../platform/native-switch-build-mh4n.md)) | Agente | S6-12 | **La base nueva del árbol:** el `mh4n/` de 4u-native `cd1b36ed`, con nuestra serie (`0001`–`0043`) rebasada encima en una carpeta propia de parches. La serie sobre `native` `4115c4e` se conserva como la referencia de la etapa 1. Lleva el aviso de la sección 7 en el README de esa carpeta y en la cabecera de cada parche que toque código de khorne-hub. Criterio: los módulos y el *runner* compilan para Horizon sin avisos, y G1 determinista sin imagen sobre la base nueva da en la PC los hashes de E92, o se explica la diferencia. |
| S7-02 · hecha en la PC (E94): el título se dibuja con el *renderer* nativo (lavapipe); el NRO `view` está listo y falta la consola | Agente | S7-01 | **La primera imagen:** el *renderer* de 4u-native como GPU del runtime en Horizon. Presenta por el `swapchain/` y el `present/` de `native` sobre VI con NXVK, compila los *shaders* con glslang y deja de lado lo de teléfono y PC (OpenGL, FSR 1, generación de cuadros). Guarda capturas en la SD como respaldo, y al arrancar imprime los créditos que pide la sección 7. Criterio: un NRO que en la PC compila y enlaza sin avisos, con un guion de consola para que el título se vea en la pantalla y quede en las capturas. |
| S7-03 · en parte: el README con la lista, `ADDITIONAL-TERMS` copiado, los créditos al arrancar y el nombre «MH4 Genesis (modified)»; falta la página de créditos cuando haya interfaz | Agente | S6-12 | **La sección 7 en la práctica:**<br>• los créditos con khorne-hub y su página oficial, al arrancar y, cuando haya interfaz, en una página de créditos;<br>• la versión marcada como modificada en el nombre y en los créditos;<br>• no usar el nombre "4u-native";<br>• `ADDITIONAL-TERMS` y la fuente completa si algún día se distribuye.<br>Criterio: una lista de cumplimiento en el README de los parches, revisada contra el texto de `ADDITIONAL-TERMS`. |
| S7-04 · hecha en la consola (E95–E98): G1 con los hashes de E92; S6-11 (el audio con 3 *underruns* en las cargas, la entrada completa); **el título en el panel, «perfecto» para el director**, con 1–2 ms de GPU a 1× sin corregir (E104). Hubo cuatro fallas que sólo da la consola, arregladas en `0036`, `0056`, `0057` y `0058` ([troubleshooting](../troubleshooting/horizon-cierre-sin-volcado-2168-0001.md)) | Director + agente | S6-11, S7-02 | **Una sola sesión de consola:**<br>• S6-11: la música del título ~100 s sin cortes, cada botón y la pantalla táctil, y G1 determinista como control ([guion](../testing/s6-11-audio-entrada.md));<br>• la primera imagen: G1 hasta el título con el *renderer*.<br>Criterio: los contadores de audio sin cortes, el volcado de entrada siguiendo cada botón, los hashes de E92 en el control, y el título en la pantalla y en las capturas. |
| S7-05 · después de S7-04 | Agente + director | S7-04 | **Las mejoras de GPU del híbrido, en el *renderer* nativo,** de a una y con A/B: `fmulz` (E56), las normales por vectores (E59; 4u-native tiene un equivalente parcial), la lectura en el lugar de la retroalimentación (E81), el color del TEV sin redondeo por etapa (E85) y la pantalla de abajo a escala 1 (E73–E75). Criterio: menos GPU por cuadro en cada A/B, con la imagen igual. |
| S7-06 · después de S7-05 | Agente + director | S7-05 | **La medida contra el híbrido:** la aldea a 3× y 461 MHz, con el mismo criterio que E82 y E86. Después, la interfaz de una pantalla (`onescreen` de 4u-native, con su tabla generada en local). |

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 6](SPRINT-06.md) · [Plan maestro](../PLAN.md)
