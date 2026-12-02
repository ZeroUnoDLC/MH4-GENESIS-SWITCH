# ADR 006 · La pantalla lee cada columna desde arriba, no como Azahar

**Estado:** aceptada por el director el 2026-12-02 (opción A). Se implementó en `0083`. La condición de revisión está al final.

**Contexto.**
- En la [sesión 3 de consola](../testing/s7-06-consola-3.md) (E133), el director ve una **línea fina arriba** de la pantalla de arriba. La línea aparece con y sin la pantalla ancha.
- El 3DS guarda cada pantalla **por columnas**: W píxeles por cada fila guardada, y el píxel 0 de cada columna es el de **abajo**.
- 4u-native reproduce a propósito la lectura del *renderer* por software de Azahar (`RendererSoftware::LoadFBToScreenInfo`). En esa lectura, el píxel (x, y) de la imagen es el `x·W + W − y`, y eso tiene tres efectos:
  - para y = 0 lee el primer píxel de la columna **siguiente**, que es la base de la columna vecina;
  - toda la imagen queda una fila más abajo, y se pierde la fila de abajo de verdad;
  - la última columna lee un píxel más allá del final del búfer.
- La misma lectura la usan tres consumidores:
  - la imagen a 1× (`display_mem`);
  - la pantalla escalada (el *shader* de `native_gpu.cpp`);
  - el reproductor de capturas (`gpu_capture`), que compara byte a byte contra las capturas de Azahar.

**Alternativas.**

| | Qué | A favor | En contra |
|---|---|---|---|
| **A** | Corregir lo que se muestra (1× y N×) y conservar la lectura de Azahar como un modo con nombre, sólo para comparar | La línea desaparece y la imagen sube a su lugar; las comparaciones contra Azahar siguen exactas | Quedan dos lecturas en el código |
| B | Sacar el corrimiento en todos lados | Una sola lectura | Las comparaciones contra Azahar dejan de coincidir en esa fila, y hay que ajustar sus pruebas |
| C | Tapar la fila de arriba en el presentador | Es lo más barato | La imagen sigue corrida y la fila de abajo, perdida |

**Evidencia.**
- **E133:** en las capturas de la PC, las filas 0–2 de la pantalla de arriba tienen el color de la última fila; esas tres filas son una sola fila del 3DS a 3×. La línea ya está en la captura del *renderer*, antes de que intervenga el presentador.
- **E134:** con `0083`, el salto entre las filas 2 y 3 del título baja de 36,8 a 4,2. La imagen nueva es la vieja subida **exactamente 3 píxeles**: el error medio es 1,26, contra 16,7 sin corrimiento. G1 no cambia.
- **Sin verificar:** si un 3DS real muestra esa fila. Que la lectura de Azahar lea un píxel fuera del búfer apunta a un error de cálculo, no a un comportamiento del hardware.

**Decisión.** La opción **A**, implementada en `0083`:
- **`ReadOut::Display`** (`x·W + W − 1 − y`) para todo lo que se muestra;
- **`ReadOut::Azahar`**, sólo en el reproductor de capturas y en sus pruebas;
- la regla del *shader* y su espejo en CPU, juntos en `gpu/native/screen_readout.h`.

**Condición de revisión.** Volver a decidir si pasa cualquiera de estas tres cosas:
1. una comparación nueva contra Azahar usa la imagen mostrada en lugar del reproductor;
2. aparece evidencia de que un 3DS real muestra la fila corrida;
3. se rebasa la serie sobre una versión de 4u-native que cambie esta lectura.
