# S7-07, sesión de consola 3: el pliegue del pase de enderezar y la espera a 3×

Estado: **hecha** (6 de diciembre; [E171](../EXPERIMENTOS.md)). El pliegue cuesta 15 veces más en la consola: el suavizado plegado se lleva 132 ms por cuadro, contra 8,6 de los dos pases, y se descarta. 3× sin suavizado llega a 30 cuadros/s en el campo. En la aldea, la CPU y la GPU se turnan: el *renderer* pasa 12 ms bloqueado y la GPU 14 ms ociosa por cuadro, y un tercer cuadro en vuelo no lo cambia. El plan cambió durante la sesión: R1 se cortó a los 76 s, su recorrido pasó a R2, y R3 se cortó después de la aldea. Guía del 6 de diciembre para la única sesión del tercer bloque de S7-07 ([E170](../EXPERIMENTOS.md)).

La sesión tiene tres preguntas, todas a 3×:

1. **¿El pliegue ahorra en la consola?**
   - Con el suavizado encendido, `0111` ya no dibuja el pase que endereza la imagen: el suavizado lee la escena directamente.
   - En E169, enderezar costaba 4,0 ms y suavizar otros 4,0 en el campo.
   - En la PC (lavapipe), el pliegue cuesta **más** que los dos pases juntos. Sólo la Tegra dice si ahorra.
2. **¿Por qué espera el *renderer* a la GPU?**
   - `0108` dice **dónde** se bloquea, y `0109`, si la GPU queda ociosa entre cuadros (`gap_ms`).
   - En E169, el *renderer* esperaba 9–14 ms por cuadro a 3×.
3. **¿Un tercer cuadro en vuelo deja 3× más parejo?** `MH4N_GPU_FRAMES=3` es de 4u-native y agrega un cuadro de latencia: **el director juzga si los controles se sienten más lentos**.

De paso, la aldea dice si `0110` saca las esperas que `0104` agregaba allí.

## Qué hay que tener

- **El NRO**, `artifacts/S7-07b-20261205/view/send/dekopon-game.nro`. Empieza por `077ed9e9…`, lleva `0075`–`0111` y es privado. Su ELF está en `view/`.
- **sys-clk:** CPU 1020, **GPU 460,8** y memoria 1331,2, como en E169. El agente revisa `clk=` en la primera línea de cada corrida; si no está en 460,8, se cambia antes del recorrido (sys-clk se aplica con el juego andando).
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~30 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido**, que ya arranca a 3×. Al final, en el campo: **L3 → suavizado apagado → «Aplicar»**, y 90 s más girando la cámara. HOME → **Cerrar** | La línea **R1** | ~9 min |
| R2 | Arranque en frío. **El recorrido**, sin tocar el menú. HOME → **Cerrar** | La línea **R2** | ~7 min |
| R3 | Arranque en frío. **Igual que R1**, con el suavizado apagado al final. **En el tramo sin suavizado, fijate si los controles responden más tarde que en R1.** HOME → **Cerrar** | La línea **R3** | ~9 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido**, igual en las tres:
1. en la aldea, 5 s quieto y 3 veces el ida y vuelta;
2. el campo, 90 s girando la cámara despacio.

## Las líneas de `nxlink` (desde `artifacts/S7-07b-20261205/view/send/`)

**R1**: la R1 de la sesión 2, con `--scale 3`.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120 --env MH4N_GPU_PASSES=120
```

- **R2**: R1 más `--env MH4N_UPRIGHT_FOLD=0`, que vuelve al pase de enderezar.
- **R3**: R1 más `--env MH4N_GPU_FRAMES=3`, el tercer cuadro en vuelo.

Con argumentos, el menú no lee `settings.ini` ([ADR-007](../decisions/ADR-007-menu-dentro-del-juego.md)): apagar el suavizado en R1 no pasa a R2.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` en las tres | E169 |
| **La línea de arranque `Upright fold:`** | `on` en R1 y R3; `off` en R2 | E170 |
| **`gpu passes:`, R1 contra R2**, con suavizado, en la aldea y el campo | En R1, `upright_ms` en 0. **Se compara el `aa_ms` de R1 con `upright_ms + aa_ms` de R2**, y los cuadros por segundo | E169, campo: 4,0 + 4,0 ms |
| **`gap_ms`** en R1 | Cerca de 0 si la GPU trabaja todo el tiempo; grande si queda ociosa entre cuadros | — |
| **`blocked_by_place`** en `breakdown polls:` | Casi todo en `pacing`. En la aldea, si queda algo en otro lugar, y cuánto pregunta `wait[queries=…]` | E169: en la aldea, 0,44 esperas por cuadro (0,8 ms) |
| **R3 contra R1** | Menos ms en `pacing`, y cuadros por segundo más parejos, sobre todo sin suavizado. **El director juzga la latencia** | R1 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| El `aa_ms` de R1 es ~1 ms o más menor que `upright_ms + aa_ms` de R2 | El pliegue queda encendido |
| El `aa_ms` de R1 es igual o mayor | El pliegue pasa a venir apagado, y se prueba una variante que usa el bilineal del propio muestreador: más barata, pero no idéntica byte a byte |
| `gap_ms` cerca de 0 a 3× | La GPU es el límite. Para 30 parejos hay que quitarle trabajo: el pase de enderezar sin suavizado (en el presentador, cambiando la imagen) y la escena |
| `gap_ms` grande | La GPU queda ociosa: un tercer cuadro (si R3 ayuda), o una corrida con `MH4N_PACING_TRACE` para ver si el *renderer* se despierta tarde |
| R3 va más parejo y el director no siente demora | `MH4N_GPU_FRAMES=3` pasa a ser el valor de 3× |
| Quedan esperas en la aldea fuera de `pacing` | Se busca qué espera, por el lugar que da la línea |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. No se sacan capturas en la consola.
