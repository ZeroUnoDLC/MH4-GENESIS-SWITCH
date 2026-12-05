# S7-07, sesión de consola 1: dónde gasta el *renderer* y cuánto ahorran `0101` y `0102`

Estado: **hecha** (5 de diciembre; [E167](../EXPERIMENTOS.md)). `0101` baja `render_cpu` 2,4 ms en el campo (de 33,4 a 36,3 cuadros/s) y 1,3 ms en la aldea; `0102`, ~0,6 ms en la aldea y nada medible en el campo. C1 da 0 diferencias en los dos `check`. El desglose dice que el hilo no espera: trabaja, y el *driver* se lleva ~5,7 ms por cuadro. A 3× manda la GPU. HOME con el menú abierto no se probó. Guía del 5 de diciembre: era la única sesión del primer bloque de la opción 1 ([E166](../EXPERIMENTOS.md)).

La sesión tiene cuatro preguntas:

1. **¿Dónde se va el tiempo del hilo del *renderer* en la consola?** `0100` lo desglosa:
   - el tiempo de CPU contra el de reloj por tramo;
   - las llamadas al *driver*;
   - los programas de PICA.

   En E165, con la CPU un 75 % más rápida, `render_cpu` bajó sólo ~21 %: buena parte no es cálculo.
2. **¿Cuánto ahorra `0101`?** Compila los programas de PICA con bucles y saltos. En el campo, el camino de la CPU costaba 3,6–5,2 ms por cuadro, con 54–79 mil pasos del intérprete (E165).
3. **¿Cuánto ahorra `0102`?** Es la propuesta 4: no rehacer la configuración del *vertex shader* ni la clave del *pipeline*. Se estimó ~1 ms.
4. **¿Dan lo mismo que el intérprete y que sin la memoria, en el campo?** G2 no llega al campo. En la PC, los dos `check` dieron 0 diferencias en la aldea.

De dónde sale:

- [E165](../EXPERIMENTOS.md): el campo, la escala con la frecuencia y la elección A del director.
- [E166](../EXPERIMENTOS.md): los tres parches en la PC, con la misma imagen y 0 diferencias en G2.
- [E165](../EXPERIMENTOS.md) dejó sin ver en la consola FSR y su nitidez en caliente, B apretado y HOME con el menú abierto. Se prueban en C1, donde el rendimiento no cuenta.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06x-20261205/view/send/dekopon-game.nro`. Empieza por `c4fb8054…`, lleva `0075`–`0102` y es privado. Su ELF está en `view/`.
- **Las frecuencias normales con sys-clk:** CPU 1020, **GPU 460,8** y memoria 1331,2, como en E161 y E126. En E165 la GPU arrancó en 307,2 porque sys-clk no estaba puesto: el agente revisa `clk=` en la primera línea `view:` de cada corrida.
- **El *hotspot* encendido** durante la sesión y apagado después.

## La sesión (~30 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, sys-clk como arriba. **Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Pasale al agente la IP | — | 3 min |
| R1 | **El recorrido** (abajo) a 2×. Al final, en el campo: **L3 → 3× → «Aplicar»**, y 90 s más girando la cámara. HOME → **Cerrar** | La línea **R1** | ~8 min |
| R2 | Arranque en frío. **El recorrido** a 2×, sin tocar el menú. HOME → **Cerrar** | La línea **R2** | ~7 min |
| R3 | Arranque en frío. **El recorrido** a 2×, sin tocar el menú. HOME → **Cerrar** | La línea **R3** | ~7 min |
| C1 | Arranque en frío. **Los pasos de C1** (abajo) | La línea **C1** | ~5 min |
| Fin | Volvé las frecuencias a lo normal y apagá el *hotspot* | — | 1 min |

**El recorrido** es el de la sesión 12, igual en R1, R2 y R3:
1. en la aldea, 5 s quieto y 3 veces el ida y vuelta;
2. el campo, 90 s girando la cámara despacio.

### C1: los `check` en el campo y lo que faltaba del menú

En C1 los programas compilados corren junto al intérprete, y la memoria de `0102` se compara contra lo que rehace. Va más lento: el rendimiento de C1 no cuenta.

1. Andá al campo y girá la cámara 60 s.
2. **L3 → FSR «Sí» → «Aplicar».** Cerrá el menú con B **y dejá B apretado un segundo**: el personaje no tiene que hacer nada. Mirá la imagen.
3. **L3 → nitidez de FSR 0,3 → «Aplicar»**. Mirá si cambia.
4. **L3, HOME y volvé al juego.** El menú tiene que seguir abierto y el juego en pausa.
5. **2× sin FSR, con el suavizado → «Aplicar»** (el valor por defecto). HOME → **Cerrar**.

## Las líneas de `nxlink` (desde `artifacts/S7-06x-20261205/view/send/`)

**R1**: la L1 de la sesión 16 (2× sin FSR, con el suavizado y los contadores), más el desglose.

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 2 --env MH4N_GPU_COUNTERS=60 --env MH4N_TEXTURE_PACKS=switch/mh4g/native/hdpack --layout single --set 0:single_screen=on --env MH4N_FSR=0 --env MH4N_CPU_BREAKDOWN=120
```

- **R2**: R1 más `--env MH4N_PICA_NATIVE=simple`, que apaga `0101` y deja la tabla de `0066`.
- **R3**: R1 más `--env MH4N_VS_MEMO=0`, que apaga `0102`.
- **C1**: R1 más `--env MH4N_PICA_NATIVE=check --env MH4N_VS_MEMO=check`.

## Qué mirar

| Qué | Lo esperado | Contra qué |
|---|---|---|
| **`clk=`** en la primera línea `view:` | `1020.0/460.8/1331.2` en las cuatro | E165 (arrancó en 307,2) |
| **La tabla de PICA** | Las cuatro: `155 PICA programs compiled (57 with loops, jumps or calls, 63 …)`. R2 agrega `: MH4N_PICA_NATIVE=simple leaves those to the interpreter` | E166 |
| **`0102` apagado** | R3 escribe la línea de `MH4N_VS_MEMO=0` al arrancar | E166 |
| **R1 contra R2, en el campo** | En R1, `pica_steps` cerca de 0 por cuadro, y `cpu_path_ms` y `render_cpu` más bajos | R2, y E165: 54–79 mil pasos y 3,6–5,2 ms |
| **R1 contra R3** | `render_cpu` y `vtx`/`compose` más bajos en R1 | Estimado: ~1 ms |
| **El desglose de R1** (`breakdown:`, `breakdown driver:`, `breakdown programs:`) | El tiempo de CPU contra el de reloj de las listas, el total del *driver* y los programas que más pasos dan | Ninguno: es la primera medida |
| **3× al final de R1** | Cuadros del juego por segundo contra 30, GPU contra `render_cpu` y la espera del *renderer* | T3 de E161: 24,5 cuadros/s, GPU 31,7 ms, `render_cpu` ~26 ms |
| **C1** | `pica_native_differences` en 0 en las sumas de los contadores, y 0 diferencias en las cuentas de `MH4N_VS_MEMO` | E166: 0 y 0 en G2 |
| **C1, el menú** | Una línea `live settings applied` con FSR, otra con la nitidez; B no se cuela, y el menú sobrevive a HOME | E164 |

## Cómo se lee

| Resultado | Qué sigue |
|---|---|
| R2 − R1 en el campo es de ~2 ms o más de `render_cpu` | `0101` queda encendido; se confirma la palanca de la PICA |
| R3 − R1 es de ~0,5 ms o más | `0102` queda encendido. Si es menos, también queda (no cambia nada), pero el ahorro se anota como no medible. No se repite la corrida |
| C1 da alguna diferencia | Ese parche pasa a apagado por defecto (`simple` o `0`) hasta corregirlo, con el programa o la entrada que da el registro |
| En el desglose, el *driver* se lleva una parte grande del hilo | El bloque siguiente ataca las llamadas a Vulkan: menos llamadas, o grabar en otro hilo (la C de E165) |
| En las listas, el tiempo de CPU queda muy por debajo del de reloj | El hilo espera: se buscan las esperas (el anillo, la escritura de vuelta, el *driver*) antes de recortar cálculo |
| 3× en el campo llega a 30 con la GPU como límite | Para 3× se aligeran los pases de la GPU (el suavizado a 3×) |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. La partida, los registros y los informes de falla se quedan en `artifacts/`, en `crash_reports/` (ignorada por Git) y en la SD. El desglose identifica los programas de PICA con un número, sin su código. No se sacan capturas en la consola.
