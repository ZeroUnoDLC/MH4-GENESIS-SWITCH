# ADR 004 · Ruta: cerrar el híbrido, interfaz de una pantalla y después el runtime nativo

**Estado:** aceptada por el director el 2026-11-28, como secuencia: primero **A** (cerrar el sprint 5 en el híbrido y hacer la interfaz de una pantalla en él), después **C** (portar a la Switch el runtime nativo). La parte C es una dirección, no un encargo: cambia el dueño de los servicios del sistema, así que antes de empezarla se escala al arquitecto (AGENTS.md, punto 6) con alternativas, costo y una prueba que la distinga. **Revisada el mismo día: C se adelanta** (ver la revisión al final).

**Contexto.** Al cierre del sprint 5, el híbrido llega a 3× al borde de la meta con la GPU a 460 MHz (E82). Desde entonces tiene ~4 ms menos por cuadro en las escenas pesadas (E85). El director preguntó si mudarse a un runtime nativo, como 4u-native, daría más rendimiento. También quiere una interfaz que no dependa de las dos pantallas de la 3DS, como la de 4u-native.

**Evidencia.**

| Fuente | Lo que muestra |
|---|---|
| E78, 3× en la aldea a 307 MHz | La GPU por cuadro, ~49 ms: la pasada principal ~38 ms (78 %), las pasadas con borde y la de abajo ~3 ms, el resto ~8 ms. De ese resto, ~2,4 ms eran las copias de retroalimentación que E81 quitó. |
| E82, E83, E84 | A 3× la GPU está ocupada ~99 %. Los *shaders* del mundo con iluminación tienen 300–630 instrucciones por píxel. El costo es la cantidad de instrucciones (E84), no la emulación. |
| E66, E67 (S4-07) | En la laptop del director, Azahar y 4u-native cuestan parecido, sin una ventaja estable de 1,5×. La medición no es concluyente para la GPU: el reloj no estaba fijo y Azahar no llegaba a cargarla. |
| `docs/research/4u-native.md`, `ADDITIONAL-TERMS` | El runtime de 4u-native (`mh4n/`) viene de la rama `native` de MH4UltimateDC, bajo GPL-3.0. Lo que agregó khorne-hub permite copiar con los términos de la sección 7: atribución, marcar la versión modificada y no usar el nombre "4u-native". Corre en Android y PC, no en la Switch. |
| `README.md` de 4u-native | Su modo de una pantalla lo dibuja el propio juego, con una modificación de su código basada en Heavenfall. La pantalla táctil se dibuja en una esquina, y algunos recortes de ella se componen sobre la de arriba. Nada de eso depende de su renderer. |

**Análisis de rendimiento.**
- Un renderer nativo recibe los mismos comandos de la PICA: tiene que dibujar la misma geometría con la misma iluminación por píxel. Puede ahorrar el sobrecosto de emulación que queda en la GPU (~3–4 ms a 3× y 307 MHz), más lo que sus *shaders* sean más eficientes, que no está medido.
- El techo optimista es ~20 % de la GPU por cuadro, del orden de una palanca de resolución, no un salto de varias veces.
- La ventaja grande de un nativo es la CPU por dibujo. A 3× y 30 cuadros por segundo no es el límite; lo sería para 60 cuadros por segundo o a 2×, donde E74 vio al hilo de la GPU como límite.

**Alternativas.**
- **A, elegida primero: seguir en el híbrido.** Cerrar el sprint 5: confirmar 3×, corregir S4-05, la medida S5-05 y el NRO de producción. Después, la interfaz de una pantalla en el híbrido con tres piezas: los menús táctiles dibujados arriba por el juego (*hooks*, reimplementando la idea de Heavenfall o aplicando el parche al código antes de recompilarlo), la pantalla táctil en una esquina (el presentador de Dekopon) y recortes de la pantalla de abajo compuestos sobre la de arriba.
- **B: la prueba que S4-07 dejó pendiente.** Reloj de la GPU fijo (`nvidia-smi -lgc`) y la aldea a 6× sin tope. No se hace ahora; queda como la prueba que distingue antes de C.
- **C, elegida después: portar el runtime nativo a la Switch.** Una capa de plataforma para Horizon: video sobre NVK, audio, entrada, archivos y red. Semanas a meses. Se toma el runtime de la rama `native` de MH4UltimateDC; lo que sólo exista en 4u-native se reimplementa o se cumplen sus términos.

**Decisión.** A ahora y C después, en ese orden. Mientras tanto, cada hallazgo de rendimiento se mide en el híbrido, como en los sprints 4 y 5.

**Condiciones de revisión.**
1. Antes de empezar C, la prueba B (o una equivalente en la consola) tiene que mostrar a qué parte de la GPU por cuadro llegaría un runtime nativo. Si la diferencia es menor que la de una palanca disponible en el híbrido, C se replantea.
2. Si la meta pasa a ser 60 cuadros por segundo, la CPU por dibujo vuelve a contar, y C gana peso.
3. Si la interfaz de una pantalla choca en el híbrido con algo que sólo un runtime nativo resuelve, se adelanta C.

## Revisión del 2026-11-28: C se adelanta

**Decisión del director.** Después del NRO de producción (E86), el director cierra el sprint 5 y pasa al port nativo. No se hace la interfaz de una pantalla en el híbrido: pasa al runtime nativo. La decisión no se apoya en una medición nueva. Lo pendiente del híbrido queda anotado en el [cierre del sprint 5](../roadmap/SPRINT-05.md#cierre-28-de-noviembre).

**Lo que sigue en pie.**
- C cambia el dueño de los servicios del sistema. Por eso su primera tarea es escalarla al arquitecto (AGENTS.md, punto 6) con alternativas concretas, el costo observado (E66, E67, E82–E86) y la prueba que distingue.
- La condición 1 no se cumplió antes de adelantar C. La prueba B, o una equivalente en la consola, sigue siendo la primera medición. Su resultado se presenta al director y al arquitecto antes de escribir la capa de plataforma para Horizon.
- El runtime se toma de la rama `native` de MH4UltimateDC (`upstream/MH4UltimateDC-native`, revisión `4115c4e` del 6 de noviembre). Lo que sólo exista en 4u-native se reimplementa, o se cumplen los términos de su sección 7. El nuevo ADR del port registra la escalada: es [ADR-005](ADR-005-port-runtime-nativo-horizon.md). El director la aceptó el mismo día salteando la prueba B, así que la condición 1 queda sin evaluar.
