# S7-05, sesión de consola 1: dónde caen los cortes de audio y cuánto cuesta la aldea

Estado: **preparado; nada corrió todavía.** Es la primera sesión de S7-05 ([sprint](../roadmap/SPRINT-07.md)). Junta dos medidas, y ninguna necesita recompilar:
- **A, el audio:** en qué momento caen los *underruns* de E97/E98 y si los cambia el *renderer* en su hilo o un colchón mayor ([E99](../EXPERIMENTOS.md)).
- **B, la aldea:** el costo del *renderer* nativo en la escena de referencia del híbrido, la aldea con el cazador quieto. Se hace a 1× y a 3×, y a 3× se compara con E82: el híbrido gastaba ahí **33,85 ms de GPU por cuadro** a 460,8 MHz. Es la base contra la que se mide cada mejora de GPU ([mapa de las mejoras](../research/s7-05-mejoras-gpu-nativo.md)).

## Qué hay que tener

- **El NRO `view`** de `artifacts/S7-04b-20261129/view/send/dekopon-game.nro`: `6f196995…`, con la serie completa `0001`–`0059`. Se manda siempre con ese nombre.
- **En la SD,** además de lo de S7-04:
  - `switch/mh4g/native/playbase/`: la `userbase` más la partida del director, que se copió del híbrido. Ya está en la SD. Cada corrida la copia a `user-h`, así que la partida original no se toca;
  - `switch/mh4g/native/g2/G2.txt`: el guion **G2**, que va del encendido a la aldea. El director lo copia por MTP desde `artifacts/S7-05-20261129/sd/switch/mh4g/native/g2/`.
- **G2** ([`tools/inputs/g2-aldea.txt`](../../tools/inputs/g2-aldea.txt)) se probó en la PC con lavapipe: el título cerca del cuadro 1360, "Elegir personaje" en el 1500, la carga en el 1800 y **la aldea (Val Habar) desde el 2100, con el cazador quieto**. Pulsa A 13 veces, y **en la consola no se toca nada**.
- **Una sola carpeta de usuario** (`user-h`) y **una de capturas** (`shots/view`, con `f600`): nada se acumula en la SD.

## La sesión, en orden

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido y Switch en portátil. **Arranque en frío:** HOME, **X**, **Cerrar**, y **R** sobre el juego. **Y** | — | 3 min |
| A1 | Nada: escuchá el arranque y el título | (A1) | ~3 min |
| A2 | Arranque en frío, **Y** | (A2): el *renderer* en su hilo | ~3 min |
| A3 | Arranque en frío, **Y** | (A3): 80 ms de colchón | ~3 min |
| — | **Subí la GPU a 460,8 MHz con el *overlay* de sys-clk**, como en E82. CPU y memoria quedan como están | — | 1 min |
| B1 | Arranque en frío, **Y**. No toques nada: el guion entra solo a la aldea | (B1): 1×, la primera vez en la aldea (caché fría para la aldea) | ~4 min |
| B2 | Arranque en frío, **Y** | (B2): **3×** | ~3 min |
| B3 | Arranque en frío, **Y** | (B3): 3× con el *renderer* en su hilo | ~3 min |
| B4 | (Opcional) Arranque en frío, **Y** | (B4): 2× | ~3 min |
| Fin | Bajá la GPU a la normal con sys-clk y **apagá el *hotspot*** | — | 1 min |

Si algo se cierra o vuelve al menú HOME: arranque en frío y avisá. Si no hubo volcado, el agente pide el informe de `atmosphere/crash_reports/` ([troubleshooting](../troubleshooting/horizon-cierre-sin-volcado-2168-0001.md)).

## Las líneas de `nxlink` (en segundo plano y sin *timeout*, desde `artifacts/S7-04b-20261129/view/send/`)

Todas comparten este principio: `--code static --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --shots switch/mh4g/native/shots/view --shot-every f600`. Lo que cambia es esto:

| Línea | Base de usuario | Guion | Opciones |
|---|---|---|---|
| (A1) | `userbase` | `g1/G1.txt`, 6000 cuadros | `--audio-print 300` |
| (A2) | `userbase` | `g1/G1.txt`, 6000 | `--audio-print 300 --render-thread on --render-queue 2` |
| (A3) | `userbase` | `g1/G1.txt`, 6000 | `--audio-print 300 --audio-latency 80` |
| (B1) | `playbase` | `g2/G2.txt`, 5400 | `--audio-print 600 --pipeline-wait` |
| (B2) | `playbase` | `g2/G2.txt`, 5400 | `--audio-print 600 --scale 3` |
| (B3) | `playbase` | `g2/G2.txt`, 5400 | `--audio-print 600 --scale 3 --render-thread on --render-queue 2` |
| (B4) | `playbase` | `g2/G2.txt`, 5400 | `--audio-print 600 --scale 2` |

Por ejemplo, (B2) completa:

```
nxlink -a <IP> -s --args "--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input-file switch/mh4g/native/g2/G2.txt --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --shots switch/mh4g/native/shots/view --shot-every f600 --audio-print 600 --scale 3" dekopon-game.nro
```

## Qué mira el agente

- **A:** cada línea `AUDIO f=…` dice en qué cuadro sube el contador de *underruns*, y las líneas `view:` del mismo segundo dicen qué hacía el juego. La hipótesis de E99 es que caen en el arranque, que va a 60 cuadros/s, y no en el título.
  - Si A2 los baja y A3 los elimina, se decide entre el hilo propio por defecto en Horizon y un colchón de 60–80 ms.
  - Si caen en el título, la hipótesis es falsa y se mira otra cosa.
- **B:** las líneas `view:` desde el cuadro ~2100, con el cazador quieto: `GPU ... ms/frame`, `presented` y `dropped`, `free MiB` y el ritmo del juego. También el informe de memoria del *renderer* a 3× (texturas y *targets*).
  - **B2 contra E82** es la comparación que importa.
  - **B1** dice cuánto tarda en compilar la aldea en la X1. En la PC son 324 *pipelines*.
  - Las capturas confirman que se ve la aldea y que a 3× no falta nada.

## Qué decide

| Resultado | Qué sigue |
|---|---|
| B2 cerca o por debajo de 33,85 ms | El nativo ya está a la par del híbrido sin sus mejoras: S7-05 empieza por la mejora que más rinde según el mapa |
| B2 muy por encima | Primero se busca adónde va la GPU a 3×. El candidato es la copia de las pantallas por la CPU ([mapa](../research/s7-05-mejoras-gpu-nativo.md)), antes que las mejoras del híbrido |
| Falla en B1 o B2 (memoria, `dropped` alto, cierre) | Se arregla antes de cualquier A/B |

## Resultados (29 de noviembre)

Se corrieron A1–A3 y B1–B3 ([E101](../EXPERIMENTOS.md) y E102). B4 no hizo falta. Todas terminan con `EXIT status=0`.

**Un cambio respecto del guion:** en la consola, `g2/G2.txt` no estaba en la ruta esperada y B1 salió con `EXIT status=2`. Desde entonces **G2 va en la misma línea**, con `--input f300:A:f6,f450:A:f6,…,f2100:A:f6`: las mismas 13 pulsaciones, sin archivo en la SD.

| | Resultado |
|---|---|
| A1 / A2 / A3 | 12 / 8 / **0** *underruns* en G1, una corrida de cada una. En la aldea a 3×, 80 ms no mejoró (E104) |
| B1, aldea 1× | GPU 8,2 ms; juego a 20,9/s; hilo del planificador a 39,2 ms por cuadro |
| B2, aldea 3× | **GPU 32,3 ms**, contra 33,85 del híbrido; juego a 14,9/s; hilo del planificador a 51,4 ms |
| B3, 3× con el *renderer* en su hilo | GPU 30,8 ms; juego a 17,8/s; **hilo del planificador a 14,0 ms** |

**Corregido el 30 de noviembre (E104):**
- **Los tiempos de GPU de esta tabla ya llevan el factor 1,628.** Los crudos eran 5,1, 19,9 y 18,9 ms, porque el nativo usa el período que informa NXVK (1 ns), y cada *tick* dura 1,628 ns (E51).
- **La CPU es el promedio de la corrida entera**, con el arranque y las cargas, no el de la aldea.

**Conclusión:** a 3×, la GPU del nativo y la del híbrido cuestan casi lo mismo, al borde de los 33,3 ms de 30 cuadros/s. El límite inmediato es la CPU: el hilo del planificador está ocupado el 91 % del tiempo, y el 30 % con el *renderer* aparte. Cuánto pesa la copia de las pantallas no está medido; lo prueba la [sesión 2](s7-05-consola-2.md).
