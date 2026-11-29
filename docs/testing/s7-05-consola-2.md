# S7-05, sesión de consola 2: las pantallas sin la copia por la CPU, A/B en la aldea a 3×

Estado: **preparado; nada corrió todavía.** Mide el parche `0061` (`--screens-zero-copy on|off`), que pasa las pantallas del *renderer* al presentador como imágenes de la GPU en vez de píxeles copiados por la CPU. En E102 esa copia costaba ~12 ms por cuadro a 3× en el núcleo del juego. El NRO trae además `0060`: el audio a 80 ms por defecto en la Switch (E101).

## Qué hay que tener

- **El NRO `view`** de `artifacts/S7-05-20261129/view/send/dekopon-game.nro`: `96bbca04…`, con la serie `0001`–`0061`.
- **En la SD**, lo de la sesión 1: `playbase/` con la partida del director. G2 va en la línea con `--input`, sin archivo.
- **La GPU a 460,8 MHz con sys-clk**, como en E82 y E102.

## La sesión (~25 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. Arranque en frío: HOME, **X**, **Cerrar**, **R**, **Y** | — | 3 min |
| C1 | Nada: la aldea entra sola | 3×, `--screens-zero-copy off` (la base: repite B2 con el audio nuevo) | ~6 min |
| C2 | Arranque en frío, **Y** | 3×, `--screens-zero-copy on` | ~5 min |
| C3 | Arranque en frío, **Y** | 3×, `on` y `--render-thread on --render-queue 2` | ~5 min |
| C4 | (Opcional) Arranque en frío, **Y** | 1×, `on` y `--render-thread on` | ~4 min |
| Fin | GPU a la normal y *hotspot* apagado | — | 1 min |

Todas las líneas son las de B2 en [la sesión 1](s7-05-consola-1.md), con G2 en `--input`, `playbase`, 5400 cuadros, `--audio-print 600`, capturas en `shots/view` cada `f600`. A cada una se le agrega su opción.

## Qué se mira

- **El ritmo del juego, la CPU del núcleo 2 y la GPU por cuadro en la aldea**, como en E102. La medida va desde el cuadro 2400.
  - Si `0061` hace lo que se espera, C2 baja el núcleo 2 de 51,4 a ~39 ms por cuadro y el juego sube de 14,9 cuadros/s.
  - C3 dice cuánto queda cuando, además, el *renderer* sale del núcleo del juego. En B3 eran 17,8 cuadros/s.
- **La imagen:** el director mira que la aldea se vea igual con `on` y con `off`. En la PC las composiciones dieron idénticas a 1×. A 3× sólo difiere un bloque de 3×3 píxeles en una esquina de cada pantalla: el píxel extra del borde, que la copia por la CPU pinta desde memoria y la imagen de la GPU no.
- **El audio:** con 80 ms por defecto, los *underruns* tendrían que quedar en cero o cerca.
- **Riesgos que sólo la consola dice:** la espera por el *timeline* en NXVK (el registro dice `timeline=true`), la vida de las imágenes compartidas entre el *renderer* y el presentador, y `--render-thread on` con este camino.
