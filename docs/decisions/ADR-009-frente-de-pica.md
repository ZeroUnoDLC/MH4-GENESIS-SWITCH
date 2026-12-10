# ADR 009 · Un frente de PICA que decodifique y corra la ruta de la CPU por adelantado, para 2× a 60

**Estado:** aceptada por el director el 2026-12-07 (opción A con los recortes de C, con el diseño de abajo), después de la [sesión 10](../testing/s7-07-consola-10.md) ([E185](../EXPERIMENTOS.md)) y de revisar las bases y los emuladores. Se construye en el undécimo bloque de S7-07, apagada por defecto. La condición de revisión está al final.

**Nota del 8 de diciembre (undécimo bloque, [E186](../EXPERIMENTOS.md)).** Construido, apagado por defecto. Cuatro cosas respecto del diseño:
- **La pantalla táctil oculta.** El *renderer* se salta sus dibujos, pero el código del autor los corría igual en el frente. Ahora el frente decide qué turnos se dejan fuera y el *renderer* sigue esa decisión, así que no pueden decidir distinto. Es nuestro cambio más grande al código del autor (punto 4).
- **No hay `alt:<cuadros>`** (punto 6). El frente va hasta dos cuadros adelante, y cambiarlo en marcha pediría pasar el estado interno del decodificador de un hilo al otro. La sesión lleva dos arranques en frío.
- **La prueba de la imagen** usa el modo de prueba del autor (`MH4N_PICA_AHEAD_SYNC=1`), sin el hilo del *renderer*. Con ese hilo, las capturas no se repiten entre corridas ni con el frente apagado.
- **La cuenta queda en ~18 ms** (~55 cuadros/s). En la PC, repetir los dibujos cuesta lo que se ahorra al no leer las listas, así que sólo queda la ruta de la CPU.

**Nota del 8 de diciembre ([sesión 11](../testing/s7-07-consola-11.md), [E187](../EXPERIMENTOS.md)).** **Se cumplen las condiciones:** a 2× en el campo, `render_cpu` baja 4,6 ms, ninguna escena pierde cuadros/s y el director vio la imagen bien. El bloque siguiente deja el frente encendido por defecto en Horizon (punto 6). Con los recortes, 2× va a ~50 cuadros/s. Lo que más falta para 60 es la espera del *renderer* al frente, ~3,4 ms por cuadro, con más de medio núcleo libre entre el 0 y el 1. El punto 7 pedía la misma prioridad que el *renderer*, y en Horizon eso puede ser justamente el problema: hay que medirlo.

**Nota del 8 de diciembre (duodécimo bloque, [E188](../EXPERIMENTOS.md)).** El frente queda **encendido por defecto en Horizon** cuando anda el hilo del *renderer* (`0143`). `MH4N_PICA_AHEAD=0` lo apaga. **La prioridad no era el problema.** En la sesión 11, mientras lee una lista, el frente gasta lo mismo en reloj que en CPU (7,22 ms por cuadro), así que nadie le quitaba el núcleo. Además, Horizon turna cada 10 ms los hilos de prioridad 59. **La espera venía de entregar la lista entera al final.** Ahora el frente entrega tandas de 32 dibujos (`0144`), y `MH4N_PICA_CHUNK=0` vuelve a la lista entera. El punto 7 queda como está: `MH4N_PICA_PLACE` (`0148`) sólo prueba otra prioridad y otros núcleos, y viene apagado. Lo mide la [sesión 12](../testing/s7-07-consola-12.md).

**Nota del 9 de diciembre ([sesión 12](../testing/s7-07-consola-12.md), [E189](../EXPERIMENTOS.md)).** Con las tandas, la espera del *renderer* al frente baja de 2,69 a 0,02 ms por cuadro, y 2× en el campo va a 58 cuadros/s sin sondas. El frente pasa el 59 % del tiempo esperando trabajo. Mover los hilos suma poco (+0,9 cuadros/s en una escena), así que el punto 7 queda como está.

**Contexto.**
- La meta de S7-07 es 2× a 60 cuadros/s en portátil, con la CPU a 1020 MHz. Con el segundo hilo de grabación ([ADR-008](ADR-008-segundo-hilo-de-grabacion.md)) encendido, 2× en el campo va a 42–44 cuadros/s. El hilo del *renderer* gasta **~21,5 ms por cuadro** y 60 pide 16,7: **faltan ~5 ms**.
- Las dos piezas más grandes de ese hilo en el campo, según E185:
  - **la ruta de la CPU, 3,3 ms**: los dibujos con *geometry shader* corren en la CPU el programa de vértices y el de geometría de la PICA, arman los triángulos y los suben. En el campo son partículas: un dibujo de ~206 puntos (1,4 ms) y ~36 chicos;
  - **el hueco entre dibujos, 2,2 ms**: lo que pasa entre un dibujo y el siguiente, sobre todo leer las listas de comandos y escribir los registros de la PICA.
- Las dos van en orden, porque cada dibujo depende del estado que dejó el anterior. **Pero no tienen que ir en el hilo del *renderer*:** sólo necesitan las listas de comandos y la memoria del juego, que ya están cuando el juego entrega la lista.
- **El *geometry shader* no puede ir a la GPU.** La unidad de geometría de la PICA guarda su estado entre corridas (temporales, códigos de condición, los dos bancos de salida, `b15` y los 3 vértices del emisor). Citra lo tradujo a GLSL en 2018 suponiendo que no guardaba nada. **Lo sacó en 2019 porque era «menos exacto y además más lento»** ([informe de Citra de 2020](https://citra.azahar-emu.org/entry/citra-progress-report-2020-q2/)). Hoy Azahar y 4u-native corren esos dibujos en la CPU, como nosotros.

**Alternativas.**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A** | **Traer el frente de PICA de 4u-native** (`381d0f07`, 1.0.2.6). Un hilo `mh4n-pica` corre su propio procesador de comandos sobre cada lista, en orden y por adelantado. Con `MH4N_PICA_AHEAD_CPU` corre también toda la ruta de la CPU. El *renderer* recibe cada dibujo ya decodificado y sus triángulos | **Ya existe:** lo escribió el autor de nuestra base, con sus pruebas. Es la única opción que puede sacar ~5 ms del *renderer*: la ruta de la CPU entera y buena parte del hueco. Hay núcleo libre | Es grande. Toca las mismas zonas que nuestros parches (`native_gpu.cpp`, la ruta de la CPU, el hilo de grabación). **El autor lo dejó apagado**, porque en un teléfono (Moto g06) perdía 1,5–5 cuadros/s. **Nunca se midió en una Switch.** Suma un tercer hilo ocupado |
| B | Lo nuestro sobre el *geometry shader*. Un análisis al compilar prueba qué programas no leen nada de la corrida anterior. Con eso, el dibujo grande de partículas se reparte en otro núcleo, y la salida de los dibujos chicos se guarda según las entradas que de verdad leen | Riesgo bajo. Ataca el costo de la ruta de la CPU, no sólo dónde corre | ~1,3 ms. No llega a 60. Ningún emulador lo hizo: hay que construirlo y validarlo |
| C | Sólo los recortes chicos de 4u-native y de xx-native: el índice de objetivos, la tabla de *pipelines* listas, menos chequeos por dibujo, el borrado por páginas en el cuarto de reutilización | Riesgo bajo, mismos bytes, cada uno con su interruptor | ~1–2 ms (estimado). No llega a 60 |
| D | El *geometry shader* en la GPU, traducido como hizo Citra | La GPU tiene margen a 2× | Citra lo probó y lo sacó: menos exacto y más lento. Habría que juntar el programa de vértices con el de geometría, y los datos de entrada están en los uniformes |
| E | Aceptar 2× a ~43 cuadros/s | Nada que hacer | No cumple la meta. En una pantalla de 60 Hz, 43 cuadros/s no van parejos |

**Evidencia.**
- **Lo que cuesta en la consola** ([E185](../EXPERIMENTOS.md), 2× en el campo, ms por cuadro): `render_cpu` 21,5; los vértices 7,2, con 3,3 de la ruta de la CPU; el hueco entre dibujos 2,2.
- **Hay núcleo libre.** Los hilos del *host* comparten los núcleos 0 y 1; el núcleo 2 es del planificador del juego ([ADR-008](ADR-008-segundo-hilo-de-grabacion.md)). En E181, los núcleos 0 y 1 sumaban ~100 % de un núcleo, y con el hilo de grabación ~105 % ([E183](../EXPERIMENTOS.md)). En la sesión 10, el giro de la espera le sumó al hilo de grabación ~40 % de un núcleo **sin bajar un cuadro/s** ([E185](../EXPERIMENTOS.md)).
- **Lo que vio el autor:** en el Moto g06 el frente perdía cuadros porque el sistema mandaba el *renderer* a los núcleos chicos más seguido. **La Switch no tiene núcleos chicos:** los cuatro son A57 iguales, y nuestros hilos están atados a los núcleos 0 y 1.
- **La cuenta para 2× en el campo:** 21,5 − 3,3 (la ruta de la CPU) − ~1–2 (la parte del hueco que es decodificar) + ~0,3–0,8 (rearmar el estado de cada dibujo: ~3 KB por dibujo) = **~17–18 ms**. Con los recortes de C, ~16–17: en el umbral de 60. Son estimaciones; los ms los da la consola.
- **En las bases no hay nada mejor:** Dekopon, Azahar, gu-native y nxvk no traen nada para la ruta de la CPU. xx-native, la hermana de 4u-native para MHXX, trae los recortes chicos de C.

**Decisión.** La opción **A**, con los recortes de **C** en el mismo bloque. Se construye así:

1. **Qué se mueve al hilo `mh4n-pica`:** leer las listas de comandos, escribir los registros de la PICA en orden y, con `MH4N_PICA_AHEAD_CPU`, la ruta de la CPU entera: los programas de vértices y de geometría, el armado de los triángulos y su lote.
2. **Qué se queda en el *renderer*:** para cada dibujo, copia el estado ya decodificado a un espejo y llama al `Draw` de siempre. Desde ahí hace lo de hoy: carga los vértices, elige las texturas y el *pipeline*, escribe en los anillos y le pasa el dibujo al hilo de grabación.
3. **Las escrituras en la memoria del juego** (las copias DMA de GX, los rellenos y las transferencias) **y las interrupciones** van en el mismo orden que hoy, con el mecanismo del autor (`PushWrite`, `WriteDone`, `WaitWrites`).
4. **Se trae el código del autor tal cual**, con sus nombres, y se adapta a nuestros parches. Así lo que el autor cambie después se puede volver a traer. Cada parche lleva el aviso de la sección 7, como los demás.
5. **Lo que se mide no se pierde:** el desglose suma una línea del frente, con su CPU por cuadro, la decodificación, la ruta de la CPU y las esperas entre los dos hilos. Nuestras sondas de la ruta de la CPU (`0124`, `0132`) pasan al hilo del frente.
6. **Interruptor:** `MH4N_PICA_AHEAD=1` (el nombre del autor), **apagado por defecto** hasta que la consola muestre que la imagen es la misma y que gana. Si el frente se puede prender y apagar entre dos listas, con su fila vacía, lleva el modo `alt:<cuadros>` como `MH4N_RECORD_THREAD`, para comparar en una corrida. Si no, la sesión lleva dos arranques en frío.
7. **El hilo:** con nombre (`mh4n-pica`), fuera del núcleo 2, con la misma prioridad que el *renderer*.

**Cómo se prueba.**
- **En la PC:**
  - las pruebas del autor, más las nuestras, escritas antes y vistas fallar. La que distingue: con el frente encendido, cada dibujo llega al `Draw` con el mismo estado y los mismos triángulos que con el frente apagado;
  - las puertas de siempre con el interruptor encendido: G1, 3× con el menú cerrado 52/52 (encendido, apagado, y con el camino de la consola forzado más el verificador de los anillos), y los cambios en caliente 52/52;
  - el detector de choques entre hilos, con los tres hilos andando, sin avisos nuestros.
- **En la consola**, en una sesión:
  - la aldea a 3× y el campo a 2×, con el frente apagado y encendido;
  - lo que se mira: `render_cpu`, la CPU del frente y la del hilo de grabación, los núcleos, los cuadros/s y la imagen.

**Condición de revisión.** Volver a decidir si pasa cualquiera de estas cosas:
1. En la consola, a 2× en el campo, el *renderer* baja **menos de 3 ms**: rearmar el estado se come lo que gana, y se pasa a B.
2. Los cuadros/s bajan en alguna escena con el frente encendido, como en el teléfono del autor: los tres hilos no entran en dos núcleos.
3. Aparece un error de imagen que no se puede aislar en un bloque.
4. B y C solos llevan 2× a 60.
