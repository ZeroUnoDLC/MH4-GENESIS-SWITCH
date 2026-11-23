# ADR 002 · Sincronización de la GPU asíncrona en el híbrido

**Estado:** aceptada por el director el 2026-11-22, con el diseño de coherencia C1 reforzado (elegido frente a C2 tras comparar su ganancia y su riesgo). **Implementada y verificada** el 2026-11-23 (E37–E41). Las condiciones de revisión siguen vigentes, y la primera pelea contra un monstruo queda como prueba pendiente de escena nueva.

**Contexto.** En la aldea, la escena de referencia ([ficha](../performance/aldea.md)), el híbrido no llega a tiempo real con la configuración por defecto de Dekopon. Las causas, medidas entre E28 y E36, son tres:

1. Con la GPU síncrona, la emulación de la GPU (PICA y Vulkan) corre en el mismo hilo que el juego y ocupa 20,2 ms de cada VBlank (E36).
2. Con la GPU asíncrona de Dekopon, el hilo de emulación vacía la cola entera del hilo de GPU en cada lectura de la CPU sobre una página marcada por la caché del rasterizador (`GPU::FlushRegion` → `SyncGpuThread`). Lo hace antes de comprobar si hay algo que descargar (E30, E35).
3. En cada VBlank sin cuadro nuevo, con «Skip Duplicate Frames» (activado por defecto), `RendererVulkan::SwapBuffers` llama a `scheduler.Finish()`, que envía el trabajo y espera a que la GPU termine todo (E33). En los cuadros que sí se presentan sólo se envía (`Flush`).

Con los tres resueltos de forma experimental (E34), la aldea pasa de 20 a 31 FPS, con la emulación a velocidad completa y sin errores gráficos a la vista. Los experimentos son interruptores del build del perfilador, y uno de ellos (`--flush-no-wait`) es incorrecto en general.

**Decisión.** Tres cambios definitivos, que no dependen del perfilador, en un parche nuevo de Dekopon (`0006`) y en `mh4g_runtime`. Se aplican y se verifican en este orden, uno por corrida:

1. **`Flush` en los VBlanks sin cuadro nuevo** (verificado en E37). `RendererVulkan::SwapBuffers` envía con `scheduler.Flush()` en lugar de `scheduler.Finish()` cuando no presenta. Es lo que ya hace el camino que presenta, y lo que hace el renderer OpenGL del mismo cambio de Azahar, que no espera en los cuadros que no dibuja. El PR que introdujo el `Finish` (Azahar #1867, commit `8c4e8b77b`) no explica por qué espera. Un mantenedor dejó dicho en él que «the underlying scheduling issue still needs to be resolved».
2. **GPU asíncrona activada para el juego** (verificado en E39 y E40). `mh4g_runtime` la enciende antes de `System::Load` y devuelve el valor del usuario al crearse la GPU, como hace hoy `--async-gpu` (S2-16), sin tocar `config.ini`. `--sync-gpu` la desactiva para comparar.
3. **Coherencia: `FlushRegion` sólo espera si la lectura toca memoria que la GPU escribió** (alternativa C1 reforzada; verificado en E39). Cada vez que la caché del rasterizador marca una zona como escrita por la GPU (`InvalidateRegion` con dueño, el único punto por el que pasan dibujos, rellenos, copias y transferencias), el hilo de GPU la añade a un conjunto de intervalos protegido por un cerrojo. El refuerzo: los destinos de los comandos de GSP (transferencias, rellenos y copias) se añaden ya en el hilo de emulación al encolarlos, porque ahí se decodifican, sin esperar a que el hilo de GPU los procese. El conjunto sólo crece. Con la GPU asíncrona ocupada, si el rango leído no corta ese conjunto, `FlushRegion` no vacía la cola ni vacía la caché: no hay nada que descargar, porque las zonas sucias son un subconjunto del conjunto publicado. Si lo corta, o si el hilo de GPU está parado, sigue el camino actual. `FlushAndInvalidateRegion`, `ReadReg` y la GPU síncrona no cambian.

**Por qué la coherencia sigue siendo correcta.** Una zona se publica cuando el hilo de GPU procesa el comando que la escribe, antes de señalar la interrupción de fin (P3D, PSC o PPF). Los destinos de GSP se publican antes todavía, al encolar. En el hardware, un programa sólo puede leer lo que produjo la GPU después de esa interrupción. Si lo hace, la zona ya está publicada, y la lectura espera y descarga como hoy. Un programa que leyera la salida de la GPU sin esperar su interrupción ya tendría una carrera en el hardware real. El único caso que depende de esa regla es la primera escritura de la GPU en un destino de render nuevo. Como el conjunto sólo crece, y los destinos de render se repiten cuadro a cuadro, ese caso queda cubierto desde el primer cuadro.

**Evidencia.**

| Experimento | Resultado |
|---|---|
| E28 | Con la GPU síncrona, los ~10 ms de GPU de la escena del barco son trabajo de CPU en el hilo de emulación. La GPU real casi no hace esperar. |
| E29 | Con la GPU asíncrona, ese trabajo pasa a otro hilo, pero el de emulación lo espera 10,1 ms por cuadro. |
| E30 | Todas esas esperas son lecturas de 4 bytes del juego (`FlushRegion`). Ninguna descarga datos de la GPU. |
| E31 | Sin esas esperas (experimento), la emulación pasa del 69 % al 92 %. |
| E33 | Marcas de tiempo de Vulkan: en la aldea, la GPU real trabaja ~15 ms por cuadro y está ociosa el 70 % del tiempo. Toda espera bloqueante a la GPU viene de `Finish` en los VBlanks repetidos. |
| E34 | Con los tres interruptores, la aldea pasa de 20 a 31 FPS con la emulación al 105 %. |
| E35 | Sin el de coherencia, la aldea cae a 26 FPS con la emulación al 44 %. |
| E36 | Con la GPU síncrona y `Flush`, la aldea va a 27,6 FPS con la emulación al 46 %. |

En ninguna corrida de la escena del barco ni de la aldea (E28–E36) aparece una descarga de superficies (`RasterizerCache/DownloadSurface`).

**Alternativas para la coherencia.**
- **C1 reforzada, elegida: conjunto publicado por el hilo de GPU, más los destinos de GSP al encolar.** Se engancha en el único punto que marca escrituras de la GPU y reutiliza lo que la caché ya sabe. Ningún diseño correcto puede esperar menos que E34, que saltó todas las esperas, así que C1 y C2 tienen el mismo techo. Cuesta un cerrojo por lectura lenta (~3400 por cuadro en la aldea) y otro por zona marcada en el hilo de GPU. El conjunto sólo crece, así que con el tiempo puede cubrir más memoria y devolver esperas, pero nunca deja de esperar cuando hace falta.
- **C2: el hilo de emulación anota todos los destinos al encolar.** Los comandos de GSP son fáciles de anotar (C1 reforzada lo hace), pero los destinos de render salen de los registros de PICA dentro de las listas de comandos. Habría que decodificarlas también en el hilo de emulación, que es el crítico (~13 ms de CPU por cuadro en la aldea), duplicar la lógica de la caché y arriesgarse a olvidar un camino. No gana FPS frente a C1. Queda como plan B de las condiciones de revisión 1 y 2.
- **C3: lista de direcciones del juego que no esperan.** Es frágil: depende de la revisión del juego y de la escena (E30 y E35 dan direcciones distintas). Se descarta.
- **C4: conjunto por páginas de 4 KiB.** Sería más barato (un mapa de bits sin cerrojo), pero las lecturas de E30 y E35 caen en páginas compartidas con superficies. Una página con una sola escritura de la GPU volvería a esperar. Queda como optimización si el cerrojo de C1 costara.
- **Sin arreglo de coherencia.** Con la GPU asíncrona, la emulación queda al 44 % (E35). Con la síncrona, al 46 % (E36).

**Consecuencias.**
- El híbrido aplica `0006` siempre (`tools/dekopon_gpu_sync.py`). `0005` (perfilador) se regenera encima de `0006`. `--dup-flush` se retira con el paso 1, y `--flush-no-wait` con el paso 3.
- Con la GPU asíncrona, el fin de cada lista de comandos llega en tiempo emulado cuando termina el hilo de GPU. En la aldea, el juego dibuja un cuadro cada dos VBlanks (E34), mientras que con la síncrona dibuja uno por VBlank (E36). No se sabe qué hace el 3DS real en esa escena.
- La GPU asíncrona es la opción que Dekopon describe como «más rápida a costa de precisión». A partir de ahora, cada escena nueva hay que mirarla con esa configuración.
- Un error de coherencia daría datos viejos en lecturas de la CPU. Se vería como algo que aparece un cuadro tarde o mal, y sólo en ciertas escenas.

**Verificación.** Antes de escribir el paso 3, hay que confirmar en el código que la zona se publica antes de que se señale la interrupción de fin, en los dibujos, los rellenos, las copias y las transferencias. *Confirmado el 2026-11-22*:
- **Dibujos:** marcan el framebuffer en el destructor de `FramebufferHelper`, al terminar cada dibujo. La P3D llega después, con el registro `irq_request` de la lista (`PicaCore::HandleSpecialReg`).
- **Rellenos:** `GPU::MemoryFill` llama a `AccelerateFill` antes de señalar PSC0 o PSC1.
- **Copias y transferencias:** `GPU::MemoryTransfer` llama a `AccelerateTextureCopy` o `AccelerateDisplayTransfer` antes de la PPF.

El plan original era una corrida por paso:
1. Paso 1 con la configuración de E33 (`--async-gpu --flush-no-wait`, sin `--dup-flush`): la aldea igual o mejor que E34 y la misma imagen. Con la GPU síncrona, el juego dibuja un cuadro por VBlank (E36) y el `Finish` casi no se ejecuta, así que esa configuración no distinguiría el cambio. Con la de E33 costaba 25 ms por cuadro.
2. Pasos 1 y 2, sin interruptores: en la aldea vuelven las esperas de lectura, como en E35. Sirve de control. Con `--sync-gpu`, la aldea igual que E36.
3. Pasos 1, 2 y 3, sin interruptores: la aldea igual o mejor que E34 (31 FPS a velocidad completa), sin esperas de lectura que no descarguen y con la misma imagen. El perfilador cuenta las lecturas que saltan la espera y las que esperan, y el tamaño del conjunto publicado.
4. Antes de dar el cambio por cerrado: título, selección de personaje, video, menús, guardado y una misión o cacería.

Tras verificar el paso 1 (E37), el director decidió el 2026-11-22 escribir juntos los pasos 2 y 3 y verificarlos con dos corridas: una sin interruptores y otra con `--sync-gpu`. La corrida de control del paso 2 solo habría repetido E35, que ya midió esa combinación (GPU asíncrona y `Flush`, sin coherencia). La línea de ajustes del log confirma que la GPU asíncrona queda activada por defecto.

**Resultado en la aldea.**
- **E37:** el paso 1 da lo mismo que el experimento de E34.
- **E38:** los pasos 2 y 3 dan velocidad completa sin una sola espera de lectura, con un conjunto estable de 6 intervalos (3,1 MiB). Pero `NoteGpuWrite` cobraba ~2,5 µs por dibujo.
- **E39:** con una caché por hilo de las últimas zonas anotadas, el hilo de GPU cuesta por dibujo lo mismo que en E37, y la aldea va a 28,8 FPS a velocidad completa sin interruptores.
- **E40:** con `--sync-gpu`, el resultado es el de E36.

**Punto 4 (E41).** El NRO de producción, sin perfilador ni interruptores, recorrió video, título, selección de personaje, aldea, menús, guardado y la primera misión durante ~16 minutos. No hubo errores gráficos, cierres ni paradas, y la misión fue a velocidad completa el 96 % del tiempo. Quedan dos fenómenos ajenos a la coherencia:
- Congelamientos de ~0,5 s fuera de la CPU del juego. La hipótesis es la compilación de pipelines.
- Bajones de CPU en momentos de mucha lógica.

**Condiciones de revisión.** La decisión se reabre si ocurre alguno de estos casos:
1. Aparece un error gráfico o de comportamiento atribuible a una lectura con datos viejos.
2. El conjunto publicado crece hasta cubrir las lecturas frecuentes y vuelven las esperas. Entonces se pasa a C2, o a C1 con eliminación de zonas.
3. Azahar o Dekopon cambian `SyncGpuThread`, `FlushRegion` o el `Finish` de los cuadros repetidos, o resuelven el problema de planificación citado en el PR #1867.

[Experimentos](../EXPERIMENTOS.md) · [Aldea](../performance/aldea.md) · [ADR 001](ADR-001-base-de-integracion.md)
