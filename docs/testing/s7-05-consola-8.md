# S7-05, sesión de consola 8: la línea de tiempo de la GPU

Estado: **hecha el 1 de diciembre ([E116](../EXPERIMENTOS.md)):** la GPU queda quieta ~16 ms por cuadro mientras el *renderer* graba la escena, porque la regla de envío de 4u-native retiene el trabajo hasta cortar la pasada.

Una sola pregunta, la que dejó abierta [E115](../EXPERIMENTOS.md): **en la aldea a 3×, ¿por qué la GPU es el límite si sus propios *timestamps* dicen que sólo trabaja el 64 % del cuadro?** Hay dos explicaciones, y esta corrida las separa:

1. **La GPU queda quieta entre envíos.** Entonces los huecos entre pantallas son grandes, y el motivo de cada uno (todavía no se envió nada, o ya estaba enviado y la GPU no lo empezó) dice dónde está el cuello.
2. **La GPU hace trabajo que los *timestamps* no miden.** Entonces los huecos casi no existen, o tienen adentro envíos del *presenter* (que no llevan *timestamps*), y el 64 % era un piso, no la ocupación real.

**Es una medición, no una configuración para jugar.** Los relojes son los de siempre de portátil (CPU 1020 MHz, GPU 460,8 MHz).

## Qué hay que tener

- **El NRO nuevo** de `artifacts/S7-05h-20261201/view/send/dekopon-game.nro` (`9fa096e9…`). Es privado, porque lleva código generado a partir del juego, y lleva la tabla de programas de PICA compilados como el de E111 (el registro dirá «the code library has 45 PICA programs compiled»).
- **En la SD**, lo de siempre: `playbase/` y la carpeta del juego.
- **La GPU a 460,8 MHz con sys-clk.**
- **Sin `--shots`.**
- **Que no haya un `trace.bin` viejo en `switch/mh4g/native/`.** Si lo hay, borralo antes.

## La sesión (~8 min)

| Paso | Qué hacés vos | Qué manda el agente | Tiempo |
|---|---|---|---|
| 0 | *Hotspot* encendido, Switch en portátil, GPU a 460,8 MHz. **Arranque en frío:** HOME, **X**, **Cerrar**, **R**, **Y**. Pasale al agente la IP que muestra el cargador | — | 3 min |
| J1 | No toques nada. Mirá y escuchá | **Una sola corrida:** la línea de abajo | ~4 min |
| Fin | Copiá `switch/mh4g/native/trace.bin` por MTP a `artifacts/S7-05i-20261201/consola-8/`, y **borralo de la SD**. Volvé la GPU a su frecuencia normal y apagá el *hotspot* | — | 2 min |

**Lo que hay que anotar:** si algo se ve mal, y si el registro cambió el ritmo (el agente lo compara con E114, 23,1 cuadros/s).

## La línea de `nxlink` (desde `artifacts/S7-05h-20261201/view/send/`)

La de la sesión 6 con `MH4N_PACING_TRACE_MB=32`:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 5400 --input <G2> --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_PACING_TRACE=switch/mh4g/native/trace.bin --env MH4N_PACING_TRACE_MB=32
```

- **`MH4N_GPU_COUNTERS=60` sigue haciendo falta:** sin él no hay *timestamps* de GPU, y sin ellos no hay `kGpuBegin` ni `kGpuEnd`.
- **`MH4N_PACING_TRACE_MB=32`** (2 Mi marcas): este NRO agrega unas 12 marcas por cuadro del juego (6 envíos con 2 marcas cada uno, 4 de cada pantalla, 2 de cada espera de la GPU, 2 del *presenter*) a las ~60 de siempre. La corrida de la PC dio un total que cabe en 16 MB; en la consola, con las marcas de `kGuestSleep` que ya llenaron un tercio, 32 MB dejan lugar de sobra. Si el lector avisa «BUFFER FULL?», se pierde justo el final, que es la ventana.
- **El registro de texto** (el de `nxlink`) debe traer, a los ~60 s y al final, una línea nueva:

  `GPU timeline: offset X ns, known within ±Y us over N samples`

  La **±Y** es lo bien que se sabe dónde cae cada marca de la GPU en el reloj de la CPU. **Si ±Y pasa de 1 ms**, las marcas sirven para el orden y los huecos grandes, pero no para los de menos de eso, y el lector lo dice. Si la línea dice «no samples», no hubo *timestamps* y la corrida no sirve para esto.

## Qué mira el agente

Con `python -I tools/pacing_report.py artifacts/S7-05i-20261201/consola-8/trace.bin` (la misma ventana de la aldea, desde el cuadro 2400), las secciones 1 a 5 de siempre, y la **6, «THE GPU'S TIMELINE»**, nueva. Primero, que la conversión sea creíble:

- la línea `GPU timeline: ... known within ±Y us` del registro;
- en la sección 6, el aviso «BEGAN BEFORE ITS SUBMISSION BEGAN» **no** debe aparecer: si aparece, la hipótesis de que el reloj de la GPU y el de la CPU (CNTPCT) comparten la fuente **no se sostiene** (la GPU habría empezado un trabajo antes de que se lo enviaran), y los huecos más cortos que ese desfase no valen. Se mide entonces la deriva con el reloj de la GPU contra el de la CPU, y no se sigue por este camino.

| Pregunta | Qué se mira (sección 6) | Si da esto, significa | El paso siguiente |
|---|---|---|---|
| **¿La GPU queda quieta?** | «GPU busy», «idle gaps» (total y % de la ventana) y la «idle per game frame» | **Huecos de ~35 % de la ventana** (como el 36 % que dejan los *timestamps*): la GPU queda quieta | Ver el motivo, abajo |
| | | **Huecos de menos de ~5 %**: no queda quieta. El 64 % de E115 no era la ocupación real. La GPU hace trabajo que no se mide | Marcar el principio y el fin de **cada** envío, no sólo de cada pantalla, y el *presenter* en particular |
| **¿Por qué queda quieta?** | «why the GPU was idle» | **«nothing submitted yet» domina:** la GPU espera a la CPU del *renderer*. El *renderer* envía tarde porque está esperando en `PaceGpu` (que limita a 2 cuadros en vuelo) o grabando | Probar `--env MH4N_GPU_FRAMES=3` (el tope de cuadros en vuelo de `PaceGpu`) y comparar el ritmo y los huecos |
| | | **«already submitted, not started» domina:** había trabajo enviado y la GPU no lo empezó: una dependencia, un semáforo, o el candado de la cola. Mirar «presenter ... held the queue»: si las esperas del candado y los huecos coinciden, el *presenter* (`vkQueuePresentKHR`, que bloquea) frena al *renderer* | Sacar el `present` de debajo del candado de la cola, o pasar el envío del *presenter* a otra cola |
| | | **«other» domina** (enviado durante el hueco, empezado mucho después): latencia del *driver* o de la cola, no de nuestro código | Medir la latencia de envío (`submission latency`) y compararla con la de otros *drivers*; ya no es cosa del *renderer* |
| **¿De qué espera `PaceGpu`?** | «the renderer's waits for the GPU», con cuánto de cada espera la GPU estaba ocupada o quieta | **La GPU quieta durante la mayor parte de la espera:** la espera no es por trabajo medido por los *timestamps*. Es por algo que no vemos (trabajo del *presenter*, una barrera, el propio fin del envío) | Mirar a qué envío espera (`since_submit`: cuánto antes se hizo y cuánto después terminó) y si es el del *presenter* |
| | | **La GPU ocupada durante toda la espera:** la espera es por trabajo real de la GPU. Entonces la GPU sí es el límite, y la palanca es bajar su trabajo (E115) | Aligerar lo que la GPU dibuja por cuadro |
| **¿El *presenter* gasta GPU que no vemos?** | «presenter: ... N idle gaps have one of its submissions inside» | **Muchos huecos con un envío suyo adentro:** su trabajo ocupa la GPU sin *timestamps* | Ponerle *timestamps* a las composiciones |

**Lo que el lector no puede decir:**
- **Qué trabajo hace la GPU entre dos pantallas**, aunque sepa que lo hace: los *timestamps* son sólo del principio y el fin de cada pantalla. Los envíos del *presenter* y las exportaciones de archivos de sincronización (`kFenceSubmit`) se ven, pero no se miden en la GPU.
- **Si el reloj de la GPU y CNTPCT son uno solo.** El parche lo supone y lo mide (el hueco del intervalo y los avisos), pero no lo prueba: sólo el orden de los envíos contra los comienzos lo desmiente.

El agente anota el resultado como el experimento siguiente de [`EXPERIMENTOS.md`](../EXPERIMENTOS.md), con la salida de la sección 6 y la línea `GPU timeline:` del registro.
