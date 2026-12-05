# S6-02 · Prueba B: los *renderers* con el reloj de la GPU fijo

**Para qué.** Es la condición 1 de [ADR-004](../decisions/ADR-004-ruta-hibrido-luego-nativo.md) y la prueba que distingue de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md). Mide qué parte de la GPU por cuadro se ahorraría con un *renderer* nativo frente al de Azahar, en la misma escena, resolución y GPU. Su resultado se presenta al director y al arquitecto antes de escribir la capa de plataforma para Horizon.

**Por qué S4-07 no alcanzó** (E66, E67):
- **El reloj se movía con la carga.** El mismo cuadro de 4u-native a 6× costó 5,4 ms de GPU a 60 cuadros por segundo y 3,3 ms a 140. Con la GPU poco cargada, la laptop baja el reloj, y el tiempo ocupado mide más el reloj que el trabajo.
- **Azahar no pasa de 60 cuadros.** Su CPU emulada ya va al máximo, así que sin tope tampoco llena la GPU.

**La idea.** Es como comparar cuánta nafta gastan dos autos por kilómetro: si uno va en bajada y el otro en subida, el número no dice nada. Con el reloj fijo (`nvidia-smi -lgc`), los ms de GPU por cuadro miden trabajo y no el reloj, así que comparar los dos programas al mismo ritmo de 60 cuadros vale aunque la GPU no esté llena.

**El control que trae adentro.** Con el reloj fijo, 4u-native a 60 y a 144 cuadros por segundo tiene que dar los mismos ms por cuadro, ±10 %. En E67, sin el reloj fijo, dio 5,4 contra 3,3. Si con el reloj fijo siguen distintos, el bloqueo no funcionó y la prueba no sirve.

## Qué se compara

Lo mismo que en [S4-07](s4-07-comparacion-renderers.md), ya instalado en `artifacts/S4-07-pc/`:
- Azahar 2126.1.1, la base que declara Dekopon;
- 4u-native 1.0.2, con su código del juego ya armado. Sólo se ejecuta: de su código no se copia nada. Es la rama `native` de MH4UltimateDC más los cambios de khorne-hub, y hoy es el único runtime nativo que corre el juego en la PC.

Las capturas usan los mismos ajustes de S4-07 (sin antialiasing, sin FSR, con los filtros del juego y las sombras, ventana maximizada), con dos cambios:
- **4u-native, Frame rate limit en 60** (VSync apagado), el mismo ritmo al que corre el juego en Azahar (E66).
- **Las capturas nuevas empiezan con `b-`**, así no pisan las de S4-07.

`tools/s407_capture.ps1` ahora también registra el reloj de la GPU cada medio segundo en `<nombre>-reloj.csv`, y al cerrar imprime entre qué valores se movió.

## Preparación del director (~10 min)

1. **Lo de siempre:** el cargador enchufado, el modo de energía de Windows en máximo rendimiento, y el navegador y los videos cerrados.
2. **NVIDIA:** en el Panel de control de NVIDIA (o la NVIDIA App), en la configuración de programa de `azahar.exe` y de `MH4U.exe`, poné **Modo de administración de energía: preferir el máximo rendimiento**. En E67 esto quedó sin confirmar.
3. **Fijar el reloj.** Abrí una PowerShell **como administrador** en la carpeta del proyecto y corré:

   ```
   nvidia-smi -lgc 1500,1500
   ```

   - Si contesta que el reloj quedó fijo (*GPU clocks set to …*), seguí.
   - Si contesta *not supported* o un error de permisos, **pará y avisale al agente**. Entonces se hace la variante en la consola (más abajo).
4. **Comprobarlo:** corré `nvidia-smi --query-gpu=clocks.gr,clocks.mem --format=csv`. Anotá los dos números: el de `clocks.gr` debería estar cerca de 1500.

Dejá esa PowerShell abierta: al final devuelve el reloj.

## Medición (~35 min)

**Cómo es cada captura (1 min 15 s quieto)**, igual que en S4-07:
1. En la PowerShell: `powershell -ExecutionPolicy Bypass -File tools\s407_capture.ps1 <nombre>`.
2. Aceptá el permiso de administrador.
3. Hacé clic en la ventana del juego y **quedate quieto hasta los dos pitidos**: 15 s de espera y 60 s de medición.
4. **Sólo en Azahar:** a la mitad, anotá el número de **"App: N FPS"** de la barra de abajo.
5. La ventana de la captura dice cuántos cuadros vio, cuánto trabajó la GPU y **entre qué valores anduvo el reloj**. Si el reloj se movió más de unos 30 MHz, avisale al agente antes de seguir.

**El guion:**

| Paso | Qué hacés | Cuánto tiempo | Captura |
|---|---|---|---|
| 1 | Azahar a 3×. Cargá la partida; quedás en la aldea, en el mismo lugar de S4-07. No te muevas. | 30 s quieto | — |
| 2 | Captura a 3× | 1 min 15 s | `azahar-b-aldea-3x` |
| 3 | Cambiá a 6×, sin moverte | 15 s quieto | — |
| 4 | Captura a 6× | 1 min 15 s | `azahar-b-aldea-6x` |
| 5 | Cerrá Azahar. Abrí 4u-native con Frame rate limit en 60 y 3D resolution en **[3x]**. Cargá la partida en el mismo lugar. | 30 s quieto | — |
| 6 | Captura a 3× | 1 min 15 s | `4un-b-aldea-3x` |
| 7 | Cambiá a **[6x]**, sin moverte | 15 s quieto | — |
| 8 | Captura a 6× | 1 min 15 s | `4un-b-aldea-6x` |
| 9 | Frame rate limit en **144**, sin moverte | 15 s quieto | — |
| 10 | Captura del control de ritmo | 1 min 15 s | `4un-b-aldea-6x-144` |
| 11 | Cerrá 4u-native. Abrí Azahar a 6× y cargá la partida en el mismo lugar. | 30 s quieto | — |
| 12 | Captura de control: si difiere más de un 10 % del paso 4, la laptop cambió de ritmo | 1 min 15 s | `azahar-b-aldea-6x-b` |
| 13 | En la PowerShell de administrador: `nvidia-smi -rgc`, para devolver el reloj | — | — |

**Al terminar:** pasale al agente los tres números de "App" de Azahar (pasos 2, 4 y 12) y los dos números del paso 4 de la preparación.

## Análisis (agente)

En Docker, porque el equipo no tiene Python:

```
python3 tools/s407_gpu.py --fps azahar-b-aldea-3x=<App> --fps azahar-b-aldea-6x=<App> --fps azahar-b-aldea-6x-b=<App> artifacts/S4-07-pc/capturas
```

**Cuándo la prueba vale.** Las cuatro condiciones tienen que cumplirse:
- ninguna captura marca `reloj movido` (más del 2 % alrededor de su mediana);
- todas tienen el mismo reloj gráfico, y las que se comparan tienen el mismo reloj de memoria;
- `4un-b-aldea-6x` y `4un-b-aldea-6x-144` dan los mismos ms por cuadro, ±10 %;
- `azahar-b-aldea-6x` y `azahar-b-aldea-6x-b`, también ±10 %.

**El resultado** es la proporción R = Azahar / 4u-native en ms de GPU por cuadro, a 3× y a 6×. El ahorro del nativo es 1 − 1/R. ADR-005 la lee así:

| R | Ahorro del nativo | Lectura |
|---|---|---|
| < 1,15 | menos del 13 % | Menos que una palanca que el híbrido todavía tiene sin usar, como la GPU a 537,6 MHz en Mariko (~−14 %). El argumento de GPU de C desaparece y C se replantea (condición 1 de ADR-004). |
| 1,15–1,5 | 13–33 % | Lo que estimó ADR-004 (~20 %): una palanca más, no un salto. C sigue por la interfaz de una pantalla y la CPU por dibujo. |
| ≥ 1,5 | 33 % o más | Un salto de *renderer*, como pedía la condición 2 de ADR-001. El *renderer* pasa a ser la primera pieza del port. |

**El descuento.** Azahar de PC no trae lo que el híbrido ya ganó en la X1: el color del TEV sin redondeo por etapa (~−8 %, E85), la lectura en el lugar de la retroalimentación (~−5 %, E81), `fmulz` y la iluminación por vectores. Así que R exagera la ventaja del nativo frente al híbrido: una R de 1,15 en la PC equivale a una ventaja casi nula en la consola.

**Lo que no distingue.** La GPU de la PC no es la X1, ni NVK es el driver de NVIDIA. Lo que se traslada es la proporción, no los milisegundos. 4u-native tampoco es exactamente la rama `native`: trae los cambios de *renderer* de khorne-hub (por ejemplo `depth_identity`, que en la X1 no rinde, E78).

**Privacidad:** las copias del juego, la partida, el código generado y los CSV quedan en `artifacts/`, que no se versiona. A [EXPERIMENTOS](../EXPERIMENTOS.md) van sólo los números.

## Variante en la consola (B′, S6-03)

**Para qué.** Sirve si `nvidia-smi -lgc` no funciona en la laptop, o para confirmar en la X1 lo que diga la PC. Todavía no hay un *renderer* nativo en la Switch, así que no lo mide: acota cuánto podría ahorrar uno ([por qué](../research/native-en-horizon.md#el-renderer)). Es como saber cuánto pesa la caja antes de comparar repartidores: lo que un *renderer* nativo puede ahorrar es lo que hoy se gasta fuera de los dibujos, porque los dibujos son los mismos.
- **Sobrecosto O** = GPU por cuadro − la suma de la GPU de todas las pasadas de render (`mh4g-gpu` menos `mh4g-gpu-rt`). Son las copias, las transferencias, las limpiezas y los huecos. Es lo máximo que un nativo puede quitar dibujando lo mismo. Incluye trabajo que un nativo también hace, como pasar la imagen a la pantalla, así que es una cota por arriba.
- **Diferencia de *shaders* Δ** = GPU por cuadro con los *shaders* «como `native`» menos con los nuestros. Es lo que habría que portar a su generador para llegar a la par.

**El NRO.** El del perfilador S5-02d (`8ad75a71…`, `artifacts/S5-02d-20261128/`, commit `e41b3fd`), con los valores por defecto de hoy. Es su primer uso en la consola. Los dos estados del A/B ya existen en `--ab-states`:

| Estado | `--ab-states` | Qué es |
|---|---|---|
| base | `100/29.92/1/-1/-1/0/-1/0/1` | lo de hoy: normales por vectores, `fmulz`, el color del TEV sin redondeo por etapa, la lectura en el lugar |
| como `native` | `100/29.92/1/1/1/4096/-1/0/0` | el GS de cuaterniones, la regla de la PICA, el redondeo por etapa (corte 4096) y la copia de retroalimentación |

Los dos dejan los filtros del juego y la pantalla de abajo a escala 1. Lo que este A/B no imita es que `native` genere GLSL y lo compile con glslang, en vez del SPIR-V directo de Dekopon; después de NIR se espera poca diferencia.

**Envío** (lo hace el agente, en segundo plano y sin *timeout*):

```
nxlink -a <IP> -s --args "<ruta del .3ds> --cpu recomp --perf --async-shaders --fps-cap 29.92 --cpu-clock 100 --ab 30 --ab-res 3 --ab-states 100/29.92/1/-1/-1/0/-1/0/1,100/29.92/1/1/1/4096/-1/0/0 --shots 2,20" dekopon-game.nro
```

**Antes de la sesión (director, ~5 min):**
1. El *hotspot* encendido, con la Switch conectada a él antes de abrir el netloader. El reposo automático en "Nunca" y la pantalla sin apagar.
2. sys-clk: la GPU a **460,8 MHz** en portátil, como en E82–E86. La CPU y la memoria sin tocar.
3. hbmenu en modo aplicación (R al abrir un juego) y Y para el netloader. Avisale al agente.

**El guion (~25 min):**

| Paso | Qué hacés | Cuánto tiempo |
|---|---|---|
| 1 | Cargá la partida y andá en la aldea al lugar de E85, frente a las banderas y las plantas | hasta que el agente avise que empieza |
| 2 | Quieto. El A/B cambia de estado cada 30 s, y el agente avisa cada vuelta | 4 vueltas, ~5 min |
| 3 | Salí a una misión y andá al lugar del campo de E83–E85 | ~5 min |
| 4 | Quieto en el campo | 4 vueltas, ~5 min |
| 5 | HOME y cerrá el juego. **Apagá el *hotspot*:** corta la VPN | — |

**Análisis (agente).** Por escena y por estado, salteando las primeras líneas de cada cambio y la primera vuelta, que compila variantes: GPU por cuadro, la suma por pasada, O y Δ. La prueba vale si no hay errores de Vulkan y si la base del campo queda cerca de la de E85.

| O / GPU por cuadro de la base | Lectura |
|---|---|
| < 13 % | Lo más que puede ahorrar un nativo es menos que una palanca sin usar del híbrido. C se replantea por la GPU. |
| 13–33 % | Una palanca más, como estimó ADR-004. |
| ≥ 33 % | Hay mucho trabajo fuera de los dibujos: vale un *renderer* propio. |

Si Δ es positivo, el *renderer* de `native` tal como está sería más lento que el híbrido en la X1, hasta que se le porten nuestros cambios.

**Si la PC y la consola no coinciden**, manda la consola: es el hardware de la meta. Una R alta en la PC con una O chica en la X1 diría que la diferencia de la PC viene de algo que la X1 no tiene, como el driver o el camino de baricéntricas de Azahar.
