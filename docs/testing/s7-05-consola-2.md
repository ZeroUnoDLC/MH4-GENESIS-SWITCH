# S7-05, sesión de consola 2: las pantallas sin la copia por la CPU, A/B en la aldea a 3×

Estado: **ejecutado el 30 de noviembre de 2026 (E104); los resultados están [al final](#resultados-30-de-noviembre).** C4 no se corrió, y se sumaron dos controles: C2b y C3b. Mide el parche `0061` (`--screens-zero-copy on|off`), que pasa las pantallas del *renderer* al presentador como imágenes de la GPU en vez de píxeles copiados por la CPU. Cuánto cuesta esa copia no está medido: la estimación de ~12 ms de E102 se retiró (E104), y esta sesión es la que lo prueba. El NRO trae además `0060`: el audio a 80 ms por defecto en la Switch (E101).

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
  - C1 y C2 usan el mismo NRO y sólo cambia la opción. C1 salió un 7 % más lento que B2, con la misma configuración y otro NRO, así que una diferencia chica entre C1 y C2 no prueba nada: en ese caso se repite C1.
  - Los tiempos de GPU de las líneas `view:` van multiplicados por 1,628 (E104). La CPU del informe final es el promedio de la corrida entera.
  - C3 dice cuánto queda cuando, además, el *renderer* sale del núcleo del juego. En B3 eran 17,8 cuadros/s.
- **La imagen:** el director mira que la aldea se vea igual con `on` y con `off`. En la PC las composiciones dieron idénticas a 1×. A 3×, el subagente que las comparó encontró diferencias sólo en el bloque de la esquina, 6 píxeles por pantalla: el píxel extra del borde, que la copia por la CPU pinta desde memoria y la imagen de la GPU no.
- **El audio:** 80 ms dieron 0 cortes en G1, pero en la aldea a 3× no mejoraron: 5 *underruns* entre los cuadros 2400 y 5400 en B2 (40 ms) y 5 en C1 (80 ms).
- **Riesgos que sólo la consola dice:** la espera por el *timeline* en NXVK (el registro dice `timeline=true`), la vida de las imágenes compartidas entre el *renderer* y el presentador, y `--render-thread on` con este camino.

## Resultados (30 de noviembre)

Cinco corridas, una de cada una, todas con `EXIT status=0`. El análisis completo está en [E104](../EXPERIMENTOS.md). El ritmo es el promedio desde el cuadro ~2400; la GPU, la mediana de esa ventana, con el factor 1,628; la CPU, la del hilo del planificador, promedio de la corrida entera.

| Corrida | `0061` | *Renderer* en su hilo | Capturas | Ritmo | GPU | CPU por cuadro | *Underruns* / desbordes | Lo que informó el director |
|---|---|---|---|---|---|---|---|---|
| C1 | apagado | no | sí | 13,6/s | 33,2 ms | 54,2 ms | 9 / 2 | sin informe de fallas |
| C2 | encendido | no | sí | 21,1/s | 29,3 ms | 34,5 ms | 9 / 96 | fallas de imagen (sin precisar) y audio que se cortaba y repetía; «un poco más» fluido |
| C2b | encendido | no | no | 19,7/s | 35,4 ms | 35,7 ms | 1 / 12 | «mismo comportamiento» |
| **C3** | encendido | **sí** | no | **23,1/s** | **28,1 ms** | **11,1 ms** | 2 / 0 | **la imagen y el audio, bien** |
| C3b | apagado | sí | no | 17,8/s | 30,8 ms | 14,2 ms | 5 / 12 | 2 o 3 cortes de audio con repeticiones; sin informe de la imagen |

**Lo que cambió durante la sesión:**
- **Los dos primeros envíos de C1 no conectaron.** La consola cambió de IP, y hubo que volver a buscarla por su MAC.
- **Desde C2b no se guardan capturas,** porque son la causa probable de los *underruns* periódicos (E104).
- **C2b y C3b** son los controles que faltaban: C2b, para separar las capturas, y C3b, para separar el aporte de `0061` con el *renderer* en su hilo.
