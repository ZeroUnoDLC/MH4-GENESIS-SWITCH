# S7-06, sesión de consola 16: el menú en caliente (`0097`–`0099`) y 3× con las frecuencias al máximo

Estado: **hecha** (5 de diciembre; [E165](../EXPERIMENTOS.md)). El menú en caliente funciona en la consola, con `nxlink` y desde la lista del cargador: 2× ↔ 3× y el suavizado, con tirones de 62–153 ms y ningún error; `settings.ini` se respeta al volver a abrir. FSR y su nitidez no se cambiaron en la consola. P1 se hizo dentro de L1, en el campo, con sys-clk puesto en plena corrida: la CPU y la memoria llegaron al máximo y la GPU quedó en 614,4 MHz; a 3× el límite pasó a ser la GPU. Guía del 5 de diciembre: era la única sesión del bloque.

La sesión tiene dos preguntas:

1. **¿El menú en caliente funciona en la consola?**
   - L3 lo abre y pausa el juego, y el texto se lee.
   - B apretado al cerrar no se cuela, y el menú sobrevive a HOME.
   - Cambiar la resolución, FSR, la nitidez o el suavizado en plena partida no rompe la imagen ni el HUD, y el tirón es tolerable.
2. **Con sys-clk al máximo, ¿qué frena a 3×?**
   - Nunca se midió con las frecuencias al máximo. El campo `clk=` de la línea `view:` dice si se aplicaron, y `render_cpu` y la GPU dicen cuál queda como límite.
   - El director probó 3× al máximo sin registro, y lo notó «no mucho mejor».

De dónde sale:

- [E164](../EXPERIMENTOS.md): en la PC, cada cambio en caliente da exactamente la imagen de haber arrancado así, HUD incluido.
- [E161](../EXPERIMENTOS.md) y [E163](../EXPERIMENTOS.md) dejaron sin probar B apretado, HOME con el menú abierto, el sonido y la lectura.
- La pregunta 2 la pidió el director después de E161.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06w-20261205/view/send/dekopon-game.nro`. Empieza por `d0505868…`, lleva `0075`–`0099` y es privado. Su ELF está en `view/`, junto a la misma imagen con su nombre original.
- **La GPU a 460,8 MHz con sys-clk** para L1 y L2; **todo al máximo** sólo para P1.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~25 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| L1 | **El menú en caliente, con `nxlink`.** Los pasos de L1, abajo | La línea **L1** | ~8 min |
| L2 | **Arranque en frío; en lugar de Y, elegí «MH4 Genesis (modified)» en la lista del cargador.** Los pasos de L2, abajo | — | ~5 min |
| P1 | **sys-clk con CPU, GPU y memoria al máximo. Arranque en frío.** El recorrido de la sesión 12, sin tocar el menú | La línea **P1** | ~6 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot*. Copiá a `crash_reports/` del repo `switch/mh4g/native/logs/stdout.txt` y `run.txt` | — | 3 min |

### L1: el menú en caliente con `nxlink` (hay registro)

En la aldea, con el personaje quieto:

1. **L3.** Se abre el menú y el juego se detiene. **Anotá qué pasa con el sonido**, y si el texto se lee bien.
2. **Cerralo con B y dejá B apretado un segundo.** El personaje no tiene que hacer nada.
3. **L3, HOME y volvé al juego.** El menú sigue abierto y el juego en pausa.
4. **Resolución 3× → «Aplicar».**
   - Dice «Aplicando...» y después «Aplicado».
   - Cerralo con L3 y fijate que **la imagen sea más nítida**, que **el HUD siga entero** y cuánto se notó el tirón.
   - Caminá y girá la cámara unos segundos.
5. **FSR «Sí», resolución 2× → «Aplicar».** Mirá la imagen.
6. **Nitidez de FSR a 0,3 → «Aplicar»**, y después **suavizado «No» → «Aplicar»**. Cada vez, mirá si cambia algo.
7. **Volvé a 2× sin FSR, con el suavizado → «Aplicar»** (el valor por defecto). HOME → **Cerrar**.

### L2: sin `nxlink` (hay registro en la SD)

1. **Abrí «MH4 Genesis (modified)» desde la lista del cargador.** Arranca con lo último que aplicaste.
2. En la aldea, **L3 → 3× → «Aplicar»**. Fijate que el HUD siga entero. Jugá un minuto.
3. **L3 → 2× → «Aplicar»**, y después HOME → **Cerrar**.

Si aparece cualquier aviso de error, anotá en qué paso, y copiá además el informe más nuevo de `/atmosphere/crash_reports/`.

### P1: 3× con todo al máximo (hay registro)

- sys-clk al máximo de CPU, GPU y memoria **para el juego que usás para abrir el cargador**.
- Arranque en frío y la línea **P1**.
- El recorrido de la sesión 12:
  1. la aldea: 5 s quieto, y 3 veces el ida y vuelta;
  2. el campo: girando la cámara despacio;
  3. HOME → **Cerrar**.
- No toques el menú.

## Las líneas de `nxlink` (desde `artifacts/S7-06w-20261205/view/send/`)

**L1**: la de T2 de la sesión 14 (2× sin FSR, con el suavizado), con los contadores.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0
```

**P1**: L1 con `--scale 3` en lugar de `--scale 2`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **Cada «Aplicar»** | Una línea `live settings applied in … ms: scale … -> …, FSR …, edge smoothing …` por cambio | E164 |
| **El tirón** | El tiempo de esa línea, y lo que notó el director | 26–246 ms en la PC |
| **El HUD tras cada cambio** | Entero | El error de Dekopon |
| **La memoria a 3×** | `free … MiB` en las líneas `view:`; ningún «No hay memoria para 3x» | E153 (~40 MB más que 2×) |
| **B apretado, HOME, el sonido, la lectura** | Sin botones colados, el menú sobrevive a HOME; lo demás lo dice el director | E159 |
| **El registro en la SD (L2)** | `stdout.txt` con las líneas del *runtime*, incluidos los cambios aplicados | E164 |
| **Las frecuencias en P1** | `clk=` con los valores del máximo, no `1020.0/460.8/1331.2` | E161 |
| **El límite en P1** | `render_cpu` y la GPU por cuadro, contra los cuadros del juego por segundo | T3 de E161: 24,5 cuadros/s, `render_cpu` ~26 ms, GPU ~32 ms |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| El menú en caliente funciona entero | El menú queda listo; se cierra el ADR-007 |
| El HUD se pierde o la imagen se rompe al cambiar | El registro y la línea del cambio dicen qué destino no se recargó; se corrige en `0099` |
| «No hay memoria para 3x» | Se mide la memoria libre en el registro y se ajusta la reserva |
| P1: `clk=` no muestra el máximo | sys-clk no se aplica a nuestro programa; se busca cómo aplicarlo (perfil del juego que abre el cargador) |
| P1: con el máximo, `render_cpu` sigue cerca de 1000/cuadros-por-segundo | La CPU del *renderer* sigue siendo el límite: va primero la opción 1 |
| P1: la GPU queda como límite | Se aligeran los pases de la GPU a 3× (suavizado, FSR) |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros, `stdout.txt`, `run.txt` y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
