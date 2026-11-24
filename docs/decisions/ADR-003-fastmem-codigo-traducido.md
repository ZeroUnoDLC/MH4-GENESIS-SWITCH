# ADR 003 · *Fastmem* para el código traducido

**Estado:** aceptada por el director el 2026-11-23, con M1 en tres etapas (la 2, condicional), como primera línea del [sprint 3](../roadmap/SPRINT-03.md). Cambia cómo el código traducido ve la memoria del invitado, que según `AGENTS.md` es una decisión de arquitectura. La etapa 0 se cumplió en E46. La etapa 1 (S3-02) es correcta, pero no acelera el mapa grande (E47), así que **se reabre** por su condición de revisión: falta decidir la etapa 2. E48 mide que M2 ahorraría ~3–4,5 ms por cuadro, pero también que el mapa grande dibuja el doble de cuadros por VBlank que la aldea. En E49, el "CPU Clock" de Dekopon a 35 % lleva el mapa grande a tiempo real sin tocar el código traducido, así que **la etapa 2 queda aplazada**: no hace falta a 1×, y se retoma si 2× o 3× necesitan CPU.

**Contexto.** En el mapa grande, la CPU del juego no llega a tiempo real: ~16 ms por VBlank y ~84 % de velocidad (E43, E44). E45 muestra que el aumento frente a la aldea es volumen de código: ×1,83 llamadas y ×1,65 accesos a memoria (750 000 por VBlank), repartidos en cientos de funciones. La VFP crece ×1,29 y las salidas al host poco. Para llegar a tiempo real hacen falta ~3 ms menos de CPU por VBlank.

Hoy, cada acceso del código traducido (`rc_rd32p` y compañía en el `recomp.h` de `0004`) hace cuatro cosas:
1. Carga el puntero de su página desde la tabla de páginas de Dekopon, que tiene 2²⁰ entradas de 8 bytes, es decir, 8 MiB. No cabe en los 2 MB de L2 del Tegra X1.
2. Comprueba que el puntero no sea nulo.
3. Comprueba que el acceso no cruce de página.
4. Lee o escribe.

Son ~8 instrucciones por acceso (E25), más un fallo de caché cuando la entrada de la tabla no está en L2. El coste por acceso sube de ~25 a ~30 ns del mapa pequeño al grande (E45), lo que encaja con más fallos de caché.

**Lo que ya existe en Dekopon** (`core/arm/dynarmic/horizon_arena.cpp`, `core/memory.cpp`, `citra_switch/horizon_exception.cpp`):
- **Memoria duplicable.** La RAM del invitado (FCRAM y demás) se reserva como `AliasCodeData` (`svcMapProcessCodeMemory` y después `svcSetProcessMemoryPermission`), porque Horizon sólo deja duplicar memoria en ese estado.
- **La arena.** Una ventana de 4 GiB de direcciones del host (`virtmemFindAslr`) que espeja, página a página, el camino rápido de la tabla de páginas (`svcMapProcessMemory`). Sus páginas de RAM normal están mapeadas, y las especiales quedan sin mapear: las que cachea la GPU, los registros y lo no mapeado. `UpdateArenaRange` la mantiene al día cada vez que una página cambia.
- **Los fallos.** Un acceso a una página sin mapear produce un fallo del procesador. `HorizonExceptionDispatch` lo atrapa y le pide a Dynarmic que redirija el PC, porque Dynarmic reescribe su propio código para mandar ese acceso por el camino lento.
- **Cuándo se activa.** Sólo con `fastmem=true`, que hoy sólo trae el preset Ultra.

**El problema para el código traducido.** Nuestro código lo compila GCC y no se reescribe en tiempo de ejecución, así que el mecanismo de fallos de Dynarmic no le sirve tal cual. Además, el juego lee páginas especiales miles de veces por VBlank: entre 2 400 y 3 700 lecturas de páginas cacheadas por la GPU (E30, E35, E45), que hoy van por el camino lento sin fallos. Un fallo por cada una costaría microsegundos de excepción del kernel cada vez.

**Decisión propuesta: arena con mapa de bits, sin fallos (M1), en tres etapas.**

0. **Validar la arena en esta consola.** Que el híbrido active el `fastmem` de Dekopon para una corrida, con el mismo truco de activar y restaurar de S2-16. Comprobar en el log que se crea la arena ("Fastmem arena: 4096 MiB") y que el juego corre igual, sin cambiar todavía el código traducido. Así se ve si los SVC necesarios están disponibles en modo aplicación y si la memoria alcanza.
1. **M1.**
   - `UpdateArenaRange` mantiene, además, un **mapa de bits de 128 KiB** (un bit por página) de las páginas espejadas en la arena.
   - Los accesos de `recomp.h` comprueban ese bit y leen o escriben directamente en `base + dirección`.
   - Las páginas especiales siguen por el camino lento de hoy, sin fallos.
   - Los accesos que cruzan página también van por el camino lento, como hoy.

   La tabla de 8 MiB sale del camino rápido y la sustituye un mapa de bits que cabe holgado en L2. El contrato de coherencia del ADR 002 no cambia, porque las páginas que cachea la GPU no están en la arena.
2. **M2, sólo si M1 no alcanza:** *fastmem* completo, sin comprobación por acceso, con una nueva revisión de este ADR. Necesita tres cosas:
   - accesos en ensamblador en línea, con una tabla de excepciones al estilo de Linux (`__ex_table`) que lleve cada sitio que falla a su arreglo;
   - un enlace en `HorizonExceptionDispatch` antes de Dynarmic;
   - mapear en sólo lectura las páginas cacheadas que la GPU no escribe, para no fallar miles de veces por VBlank. Que Horizon permita ese mapeo de sólo lectura sobre un alias está por comprobar.

**Implementación de la etapa 1 (S3-02).** Cuatro parches, cada uno con su generador en `tools/`:
- **`0007` (`dekopon_fastmem.py`)**, en Dekopon: `UpdateArenaRange` mantiene un **mapa de un byte por página** (1 MiB). Apaga una tanda de páginas antes de quitar su alias, y si el `UnmapAlias` falla, la tanda queda apagada. Las enciende después de un `MapAlias` correcto. `Core::HorizonFastmem` publica el mapa junto a la arena activa, así que `core/memory.h`, que incluyen 61 ficheros, no cambia.
- **`0002` (`port_switch.py`)**, en el puente de la CPU: `SetPageTable` copia la base de la arena y el mapa en dos campos nuevos de `RCtx`. `System::Load` llama a `EnableFastmem` antes de `SetCurrentProcess`, así que los núcleos ya ven la arena. El generador reproduce el `0002` anterior byte a byte y quedó versionado.
- **`0008` (`recomp_arena.py`)**, en el `recomp.h` de `0004`, sólo con `RC_PAGED` en Switch (`RC_ARENA`):
  - cada acceso mira el byte de su página y lee o escribe en `arena + dirección`;
  - si no hay byte o el acceso cruza de página, va fuera de línea por la tabla de páginas (`rc_arena_miss_*`) y después por el camino lento de siempre.

  El C generado no se vuelve a emitir: ya redefine `RC_PAGES` como `rc_pages`, la copia que toma `RC_ENTRY`, y esa copia pasa a ser la arena y su mapa.
- **`0003` (`recomp_stats.py`)** cuenta los accesos de los dos juegos de accesores.

**Un byte por página, no un bit.** Este es el único cambio frente a la decisión. El C del juego tiene **1,6 millones de accesos** (927 782 `rd32` y 506 397 `wr32`, entre otros). Comprobar un bit en AArch64 cuesta cinco instrucciones: desplazamiento, carga, extracción del índice, desplazamiento por registro y salto. Comprobar un byte cuesta tres, las mismas que la comprobación del puntero de hoy. El bit sumaría unos 12,8 MB de código justo donde E45 señala el volumen de código. Una sonda sintética compilada como el C del juego (`-O1`, devkitA64) da **las mismas 7 instrucciones por acceso de 4 bytes que la tabla de páginas**, y una menos en los de 1 byte, porque la arena no necesita separar el desplazamiento dentro de la página. Además, la carga del dato ya no depende de la carga de la tabla: su dirección es `arena + A`, así que el procesador la emite en paralelo con la comprobación. El mapa de 1 MiB sigue siendo ocho veces menor que la tabla. Su parte caliente es pequeña: 30 MiB de memoria tocada ocupan ~7,5 KiB del mapa, frente a ~60 KiB de la tabla.

**Por defecto.** El híbrido con `--cpu recomp` activa el `fastmem` de Dekopon para la corrida y restaura el valor del usuario, como en S2-16. `--no-fastmem` lo apaga para comparar. Sin arena, el mapa queda a cero y cada acceso sale de línea hacia la tabla de páginas, así que va más lento que antes de S3-02. El primer `AfterRunLoop` imprime cuántas páginas espeja la arena, y con `--perf` vuelve a imprimirlo, cada ~10 s, cuando el número cambia.

**Límite conocido.** Cargar un estado guardado de Dekopon reescribe los punteros de la tabla sin pasar por `UpdateArenaRange`. Al *fastmem* de Dynarmic le pasa lo mismo. El resto de escrituras sí pasa por esa función: `MapPages`, los puntos de observación, `RasterizerMarkRegionCached` y `VMManager::Reset`, que llega a ella a través de `UnmapRegion`. El híbrido no usa estados guardados.

**Resultado de la etapa 1 (E47).** En la consola, M1 corre sin errores ni paradas. La comparación A/B se hizo con el NRO de E46 (la misma memoria del invitado, accesos por la tabla de páginas), quieto en los mismos puntos:
- **Zona lenta del mapa grande:** `cpu_ms` por VBlank de 15,733 ± 0,015 con E46 y de **15,740 ± 0,011 con M1, es decir, 0,0 %**.
- **Aldea:** −1,6 % por cuadro del juego.

Así que la hipótesis del contexto era falsa. La carga de la tabla de 8 MiB y su espera no eran el coste, porque el procesador ya las ocultaba fuera de orden. La cifra de ~25–30 ns por acceso de E45 es `cpu_ms` dividido por los accesos, que incluye todo el código; no mide lo que cuesta un acceso. Lo que M1 no cambia son las 7 instrucciones de cada acceso, y eso es lo único que M2 quitaría (quedarían 1 o 2). M1 se mantiene activado por defecto: es correcto, gana un poco en la aldea y es la base que necesita M2 (la arena y su mapa).

**Lo que pesan las instrucciones de cada acceso (S3-02b, E48).** Dos NRO de experimento repiten la comprobación de página de cada acceso (`0009`, +3 y +6 instrucciones), comparados con M1 en la misma sesión y en el mismo punto fijo:
- **Cada instrucción añadida a cada acceso cuesta ~0,7 ms por cuadro del juego**, en el mapa grande y en la aldea por igual. Cuadra con ~750 000 accesos por cuadro a ~1 ciclo por instrucción.
- Si quitar ahorra lo que agregar cuesta, **M2 daría ~3–4,5 ms por cuadro**, más de los 2,6 ms que le faltan al punto fijo.

La misma sesión mostró algo que cambia el contexto de este ADR: **por cuadro, el mapa grande cuesta sólo un 8 % más que la aldea.** Lo que se dobla por VBlank es el número de cuadros. A 1×, el juego hace un cuadro por VBlank en el mapa grande y ~0,43 en la aldea. El C traducido cobra un ciclo emulado por instrucción, así que el ARM11 emulado parece más rápido que el real y el cuadro cabe en un VBlank. El "CPU Clock" de Dekopon escala ese cobro. Por eso, **la etapa 2 queda en espera de S3-02c**, que prueba esa palanca sin tocar el código traducido:
- Si el mapa grande llega a tiempo real así, M2 pasa a ser margen de CPU para las resoluciones altas, y compite con la GPU por prioridad.
- Si no llega, M2 está justificada con la medición de E48.

**Resultado de S3-02c (E49).** Con el reloj a 35 %, el mapa grande va a tiempo real a 1×: 105 % quieto, caminando y jugando, con ~4 ms de CPU libres por VBlank, y sin efectos visibles ni audibles según el director. La etapa 2 queda **aplazada**, con dos condiciones de retorno: que 2× o 3× necesiten CPU cuando la GPU deje de ser el límite (S3-06), o que el reloj a 35 % muestre problemas en el juego, por ejemplo con monstruos grandes en S3-04. M1 sigue activado por defecto.

**Alternativas.**
- **M1 (propuesta):** quita del camino rápido la tabla de 8 MiB y conserva una comprobación barata sobre una tabla 64 veces menor. Es el riesgo más bajo:
  - el cambio va en `recomp.h` y en `UpdateArenaRange`, sin tocar el traductor;
  - no hay fallos ni código en el manejador de excepciones;
  - no cambia la coherencia.

  La ganancia está sin medir. Viene sobre todo de la jerarquía de memoria; en instrucciones, se ahorra ~1 carga dependiente de las ~8 del acceso.
- **M2 (*fastmem* completo):** 1–2 instrucciones por acceso y la mayor ganancia, pero el mayor riesgo:
  - manejo de excepciones en código compilado por GCC;
  - el coste de un fallo en Horizon, sin medir;
  - el mapeo de sólo lectura, sin probar;
  - la interacción con el conjunto de memoria escrita por la GPU del ADR 002.
- **Seguir con la tabla de páginas** y atacar la VFP nativa (≤ ~1 ms según E45) y el coste fijo de las llamadas. No alcanza solo para los ~3 ms del mapa grande, pero se puede sumar después.
- **Una tabla de páginas más compacta sin arena** (por ejemplo, de 4 bytes por entrada). Reduce la tabla a la mitad pero sigue sin caber en L2, y necesita punteros de 32 bits a la memoria del host.

**Evidencia.**

| Experimento | Resultado |
|---|---|
| E15 | En Horizon, reservar 4 GiB de direcciones es posible; el compromiso de memoria bajo demanda (`svcMapPhysicalMemory`) no lo es. La arena de Dekopon no lo necesita: duplica RAM ya reservada. |
| E24, E25 | El coste está en la forma del código traducido. Una función ARM de 5 instrucciones ejecuta ~45 AArch64, ~8 de ellas en el acceso por la tabla de páginas. Las salidas al host suman ~1 ms. |
| E45 | En el mapa grande: ×2,0 de CPU, ×1,65 de accesos (750 000 por VBlank) y ×1,83 de llamadas, repartidos; el coste por acceso pasa de ~25 a ~30 ns. |
| E47 | M1 da 0,0 % en el mapa grande: la espera de la tabla de páginas no era el coste. |
| E48 | Cada instrucción añadida a cada acceso cuesta ~0,7 ms por cuadro. Por cuadro, el mapa grande cuesta un 8 % más que la aldea, pero dibuja un cuadro por VBlank. |
| E49 | Con el "CPU Clock" a 35 %, el mapa grande va a tiempo real a 1× jugando, sin cambiar el código traducido. |

**Verificación.**
- **Etapa 0:** el log muestra la arena creada, y la aldea y el mapa grande corren sin errores ni paradas, con el mismo `cpu_ms` (el código traducido todavía no la usa).
- **Etapa 1:** el mismo comportamiento que antes en la consola: aldea, misión y mapa grande, sin errores gráficos ni paradas del modo estricto. Además, `cpu_ms` menor en el mapa grande y en la aldea, comparado por acceso con E45 (sin contadores, en el NRO de producción o del perfilador).
- **En PC:** el modo paginado no cambia, porque M1 es un camino nuevo sólo para Switch y con la arena activa. Si `recomp.h` cambia también para PC, se repite el protocolo de equivalencia de E26.

**Riesgos.**
- Que la arena no se pueda crear en modo aplicación (SVC sin habilitar) o que la memoria duplicable choque con el presupuesto de hbloader. La etapa 0 lo detecta antes de tocar el código traducido.
- Que la ganancia de M1 sea pequeña. Se mide en la etapa 1, y M2 queda como etapa condicional.
- Que el `fastmem` de Dekopon traiga otros efectos al activarse (lo marca como «en investigación» fuera de Ultra). La etapa 0 corre el juego completo con la arena.

**Condiciones de revisión.** Se reabre si la etapa 0 falla, si M1 no da al menos la mitad de los ~3 ms necesarios en el mapa grande (para decidir M2), o si Dekopon cambia la arena o la tabla de páginas.

[ADR 002](ADR-002-sincronizacion-gpu-asincrona.md) · [Experimentos](../EXPERIMENTOS.md) · [Memoria en Horizon](../platform/memoria-horizon.md)
