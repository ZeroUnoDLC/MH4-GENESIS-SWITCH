# ADR 007 · Un menú dentro del juego para elegir la imagen, abierto con L3

**Estado:** aceptada por el director el 2026-12-04 (la opción C, con el diseño recomendado y sin 1×). El paso A está en `0097` ([E159](../EXPERIMENTOS.md)); el mismo día el director cerró sus tres preguntas abiertas (la carpeta de la partida, cuándo vale el archivo y el texto del aviso), que se ven abajo. La condición de revisión está al final. **Cerrada el 5 de diciembre** con la [sesión 16](../testing/s7-06-consola-16.md) ([E165](../EXPERIMENTOS.md)).

**Cierre del 5 de diciembre.**
- **En la consola funciona el paso B:**
  - la resolución (2× ↔ 3×) y el suavizado cambian en plena partida, con un tirón de 62–153 ms y sin ningún error;
  - funciona con `nxlink` y desde la lista del cargador;
  - al volver a abrir, `settings.ini` trae lo último aplicado.
- **FSR y su nitidez en caliente**, vistos primero en la PC ([E164](../EXPERIMENTOS.md)), también funcionan en la consola ([E167](../EXPERIMENTOS.md)): se encienden en 0,0 ms y la nitidez cambia en 2,3 ms. Más nitidez es más nítido. B apretado al cerrar no se cuela.
- **Lo que sigue abierto, fuera de este ADR:** la falla del programa relanzado (E163), que el menú ya no usa.

**Cambio del 4 de diciembre, tras la [sesión 15](../testing/s7-06-consola-15.md) ([E163](../EXPERIMENTOS.md)).**
- **Qué pasó:** el programa relanzado con «Guardar y reiniciar» se cierra con un error cerca de la pantalla de título, sin informe de Atmosphère. Se cumplió la condición 2.
- **Qué decidió el director:** en lugar de quedarse con «Guardar», pasar directo al **paso B**. Todo se aplica en el momento, también la resolución.
- **Cómo queda el menú:**
  - se quita «Guardar y reiniciar» (y con él `envSetNextLoad`);
  - lo elegido se aplica en caliente y se guarda en el archivo, que sigue valiendo sólo para el arranque sin argumentos.
- **Lo que hace falta:**
  - **la resolución:** vaciar y rehacer las imágenes de destino en plena partida, sin perder lo dibujado una sola vez (el error del HUD de Dekopon);
  - **una prueba en la PC:** cambia la escala en marcha y compara contra una corrida que arrancó en esa escala;
  - **una sola sesión de consola al final**, con todo junto.
- **El relanzamiento:** su falla queda registrada en E163, sin corregir: el menú ya no lo usa.

**Contexto.**
- Hoy la resolución, FSR y el suavizado se eligen con la línea de `nxlink` (`--scale N`, `MH4N_FSR=0`, `MH4N_AA=0`) y quedan fijos hasta cerrar el juego.
- Sin argumentos, el NRO no arranca: dice «no arguments» y sale con 2 (`runner/switch_entry.cpp:452`). Un NRO que se abra desde el menú de la Switch necesita una configuración por defecto.
- Dekopon, el *runtime* híbrido anterior, cambiaba la resolución con el juego en marcha desde su menú. Tenía un error conocido: al subir de 1× a 2× a veces se perdía el HUD ([el registro](../troubleshooting/cambio-de-resolucion-escala-1.md)).
- 4u-native tiene en PC y Android **F1 › Graphics & Audio › 3D resolution**, en su propia app. Esa app no está en nuestro árbol. El menú de upstream que sí está (`port/app/ui/menu.cpp`, con Dear ImGui) depende del *runtime* de Azahar.

**Alternativas** (cuándo se aplica el cambio).

| | Qué | A favor | En contra |
|---|---|---|---|
| A | Se guarda y se aplica al reiniciar | Es lo más chico y seguro: el *renderer* arranca con la escala elegida, como hoy | Hay que reiniciar |
| B | Se aplica en el momento | Es lo más cómodo | El *renderer* fija la escala al crearse (`scale_` es constante): hay que vaciar y rehacer todas las imágenes de destino. Es la misma clase de error que tuvo Dekopon |
| **C** | **Primero A y después B** | El menú, el botón y el archivo son los mismos; sólo cambia cuándo se aplica | Dos pasos |

**Evidencia.**
- **El estudio de solo lectura del 4 de diciembre** (resumen en Engram, `s7-06/in-game-menu-study`):
  - el compositor tiene un lugar para dibujar encima del juego (`UiLayer`, `Presenter::SetUiLayer`), sin usar fuera de las pruebas;
  - no hay texto dibujado en `native/`;
  - el *pad* se lee una vez por cuadro del juego (`HorizonInput::Read`), así que el menú necesita leerlo por su cuenta;
  - `GameClock::Pause()` detiene el reloj sin recuperar el tiempo;
  - libnx trae `envSetNextLoad`, que nadie usa todavía en el árbol.
- **L3 y R3 están libres:** `MapButtons` (`horizon_devices/input_map.cpp`) no los usa, porque la 3DS no tiene ese botón.
- **1× no rinde más:** en el campo la CPU del *renderer* tarda ~28 ms por cuadro, y a 2× la GPU ya tarda ~14 ([E153](../EXPERIMENTOS.md), [E155](../EXPERIMENTOS.md)). Bajar a 1× alivia la GPU, que no frena. Además, FSR tendría que agrandar ×3 y el suavizado no corre a 1×.
- **3× usa ~40 MB más que 2×** (registros de E153 y E157). Entra en modo aplicación; el modo *applet* ya está rechazado a cualquier escala.

**Decisión.** La opción **C**, con este diseño:
- **El menú** se abre y se cierra con **L3**; también se cierra con **B**.
- **Las opciones:**
  - la resolución, **2× o 3×** (2× por defecto; **1× no se ofrece**);
  - FSR, sí o no. **Por defecto, no:** el director lo decidió el 4 de diciembre con la [sesión 14](../testing/s7-06-consola-14.md) ([E161](../EXPERIMENTOS.md)). FSR cuesta ~6 ms de GPU por cuadro, y 2× sin FSR se sintió casi como el más fluido. FSR sigue en el menú, y aligerarlo es una tarea aparte. La línea por defecto escribe siempre las cuatro opciones de forma explícita, así no depende de los valores por defecto del *renderer*, que en las corridas de `nxlink` siguen iguales;
  - la nitidez de FSR, de 0,0 a 1,0;
  - el suavizado de bordes, sí o no;
  - las acciones: «Guardar y reiniciar», «Guardar» y «Cancelar». El menú muestra lo que cambia («Actual: 2× → Nueva: 3×»).
- **El dibujo:** una tipografía mínima propia, de mapa de bits y de dominio público, con la tabla latina para los acentos y la ñ. Se dibuja con el sistema propio del proyecto (`rhi`) en el `UiLayer` del compositor. Dear ImGui queda descartado: son ~43 mil líneas ajenas y habría que tocar la cabecera congelada del *backend* para su *render pass*.
- **El juego:** en pausa mientras el menú está abierto (`GameClock::Pause`). Con el menú abierto, el juego no recibe botones, palancas ni toques, y al cerrarlo no se cuela ningún botón todavía apretado.
- **El archivo:** `switch/mh4g/native/settings.ini`, en formato `clave=valor`. **Sólo se lee cuando el NRO arranca sin argumentos**: entonces el archivo y los valores por defecto arman la configuración, y el NRO arranca sin `nxlink`, con la partida en `user-play`, copiada de `playbase` la primera vez. Con los argumentos de `nxlink` el archivo no se lee: manda sólo la línea, así una medición nunca depende de lo que haya en la SD. Una línea del registro dice de dónde salió la configuración. *(Ajuste del director del 4 de diciembre: antes la línea sólo le ganaba al archivo.)*
- **Aplicar:** «Guardar y reiniciar» escribe el archivo, termina el juego y se relanza con `envSetNextLoad`, sin las opciones de una sola vez como `--fresh-user`. Si el juego arrancó sin argumentos, se relanza sin argumentos; si arrancó con argumentos, se relanza con los mismos y con las opciones nuevas (`--scale` y las variables de FSR y del suavizado) escritas en ellos. «Guardar» solo, en una corrida con argumentos, avisa que el archivo se usa al abrir el juego desde el menú HOME. Si la consola no permite relanzarse, el menú avisa «Vuelve a abrir el juego para aplicar» (en una corrida con argumentos, el aviso del menú HOME, que es el cierto ahí): los textos del menú van en español neutro, porque los leen jugadores de cualquier país. En las sesiones de medición no se usa: el programa relanzado pierde el registro de `nxlink`.
- **El paso B** (en el momento) viene después, con su propio estudio y su propia sesión de consola.

**Condición de revisión.** Volver a decidir si pasa cualquiera de estas tres cosas:
1. el menú necesita más que una lista (texto largo, imágenes, más pantallas): entonces se reconsidera Dear ImGui;
2. `envSetNextLoad` falla en la consola, o el programa relanzado arranca mal: entonces sólo «Guardar»;
3. la CPU del *renderer* deja de ser el límite y 1× pasa a rendir más: entonces se mide y se reconsidera ofrecerlo.
