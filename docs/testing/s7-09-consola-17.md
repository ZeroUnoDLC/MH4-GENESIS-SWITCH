# S7-09, sesión de consola 17: la GPU a 460,8 MHz pedida por el NRO, y el NRO del `.exe`

Estado: **hecha** el 29 de diciembre; el resultado es [E204](../EXPERIMENTOS.md): la consola acepta los 460,8 MHz, y a 2× en el campo manda la CPU. Guía del 29 de diciembre para [E203](../EXPERIMENTOS.md) (parche `0176`) y para la condición del [ADR-010](../decisions/ADR-010-distribucion-herramienta.md) que falta: un NRO armado por `mh4g-genesis.exe`, en la consola.

La sesión tiene tres preguntas:

1. **¿La consola le acepta los 460,8 MHz al NRO, sin sys-clk?**
2. **¿Cuánto se gana contra el reloj de fábrica?** Se cambia en vivo desde L3, en el mismo lugar y en la misma corrida.
3. **¿El NRO del `.exe` arranca desde hbmenu y se juega bien?**

No hace falta *hotspot* ni `nxlink`: abierto desde hbmenu, el NRO guarda el registro en la SD, con una línea `view:` por segundo (cuadros/s, GPU y `clk=`).

## Qué hay que tener

- **El NRO** `mh4g-genesis.nro` (`c3ee7a06…`, privado). **Ya está en la SD** (copiado por USB el 29 de diciembre y leído de vuelta: mismo hash). El NRO anterior y un respaldo de `user-play` quedaron en la PC, en `artifacts/S7-09-20261229/` (privado).
- **sys-clk sin frecuencias puestas** para el juego ni ajustes temporales. Es lo que se quiere probar.
- La Switch **en portátil y sin cargador**.

**La primera vez se rehace el caché de *shaders*.** La partida y los ajustes no se tocan, pero lo que compiló el *driver* del NRO anterior no sirve para éste: la clave del caché sale de la fecha de compilación del *driver*, `Nov 20 2026 17:56:57` en el viejo y `Nov 13 2026 01:06:40` (fija, la del *commit* de NXVK) en los que arma la herramienta. La clave pasa de `efe61e49…` a `8251a60e…` (calculada con la fórmula del *driver*, que reproduce la vieja). Se conservan la lista de *pipelines* y su SPIR-V, así que el NRO los recompila solo al abrir: 16 384, con trabas y dibujos que faltan mientras tanto. Con el ritmo de la sesión 9 (2630 en 103 s) serían unos 11 minutos; es una estimación (**en la sesión tardó 15**, y los pasos 2 a 4 cayeron antes de que terminara). Pasa una sola vez: los próximos NRO de la herramienta tienen la misma clave mientras no cambie NXVK. El caché viejo queda en la SD y sirve si se vuelve al NRO anterior.

## La sesión (~15 min, más la compilación de la primera vez)

| Paso | Qué hacés |
|---|---|
| 1 | hbmenu en modo aplicación (mantené **R** al abrir un juego) → **mh4g-genesis**. Entrá con cualquiera de tus personajes y **dejalo en la aldea unos 15 minutos**, hasta que no haya trabas: medir antes mezcla la compilación con el reloj |
| 2 | Aceptá una misión fácil. En el campo, quedate en un lugar abierto **1 minuto**, sin girar la cámara |
| 3 | **L3** → «GPU en portátil: **de fábrica**» → **Aplicar**. El mismo lugar, **1 minuto** |
| 4 | **L3** → «GPU en portátil: **460 MHz**» → **Aplicar**. El mismo lugar, **1 minuto**. Fijate si notás la diferencia y si la fila se lee bien |
| 5 | Con sys-clk, un ajuste temporal de **GPU 384** durante **30 segundos**; después sacalo y esperá otros **30** |
| 6 | Poné la consola en el *dock* **1 minuto** y sacala **1 minuto** |
| 7 | Volvé a la aldea, **guardá en el juego** y salí con **ZL + ZR + L + R + Más + Menos** |
| 8 | **Antes de abrir otra vez el juego**, copiá a la PC `switch/mh4g/native/logs/stdout.txt`: cada arranque lo pisa |

Anotá la hora de cada cambio, o decile al agente el orden si no fue éste.

## Cómo se lee

| Qué | Resultado | Qué sigue |
|---|---|---|
| `Pipelines: the list is compiled (… ms after the start)` | Antes del paso 2 | Las mediciones valen. Si es posterior, sólo cuentan los minutos que siguen a esa línea |
| `handheld GPU clock:` al arrancar | `460.8 MHz asked of the system` | El sistema lo aceptó |
| | `the system did not take 460.8 MHz (apm: 0x…)` | `apm` no sirve desde un programa casero: plan B, `clkrst` (E79) |
| `clk=` en los pasos 2 y 4 | `1020.0/460.8/1331.2` | Confirmado: es el reloj real |
| | `307.2` aunque diga `asked` | El sistema dice que sí y no lo cumple: plan B |
| Cuadros/s y GPU, paso 3 contra 2 y 4 | La diferencia | Es lo que gana quien no tiene sys-clk |
| `clk=` en el paso 5 | `384.0`, y después `460.8` | sys-clk manda mientras está puesto, y al sacarlo vuelve lo nuestro |
| | Después del ajuste queda en `307.2` | Hay que volver a pedirlo: se estudia |
| `clk=` en el paso 6 | El del *dock*, y al sacarla `460.8` | El *dock* quedó como estaba |
| El juego entero | Sin caídas ni fallas nuevas | Cumplida la condición de consola del ADR-010 |

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md).
