# Equivalencia de CPU en PC antes de un cambio del traductor

Sirve para cambios del traductor o de `recomp.h` que no deben alterar el comportamiento del juego: S2-14 y, más adelante, la etapa 2. Hay que hacer las tres pruebas antes de compilar el NRO. Todo corre en el volumen `mh4g-g04`, con los volcados del director montados en sólo lectura. El C, las bibliotecas y las trazas son derivados del juego y no salen de ahí.

1. **Por función.** Compilar dos veces el arnés de upstream, con el C de referencia y con el C nuevo (`python -m recomp.build <dir> --harness --opt O0`). Correr `recomp.gametest` sobre las 40 562 funciones con los dos. Desde S2-14 se le pasa `--abi-flags flags_return.txt`, que escribe `recompile.py`, para no comparar los flags que una función ya no devuelve. Se comparan los veredictos a `-O0`. A `-O1`, el compilador puede cambiar el orden de dos lecturas independientes, y una función que falla con punteros aleatorios lo hace en otra dirección. Un `fail-state` o `fail-memory` nuevo descarta el cambio.
2. **El juego.** `tools/pc_game_check.sh` con la biblioteca nueva (`--code-library`): el log normalizado tiene que ser idéntico al de JIT, con 0 funciones interpretadas y 0 fallos. Las capturas cambian de una corrida a otra también con la misma biblioteca, así que sólo sirven para mirarlas.
3. **Trazas de SVC.** El runner con `--trace-svc`, la misma entrada y una carpeta de usuario nueva en cada corrida. Se comparan con `tools/compare_svc_traces.py` de upstream (hilo por hilo; no compara los ticks).

## El runner no repite el tiempo emulado

Medido en E26, contradice la ayuda del runner. Con el reloj fijo y las lecturas deterministas que pone por defecto, dos corridas de la misma biblioteca dan la misma secuencia de SVC y los mismos registros durante los primeros segundos. Luego se separan por unos pocos ticks entre dos llamadas, desde los 1,6 s hasta los 8,5 s según el par de corridas.

El primer punto que se separa siempre es el bucle con que el juego espera el siguiente cuadro (`GetSystemTick` desde `006447E0`). Después, el juego puede quedar en un ritmo de espera distinto durante segundos: en E26, entre 471 000 y 187 000 vueltas de espera entre los 30 y los 45 s con la misma biblioteca. El origen no está localizado.

Mientras tanto:
- Hacer al menos dos corridas por biblioteca.
- Comparar el recuento de llamadas por hilo y por ventanas de 5 s, y no la primera línea distinta.
- Antes de atribuir una diferencia al cambio, comprobar que el C cobra los mismos ticks (los argumentos de `RC_TICK`/`RC_TICKF` en orden).

Una corrida de 60 s con traza tarda ~28 minutos y escribe ~230 MB.
