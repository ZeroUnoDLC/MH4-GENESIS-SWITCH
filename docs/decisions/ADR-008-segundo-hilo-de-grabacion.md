# ADR 008 · Un segundo hilo que grabe los dibujos, para 2× a 60

**Estado:** aceptada por el director el 2026-12-07 (opción A, con el diseño de abajo), después de la [sesión 8](../testing/s7-07-consola-8.md) ([E181](../EXPERIMENTOS.md)). Se construye en el noveno bloque de S7-07, apagada por defecto. La condición de revisión está al final.

**Nota del 7 de diciembre (noveno bloque, [E182](../EXPERIMENTOS.md)).** La primera etapa deja **el envío del cuadro**, con su *flush* y su marca en los anillos, **en el primer hilo**, después de vaciar la fila. El punto 1 de la decisión lo ponía en el segundo. Se aceptó porque el techo de E181 (−27 %) se midió con el envío en el primer hilo, y porque mandarlo desde el segundo pediría *recorders* desatados de su hilo. Si la consola muestra que hace falta, es una segunda etapa. Los anillos no necesitaron una entrega explícita: el que escribe sigue siendo el hilo que abrió el *recorder*. Lo que el segundo hilo usa en su nombre (los conjuntos de descriptores, las imágenes) pasa por `rhi::ActingScope`.

**Nota del 7 de diciembre (décimo bloque, [E183](../EXPERIMENTOS.md) y [E184](../EXPERIMENTOS.md)).** La consola cumplió la condición del punto 6: la imagen es la misma, y a 2× en el campo `render_cpu` baja 5,3 ms. Desde `0130`, el hilo **viene encendido por defecto en Horizon**: `MH4N_RECORD_THREAD=0` lo apaga. En la PC sigue apagado por defecto. El envío del cuadro sigue en el primer hilo.

**Contexto.**
- La meta de S7-07 es 2× a 60 cuadros/s en portátil, con las frecuencias normales (CPU 1020 MHz). Hoy, a 2×, la GPU casi entra (~16 ms por cuadro) y **frena la CPU del hilo del *renderer***: 26,8 ms por cuadro en el campo, contra los 16,7 que pide 60.
- Ese hilo hace dos trabajos seguidos para cada dibujo:
  - **prepararlo:** lee el estado de la PICA, carga los vértices, corre los programas de la PICA que van por la CPU, elige las texturas y el *pipeline*, y escribe los datos del dibujo en los anillos de memoria;
  - **grabarlo:** arma los conjuntos de descriptores, enlaza el *pipeline* y los búferes, y emite los `vkCmd*` (`composer_->Draw`, la sección `compose` del desglose).
- Preparar tiene que ir en orden, en el hilo que lee la PICA, porque cada dibujo depende del estado que dejó el anterior. Grabar podría ir en otro hilo, unos dibujos más atrás.
- En el código hay dos reglas que hoy atan los dos trabajos al mismo hilo:
  - **un hilo graba en un solo *recorder*, el suyo** (`rhi.h`: «One recorder is one command list of the calling thread»);
  - **los anillos le entregan lo escrito al *recorder* abierto del hilo que escribe** (`Ring::Commit` y la nota de *flush* de `0119` usan `ThisThreadState(...)->open`). Así se sabe cuándo la GPU terminó de leer un tramo y cuándo vaciarlo de la caché.

**Alternativas.**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A** | **Un segundo hilo que grabe.** El primero prepara y deja cada dibujo en una cola, en orden; el segundo los graba en el *recorder* del cuadro y lo envía | Es la palanca más grande que se midió: −27 % de la CPU del *renderer*. Hay un núcleo libre. No cambia lo que se dibuja | Es grande (L). Hay que cambiar a quién le entregan los anillos y cuidar el orden con `VcReset`, los cambios en caliente y el presentador. Los errores de orden se suelen ver sólo en la consola |
| B | Grabar en paralelo con *command buffers* secundarios de Vulkan, por tramos de un pase | Es la herramienta que Vulkan trae para esto | Casi todo el cuadro es un solo pase (la escena): habría que partirlo en tramos y reordenar las barreras. Es más grande que A (XL) y no gana más |
| C | Sólo recortar trabajo, sin hilos: la ruta de la CPU, «listo», memo, las texturas | Menos riesgo, un recorte por vez | Alcanza para ~3–4 ms: no llega a 60 solo |
| D | Aceptar 2× a ~35–40 cuadros/s | Nada que hacer | No cumple la meta |

**Evidencia.**
- **El techo, medido en la consola** ([E181](../EXPERIMENTOS.md)): con `MH4N_DRAW_ABLATE` (`0125`) los dibujos se preparan y no se graban. Quieto en la aldea, en el mismo lugar, la CPU del *renderer* bajó de **29,8 a 21,7 ms por cuadro (−8,1 ms, −27 %)**:
  - `compose`, de 7,3 a 2,0 ms;
  - las llamadas al *driver* para grabar: `record`, de 2,7 a 0,5 ms, y `bind`, de 1,3 a 0,05 ms;
  - el resto, unos 2,7 ms, de fuera de los dibujos y de vértices y texturas.
  
  Es lo que se llevaría el segundo hilo, antes de lo que cueste pasarle el trabajo.
- **El lugar** (E181, `0123`): el *renderer* usa el 94 % de un núcleo. Entre los núcleos 0 y 1, juntos, el uso es ~100 % de un núcleo, así que **queda casi un núcleo libre**. El núcleo 2 es del planificador del juego ([ADR-005](ADR-005-port-runtime-nativo-horizon.md)).
- **El *renderer* no espera:** corre el 94 % del tiempo, y sus llamadas al servicio de la GPU son 28 por cuadro y 0,7 ms. El tiempo es de CPU, y se puede repartir.
- **La cuenta para 2× en el campo:** 26,8 ms − ~7 ms = ~19,5 ms, más lo que cueste pasarle el trabajo: **~48 cuadros/s**. Con el recorte de la ruta de la CPU en el campo (3,5 ms, E181), ~16–17 ms: en el umbral de 60.
- **La PC subestima:** el mismo tramo sin grabar dio −30 % en la PC ([E180](../EXPERIMENTOS.md)), y el techo estimado allí era de 4–5 ms. Los ms sólo valen en la consola.

**Decisión propuesta.** La opción **A**, construida así:

1. **Qué se mueve:** `composer_->Draw` y lo que graba sin decidir nada: los conjuntos de descriptores, los enlaces, los `vkCmd*` del dibujo, las barreras y el envío del cuadro.
2. **Qué se queda en el primer hilo:** todo lo que decide qué se dibuja. Las listas de comandos y los registros de la PICA, los vértices y el cuarto de reutilización, la ruta de la CPU, las texturas, la búsqueda del *pipeline* y las escrituras en los anillos.
3. **El traspaso:** una cola de un productor y un consumidor, con tamaño fijo y en orden, de dibujos ya preparados. Cada uno lleva su `DrawDesc` y los desplazamientos en los anillos.
   - Todo lo que el `DrawDesc` apunta (la clave del fragmento, las tablas, las texturas) tiene que vivir hasta que el segundo hilo lo grabe. Se copia en la cola, o se garantiza que viva hasta el fin del cuadro.
4. **Los anillos:** lo que el primer hilo escribe se entrega al *recorder* del cuadro **en forma explícita**, no al del hilo que llama. La regla de `0119` sigue igual: todo tramo se vacía de la caché antes del envío que lo lee, y se marca con ese envío. Este es el cambio más delicado; sus pruebas van primero.
5. **Los puntos de encuentro:** el primer hilo espera a que la cola se vacíe antes de:
   - `VcReset`, que espera a la GPU para reusar el cuarto de reutilización;
   - un cambio en caliente (escala, suavizado, FSR), que rehace las imágenes de destino;
   - las lecturas de la GPU desde la CPU (las escrituras de vuelta y las capturas);
   - el traspaso de imágenes al presentador.
6. **Interruptor:** `MH4N_RECORD_THREAD=1`, **apagado por defecto** hasta que la consola muestre que la imagen es la misma y que gana. Apagado, el *renderer* es el de hoy, sin colas.
7. **El hilo:** con nombre (`mh4n-record`), fuera del núcleo 2, como el resto de los hilos del *host*, con la misma prioridad que el *renderer*.

**Cómo se prueba.**
- **En la PC:**
  - las pruebas de la cola y de los anillos, escritas antes y vistas fallar;
  - las puertas de siempre con el interruptor encendido: G1, 3× con el menú cerrado 52/52, y los cambios en caliente 52/52;
  - el verificador de los anillos (`MH4N_RING_FLUSH_CHECK=1`) sin hallazgos, con el camino de la consola forzado.
- **En la consola**, en una sesión:
  - la misma ruta con el interruptor apagado y encendido: la aldea a 3× y el campo a 2×;
  - lo que se mira: `render_cpu` del primer hilo, la CPU del segundo, los cuadros/s y la imagen.
  
  Si la PC no puede mostrar un error de orden, el verificador y el razonamiento escrito sobre cada punto de encuentro lo cubren.

**Condición de revisión.** Volver a decidir si pasa cualquiera de estas cosas:
1. En la consola, el primer hilo baja **menos de 4 ms** a 2× en el campo: el traspaso se come lo que gana, y se pasa a C.
2. Aparece un error de imagen que no se puede aislar en un bloque.
3. El núcleo libre deja de estarlo, por ejemplo por el audio o por otro trabajo del juego, y los dos hilos se pisan.
4. Los recortes de C solos llevan 2× a 60.
