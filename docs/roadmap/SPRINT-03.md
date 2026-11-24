# Sprint 3 · Jugable a tiempo real en 1×

**Estado al 24 de noviembre de 2026.** El sprint 2 cerró con el juego en la consola. La aldea va a velocidad completa, pero a ~27 FPS y con un tercio de los cuadros en 3 VBlanks (E48; [ADR 002](../decisions/ADR-002-sincronizacion-gpu-asincrona.md)). Las misiones van a velocidad completa la mayor parte del tiempo, y ya no hay congelamientos por shaders nuevos (S2-24). Hay tres límites conocidos:
- En los mapas grandes, la CPU del juego deja la velocidad en ~84–87 % (E44, E45). E48 muestra por qué: ahí el juego dibuja un cuadro por VBlank, y la aldea, uno cada ~2,3.
- Al cambiar de zona hay congelamientos por la carga de texturas (E42).
- La GPU real gasta ~15 ms por cuadro a 1×, y no se sabe cuánto crece con la resolución (E33).

**Objetivo del sprint**, según las puertas del [plan](../PLAN.md):
- **G09 y nivel 5:** la ruta jugable completa, con guardado recargable.
- **Nivel 7:** rendimiento a 1× medido con percentiles, por escena.
- **Tiempo real en el mapa grande:** el frente de CPU del [ADR 003](../decisions/ADR-003-fastmem-codigo-traducido.md).
- **Preparar 3×:** medir cómo escala la GPU con la resolución. Es la meta del director a largo plazo, y va después del nivel 7, paso a paso.

## Encargo para copiar ahora

> **Director + agente.** S3-02c: ¿el reloj de la CPU emulada lleva el mapa grande a tiempo real? Un NRO de producción que añade `clk=` a cada línea `perf`, lanzado con `--cpu recomp --perf --async-shaders`. "CPU Clock" está en el menú rápido de Dekopon, sección System: va de 25 a 400 % en pasos de 5 y se aplica en el acto.
> 1. **Aldea, quieto:** 1 minuto a 100 %, otro a 50 % y otro a 35 %. Después, volver a 100 %.
> 2. **Punto fijo** de la zona lenta, quieto y mirando hacia el mismo lado: 1 minuto a 100 %, 70 %, 50 % y 35 %.
> 3. Volver a **100 %** antes de salir, porque el menú guarda el valor.
>
> Qué se mira en cada tramo: cuadros por VBlank, velocidad y CPU por VBlank. El director anota si el juego se ve o se oye distinto (animaciones, audio, menús).
>
> Desde E47, **toda medición de CPU se hace quieto en el punto fijo de la zona lenta del mapa grande**, con una comparación A/B contra el NRO anterior en la misma sesión: así el ruido baja de ±1 ms a ±0,15 ms. `--no-fastmem` deja la arena apagada para aislar un fallo, pero no sirve como referencia de velocidad: sin arena, cada acceso sale de línea.
>
> **Envío.** `nxlink -a <IP> -s --args "<ruta del .3ds> --cpu recomp --perf --async-shaders" dekopon-game.nro` ([lanzamiento](../testing/lanzamiento-remoto.md)). El NRO siempre se llama `dekopon-game.nro`, así que pisa al anterior en la SD.

## Cola de ejecución

| Orden / estado | Responsable | Dependencias | Encargo acotado y criterio de aceptación |
|---|---|---|---|
| S3-01 · hecha (E46) | Agente + director | ADR 003 | **Etapa 0 del ADR 003:** validar la arena *fastmem* de Dekopon con el juego, sin cambiar el código traducido (ver el encargo). Detecta si los SVC de duplicación de memoria están disponibles en modo aplicación y si la memoria alcanza. E46: la arena se crea (`fastmem arena active`), y el juego corre igual que en E44, sin errores ni paradas y con el mismo `cpu_ms`. |
| S3-02 · hecha (E47) | Agente + director | S3-01 | **Etapa 1 del ADR 003 (M1):** `UpdateArenaRange` mantiene un mapa de las páginas espejadas, y los accesos de `recomp.h` leen y escriben directamente en la arena cuando su página está, con el camino de hoy para lo demás. Implementado con un byte por página en vez de un bit: son las mismas 7 instrucciones por acceso que la tabla de páginas, y el bit sumaría 2 instrucciones en 1,6 millones de accesos (ver el ADR). **E47:** correcto, sin errores, pero el A/B quieto en la zona lenta da 0,0 % (15,73 ms por VBlank en los dos), y la aldea −1,6 %. No cumple el criterio de 1,5 ms. La espera de la tabla no era el coste. Queda activado por defecto como base de la etapa 2. Criterio: el mismo comportamiento en la aldea, una misión y el mapa grande, y menos `cpu_ms` por acceso que en E45. Si no da al menos la mitad de los ~3 ms que faltan en el mapa grande, se decide la etapa 2. |
| S3-02b · hecha (E48) | Agente + director | S3-02 | **¿Pesan las instrucciones de cada acceso?** Antes de decidir la etapa 2 del ADR 003 (M2), que quitaría ~6 de las 7 instrucciones de cada acceso, se mide el efecto contrario: dos NRO de experimento con 3 y 6 instrucciones más por acceso (`0009`, `PROBE=1|2`), comparados con la base en el punto fijo de la misma sesión. Son comprobaciones idénticas a la real, que el compilador no puede quitar. La pendiente da cuánto podría ganar M2: si +3 instrucciones cuestan ~1 ms o más, M2 se justifica; si casi no cuestan, se descarta y se cambia de palanca. **E48:** cada instrucción cuesta ~0,7 ms por cuadro (+3 → +2,35 ms), así que M2 daría ~3–4,5 ms. Pero el mapa grande dibuja un cuadro por VBlank, el doble que la aldea, y su CPU por cuadro es sólo un 8 % mayor: antes de M2 va S3-02c. |
| S3-02c · en curso | Agente + director | S3-02b | **Reloj de la CPU emulada.** El C traducido cobra un ciclo emulado por instrucción, y `Timer::AddTicks` lo multiplica por `100 / cpu_clock_percentage`. Con el "CPU Clock" de Dekopon por debajo de 100 %, el cuadro del juego debería ocupar 2 VBlanks en el mapa grande, y la CPU por VBlank, bajar a la mitad. Hay que medir los tramos de la aldea y del punto fijo con `clk=` (ver el encargo). Criterio: en el punto fijo, ≥ 99 % de velocidad con ~30 FPS, sin cambios visibles en el juego, y con la aldea a la misma velocidad o mejor. Si se cumple, se decide el valor por defecto y cómo fijarlo, y la etapa 2 del ADR 003 pasa a ser margen para 2× y 3×. Si no, se decide M2 con E48. |
| S3-03 · lista | Agente + director | — | **Nivel 7, medición:** `mh4g_runtime` registra el intervalo de cada cuadro del juego, y `tools/frame_times.py` calcula media, p95, p99 e intervalos de más de 50 ms. Escenas: aldea, misión 1 y mapa grande, cinco minutos cada una y tres veces, con las cargas aparte, según la sección 19 del plan. Es la referencia contra la que se miden S3-02 y lo que siga. Hay primeros datos en E48, con un minuto por escena: la aldea a 1× tiene p95 de 51,6 ms y un 19 % de intervalos de más de 50 ms. |
| S3-04 · lista | Director | — | **G09 y nivel 5 (incluye S2-09):** menú → aldea → equipo → cacería con un monstruo → recompensa → guardado → reinicio, conservando el inventario y el avance. Además, una derrota, un cambio de área y el modo TV. Comprobar el audio. Antes, guardar una copia de la partida y de extdata fuera de la consola para poder comparar. |
| S3-05 · lista | Agente | — | **NRO jugable:** compilación asíncrona de shaders por defecto (E44), y CPU recompilada y GPU asíncrona también sin argumentos, para lanzarlo desde hbmenu. El rendimiento se guarda en un archivo de la SD. Facilita S3-04 sin la PC. |
| S3-06 · espera S3-03 | Agente + director | S3-03 | **Camino a 3×:** las marcas de tiempo de Vulkan (S2-20) a 1×, 2× y 3× en la aldea y el mapa grande. Criterio: cuánto del tiempo de GPU crece con los píxeles. Ese dato decide si 3× es posible con NXVK o si hace falta otra palanca, como deko3d o atajos de render. Primer vistazo en E48, sin marcas de tiempo: a 3×, 58 % de velocidad en la aldea y 66 % en el mapa grande, con la CPU por cuadro igual que a 1×. |
| S3-07 · pendiente | Agente | — | **Cargas de zona:** atribuir los 150–330 ms de `UploadSurface` de E42 (qué texturas, cuánto es decodificar y cuánto subir) antes de proponer sacarlas del hilo de GPU. |

Quedan para después: la VFP nativa (≤ ~1 ms según E45) y la etapa 2 del ADR 003, que esperan el resultado de S3-02c.

Al cerrar cada tarea, actualizar su estado aquí y añadir una línea en [EXPERIMENTOS](../EXPERIMENTOS.md). [Sprint 2](SPRINT-02.md) · [Plan maestro](../PLAN.md)
