# ADR 003 · *Fastmem* para el código traducido

**Estado:** aceptada por el director el 2026-11-23, con M1 en tres etapas (la 2, condicional), como primera línea del [sprint 3](../roadmap/SPRINT-03.md). Cambia cómo el código traducido ve la memoria del invitado, que según `AGENTS.md` es una decisión de arquitectura.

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
