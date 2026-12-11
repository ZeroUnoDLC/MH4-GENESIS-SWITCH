# S7-08: el minimapa arriba mientras la táctil está oculta (estudio)

Nota del bloque 1 de S7-08 ([E197](../EXPERIMENTOS.md)), que hizo el parche `0174` (`top-minimap`). Dice dónde decide el juego si muestra el minimapa en la pantalla de arriba, qué guarda cuando el jugador saca el panel del mapa, y qué cambia el gancho.

Marcas: **[V]** verificado (leído en el código o en un archivo, con su fuente), **[I]** inferido, **[?]** desconocido.

Fuentes:

- **El código del juego**, MH4U EUR v1.1.0, el de la SD de S6-09. Se leyó en forma estática con dos scripts de búsqueda, sin ejecutarlo. Las direcciones son las EUR. Los scripts y lo que sacaron están en `artifacts/S7-08-20261210/scripts/`, que es privado.
- **La partida del director**, antes y después de sacar el mapa en la sesión 15 ([E195](../EXPERIMENTOS.md)). De la entrada 0 se leyeron **sólo los seis tipos de panel** y el byte de uso; ningún otro byte salió de `artifacts/`.
- **La descripción de los paneles de MH4UltimateDC** (`second-screen.md`), que da los datos en las mismas direcciones para EUR. Sus funciones están en otras direcciones, que nuestro `GameAddr` (parche `0075`) traduce.
- **Los ganchos del port**, `port/src/hooks.cpp` (`QUEST_PANELS`, `QuestPanels`).

## 1. Resumen

| Pregunta | Respuesta corta |
|---|---|
| ¿Dónde decide el juego el minimapa de arriba? | **En cada cuadro, desde el bloque de paneles de la misión** [V]. El HUD pregunta si alguna de las seis casillas tiene el tipo 6, el mapa, y del resultado sale el minimapa. No lo decide un indicador que se fije una sola vez. |
| ¿Qué guarda el juego al sacar el mapa? | **Un 0 en las casillas que ocupaba** [V], en la partida del director. |
| ¿Qué hace `0174`? | En el bloque de la **misión**, cambia el tipo 6 por 0 y borra los bits de «cubierta» de esas casillas. **Nunca escribe la partida.** |
| ¿Está probado? | **En la PC, sólo la parte pura y que la imagen no cambia fuera de una misión.** La PC no llega a una misión: el minimapa en sí lo comprueba la consola (sesión 16, con `MH4N_PANEL_TRACE=1`). |

## 2. El bloque de paneles de la misión

- **Dónde está:** la función `0x001287a4` lo devuelve, en `0x01082cec` (`QUEST_PANELS` en `hooks.cpp`) [V].
- **`+0x7a`:** seis `u16`, el tipo de panel de cada casilla. Son dos columnas de tres bajo la barra de la táctil [V].
- **`+0xb1`:** un bit por casilla, que marca la que tapa el panel de arriba suyo, en los paneles de dos casillas de alto. Los dos bits altos del byte no son de casillas [V].
- **El mapa es el tipo 6** y siempre ocupa dos casillas de alto: la 0 y la 1, o la 3 y la 4 [V].
- **La disposición por defecto** es `6,6,13,1,1,16` [V].

## 3. Lo que guarda el juego (la partida del director, entrada 0)

| Momento | Los seis tipos | Byte de uso |
|---|---|---|
| Antes (el respaldo original, el mapa puesto) | `6, 6, 13, 1, 1, 16` | 0 |
| Después de sacar el mapa en «Personalizar paneles» | `0, 0, 13, 1, 0, 16` | 1 |

[V] Una casilla vacía se guarda como **0**. Una entrada personalizada guarda 0 también en la casilla que tapa un panel alto (la 4, bajo el panel de cámara). La entrada sin usar guarda el tipo repetido. El director jugó con las dos formas.

## 4. Dónde se decide el minimapa

- **La consulta `0x00b84f38(tipo)`** [V] recorre los seis `u16` del bloque. Da 0 si ninguna casilla tiene ese tipo; si alguna lo tiene, da 1, 2 o 3 según el estado del HUD (`+0x2a8`, `+0x2a9`).
- **El HUD la llama con el tipo 6** en `0x00b829a0` y `0x00b84570` [V]. Combina el resultado con el jugador, la cámara y el estado de la misión. Cuando todo da 0, toma la rama que llama a `0x00b98ddc` y `0x005a7f90`.
  - [I] Esa rama es la que muestra el minimapa arriba: sólo se leyó en el código, y no se vio correr.
- **La misma consulta** aparece en `0x005edfc8` [V], y `0x00b9da20` también busca el tipo 6 en el bloque, para la posición del panel del mapa [V].
- **Sólo 16 lugares del código leen el bloque** [V].

## 5. Las copias al empezar la misión

- **`0x00b7f504`** [V] copia la disposición guardada al bloque: los 12 bytes de `+0x7a`, más `+0xb0` y `+0xb1`.
- **`0x00b892f4`** [V] hace lo mismo y copia además la tabla de `+0x88`.
- [I] Después de esas copias el bloque es de la misión, y el HUD lo vuelve a leer en cada cuadro. Por eso alcanza con cambiarlo después de la copia.
- [?] No se sabe si las dos copias corren dentro de `QuestFlow::startQuest` o más tarde. El gancho cubre los dos casos: cambia el bloque al salir de `startQuest` y otra vez antes de cada actualización de los paneles.

## 6. El gancho (`0174`)

- **Dónde corre:** `TopMinimapStep` corre antes del original de `QuestHud::updatePanels` (`0x00b92e24`), que se ejecuta una vez por cuadro mientras los paneles chicos están arriba, y después de `QuestFlow::startQuest`.
- **Qué escribe:** si el bloque tiene el mapa y la táctil está oculta (`MH4N_TOP_MINIMAP=auto`, el valor por defecto), pone 0 en cada casilla con el tipo 6 y borra sus bits de `+0xb1`. Las demás casillas y bits quedan como estaban. Es la misma forma vacía que el juego guarda (sección 3).
- **Cuando R3 muestra la táctil a mitad de misión:** devuelve el bloque original, pero sólo si el bloque del juego sigue siendo el que escribió el gancho. El bloque de una misión nueva nunca se pisa con uno viejo.
- **Lo que nunca escribe:** el objeto de la partida y la disposición guardada.
- **Los modos:** `on` cambia el bloque siempre; `off` lo deja como lo hizo el juego.
- **La traza:** con `MH4N_PANEL_TRACE=1`, cada cambio y cada comienzo de misión registran `panels (panels|quest start): block <seis tipos covered 0x..> -> <...>`.

## 7. Qué falta verificar (en la consola)

| Qué | Cómo | Si falla |
|---|---|---|
| Que el gancho cambie el bloque | La traza al empezar una misión con la partida de las corridas, que tiene los paneles por defecto: `6,6,13,1,1,16 … -> 0,0,13,1,1,16 …` | Leer en qué momento copia el juego, y mover el gancho |
| Que el minimapa aparezca arriba | El director lo ve en la misión | `MH4N_TOP_MINIMAP` pasa a `off` por defecto, y se lee la rama de la sección 4 |
| Que el panel del mapa vuelva con R3 | El director muestra la táctil en la misión | Se deja el minimapa arriba hasta la misión siguiente |
| Que el juego no se queje del cambio a mitad de misión | Jugar la misión entera | `off` por defecto |
