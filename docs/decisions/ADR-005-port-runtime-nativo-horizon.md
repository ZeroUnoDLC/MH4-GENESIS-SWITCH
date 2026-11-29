# ADR 005 · Port del runtime nativo a Horizon

**Estado:** aceptada por el director el 2026-11-28, **con la etapa 0 salteada**: se va directo a la etapa 1, sin la prueba B ni la B′ (ver la revisión al final). Se escribió como propuesta el mismo día. Es la escalada al arquitecto que pide la [revisión de ADR-004](ADR-004-ruta-hibrido-luego-nativo.md#revisión-del-2026-11-28-c-se-adelanta) (AGENTS.md, punto 6). La decisión cambia tres cosas que afectan a otros consumidores:
- **el dueño de los servicios del sistema:** pasa del `Core::System` de Dekopon al runtime de `native` (kernel, memoria, servicios, DSP, GPU, entrada);
- **la representación de la memoria del invitado:** de la tabla de páginas con arena (`RC_PAGED` + `0007`/`0008`) a una ventana plana de 4 GiB (`RC_NATIVE`), la M2 de ADR-003;
- **el ABI del código traducido:** un `recomp.h` que funde el de `native` con nuestro `0004`.

El director aprueba la arquitectura, y la aceptó. La escalada queda registrada aquí, con las alternativas y el costo, para el arquitecto.

**Contexto.**
- **El híbrido corre el juego a 3×** con la GPU a 461 MHz (sys-clk, a mano): 31,4 FPS en los tramos tranquilos y 21–27 en las escenas pesadas, con la espera en la presentación (E86). A 3× la GPU está ocupada ~99 % (E82–E84).
- **La rama `native`**, `4115c4e`, no avanzó desde el 6 de noviembre en ninguna rama de upstream (`git fetch` del 28 de noviembre). Corre el juego **sin imagen**: CPU, kernel, servicios, DSP y las sesiones doradas. Le falta lo que dibuja el juego: `NativeRuntime` (N2b-09), la caché de superficies y el escalado (N2-15), la caché de *pipelines* (N2-16) y el *renderer* como GPU del runtime (N2b-12/13). No tiene soporte para Horizon.
- **El *renderer* jugable de 4u-native** (escalado, pantalla única, FSR 1) no está en `native`. *Inferencia:* es trabajo de khorne-hub, bajo los términos de la sección 7 de su `ADDITIONAL-TERMS`. *Pendiente:* comparar su `mh4n/` con `native/`.
- **La exploración** está en [native en Horizon](../research/native-en-horizon.md). Lo que ya está resuelto en la Switch:
  - las fibras (`0002` sobre el mismo `fiber.cpp`);
  - el enlace estático del código;
  - la superficie VI;
  - la memoria plana, con la arena de Dekopon.

  Lo adaptable: audio, entrada, archivos, Vulkan sobre NXVK y la cadena de herramientas. Lo nuevo: el anfitrión de libnx y, sobre todo, el *renderer* integrado.

**Costo observado.**

| Fuente | Dato | Lo que dice del port |
|---|---|---|
| E66, E67 (S4-07, PC) | Azahar y 4u-native cuestan parecido; sin una ventaja estable de 1,5×. El reloj de la GPU no estaba fijo (el mismo cuadro, 5,4 ms a 60/s y 3,3 a 140/s) y Azahar no pasa de 60. | No concluyente para la GPU: por eso la prueba B. |
| E78, E81 | A 3× y 307 MHz, ~49 ms de GPU por cuadro: la pasada principal ~38 ms (78 %), las de borde y la de abajo ~3, el resto ~8, del que E81 ya quitó 2,4 ms de copias. | Fuera de los dibujos quedan unos pocos ms: el techo de un nativo en la GPU. |
| E82 | 3× a 460 MHz: aldea 33,85 ms de GPU por cuadro contra 33,4 de presupuesto; misión 33,0 ms con el 11,6 % de los cuadros a 3 VBlanks. | Faltan ~1–3 ms por cuadro. |
| E83–E85 | El costo es la cantidad de instrucciones por píxel. Sin el redondeo del color por etapa del TEV: ~−4 ms por cuadro a 461 MHz. | `native` redondea en cada etapa: pagaría esos ~4 ms hasta que se le porte E85. |
| E56, E57, E59 | `fmulz` en los VS (−35 a −39 % de GPU a 1×) y la iluminación por vectores sin GS. | `native` no tiene ninguno de los dos: su generador deriva del GLSL de Azahar. |
| E86 | Producción a 3×: 97,4 % de velocidad y 28,8 FPS de media; las caídas esperan en la presentación con la CPU plana. | El límite es la GPU, no la CPU. |
| E15, E46 | `svcMapPhysicalMemory` falla; la arena de 4 GiB funciona en modo aplicación. | La ventana plana entra en Horizon. |
| E48 | Cada instrucción por acceso a memoria cuesta ~0,7 ms por cuadro. | `RC_NATIVE` ahorraría ~3,5–4 ms de CPU por cuadro (*inferencia*). Cuenta para 60 FPS, no para 3× a 30. |

**Análisis.** Un *renderer* nativo dibuja los mismos comandos de la PICA. Sin nuestros cambios, el de `native` cuesta por píxel lo mismo que el de Azahar o más. Con ellos portados, sólo puede ahorrar el trabajo fuera de los dibujos. La ganancia de un nativo está en otro lado:
- la CPU por dibujo y por acceso (60 FPS, o 2×);
- ser dueño de la presentación, que facilita la interfaz de una pantalla;
- no depender del núcleo de Azahar.

El mayor costo del port no es la plataforma (M en casi todas las piezas): es el *renderer* integrado, que upstream no escribió.

**Alternativas.**
- **N1 · `native` con *renderer* propio.** Capa de plataforma para Horizon, más escribir lo que falta en `native` (N2-15, N2-16, N2-20, N2b-09/12/13) sobre NXVK, y portar a su generador E56, E59, E81, E85 y la pantalla de abajo a escala 1.
  - A favor: cumple la regla del proyecto (todo desde `native`), sin términos adicionales.
  - En contra: es lo más caro (L + L, meses). Si upstream publica su *renderer* después, divergimos; si no lo publica, lo mantenemos solos.
- **N2 · Sobre el `mh4n/` de 4u-native, cumpliendo su sección 7.** Su *renderer* ya dibuja el juego, con escalado y pantalla única, en Android y en PC.
  - A favor: la imagen llega antes. Queda la capa de plataforma (M–L) y adaptar su *renderer* a NXVK y al A57.
  - Obligaciones (GPLv3 §7, que la regla del proyecto admite): conservar la atribución de khorne-hub, marcar la versión como modificada, no usar el nombre "4u-native" y entregar la fuente completa al distribuir.
  - *Pendiente:* clonarlo (necesita el OK del director para la red) y auditar qué es de khorne-hub, con qué licencia por archivo y qué hace su *renderer* en la X1.
- **N3 · El runtime de `native` con el `video_core` de Dekopon como GPU.** `mh4n::gpu::Gpu` refleja los puntos de entrada de `VideoCore::GPU` (D20 de upstream), así que el *renderer* afinado de Dekopon se podría enchufar detrás.
  - A favor: conserva E56–E85 y S5-06.
  - En contra:
    - por construcción no gana GPU, que es el límite de hoy;
    - la caché del rasterizador de Azahar depende de marcar páginas, y los accesos planos de `RC_NATIVE` se las saltean: la coherencia de ADR-002 se rompe (la rama `wp/N0-14-flat-memory-coherence` de upstream es una pista);
    - vive fuera de `native/`, que nunca incluye Azahar. El binario queda en GPL-3.0 o posterior. L.
- **H · Seguir en el híbrido tomando piezas de `native`**, la política original de ADR-001. La interfaz de una pantalla, con el `Overlay` y el compositor de `native` portados al presentador de Dekopon (S/M). Los menús dibujados arriba por el juego se hacen con *hooks* en cualquier ruta. M2 cuando la CPU importe.
  - A favor: lo más barato; mantiene lo medido.
  - En contra: no cambia el dueño de los servicios ni la CPU por dibujo, y sigue atado al núcleo de Azahar.
  - Es la alternativa de control.

**Decisión propuesta: por etapas, con el *renderer* decidido por datos.**
0. **Medir y auditar** (S6-02 a S6-04): la prueba B en la PC, la B′ en la consola y la auditoría de la fuente de 4u-native. El resultado va al director y al arquitecto, como pide ADR-004.
1. **La capa de plataforma sin imagen** (S6-06 a S6-10), si la etapa 0 no replantea C. Comprende:
   - la memoria sobre la arena;
   - el código `RC_NATIVE` estático;
   - el temporizador de preempción y los hilos;
   - los archivos;
   - un anfitrión mínimo de libnx en `runtime/switch_native/` (PLAN §4), fuera de `native/`.

   Es la misma para N1, N2 y N3, así que no se pierde trabajo elija lo que se elija para el *renderer*.
2. **Elegir el *renderer*** (N1, N2 o N3) con los datos de la etapa 0, el resultado de la etapa 1 y el estado de upstream.

Mientras tanto, el híbrido sigue siendo la referencia jugable y el NRO de producción, hasta que el nativo lo supere en la misma escena.

**La prueba que distingue.**
- **Para el *renderer*:** la prueba B ([protocolo](../testing/s6-prueba-b-reloj-fijo.md)). En la PC, con el reloj fijo, mide la proporción R entre Azahar y 4u-native en ms de GPU por cuadro, a 3× y 6×. En la consola, la cota O del trabajo fuera de los dibujos y la diferencia Δ de los *shaders* de `native`. Con un ahorro de menos del 13 % (R < 1,15, u O / GPU < 13 %), un nativo da menos que una palanca que el híbrido todavía tiene sin usar, la GPU a 537,6 MHz (~−14 %).
- **Para la plataforma:** el runtime de `native` en la consola, sin imagen (`Runtime::Boot` con la GPU `null`), recorre la sesión dorada G1, del encendido al título, con la misma traza de SVC e IPC que en la PC. Mide la CPU por cuadro frente al híbrido en el mismo tramo.

**Consecuencias si se acepta.**
- Durante la transición se mantienen dos runtimes: `runtime/dekopon/` (el híbrido, de referencia) y `runtime/switch_native/`. Los parches sobre `native/` (fibras, volk, plume, el anfitrión de memoria) se guardan como en `runtime/dekopon/patches/` y se rebasan con cada avance de upstream.
- **Modo aplicación obligatorio:** la memoria del invitado, el respaldo de la ventana, 240 MiB de pilas, el NRO y los *pipelines* comparten 3189 MiB. Con `RC_NATIVE`, el código del juego ocupa 113 MB de `.text` (E88).
- Una página sin mapear que toque el juego termina el proceso, como en upstream.
- `native` lee una carpeta preparada (`exheader.bin`, `code.bin`, `romfs.bin`, `update_romfs.bin`), no el `.3ds`. La prepara el usuario con sus archivos, y queda privada (PLAN §18).
- Se pierde el pegamento con Dekopon al retirar el híbrido. Se conservan el conocimiento de la X1 y NVK, el código traducido, las herramientas y las mejoras de *shaders*, que hay que portar.

**Condiciones de revisión.**
1. La prueba B o la B′ muestran un ahorro de GPU por debajo del 13 %: C se replantea por la GPU (condición 1 de ADR-004). Quedan sus otras razones (la interfaz, la CPU, no depender de Azahar), y el director elige entre H y seguir.
2. Upstream publica un *renderer* jugable en `native` (N2-15, N2b-12): N1 se abarata y se rehace la etapa 2.
3. La auditoría muestra que el *renderer* de 4u-native viene de upstream y no lleva los términos de la sección 7: N2 y N1 pasan a ser lo mismo.
4. G1 sin imagen falla en Horizon por algo que la capa de plataforma no puede resolver, como el presupuesto de memoria: se vuelve a ADR-001.
5. La meta pasa a 60 FPS: la CPU por dibujo y `RC_NATIVE` ganan peso (condición 2 de ADR-004).

## Revisión del 2026-11-28: el director saltea la etapa 0

**Decisión del director.** Elige programar ya la capa de plataforma (la etapa 1) y no hacer la prueba B ni la B′. La etapa 1 sirve igual para N1, N2 y N3, así que el trabajo sólo se perdería si después se eligiera H.

**Lo que eso deja abierto.**
- La condición 1 de ADR-004 y la condición de revisión 1 de este ADR quedan sin evaluar: no se sabe cuánta GPU por cuadro ahorraría un *renderer* nativo frente al híbrido.
- La etapa 2 (N1, N2 o N3) se elegirá sin ese dato. El [protocolo](../testing/s6-prueba-b-reloj-fijo.md) queda escrito por si el director lo quiere correr antes.
- La auditoría de la fuente de 4u-native (S6-04) sigue pendiente para antes de la etapa 2, y necesita el OK del director para clonarla. *Hecha el 29 de noviembre* ([4u-native-fuente](../research/4u-native-fuente.md)):
  - el *renderer* jugable de 4u-native es trabajo de khorne-hub, presente desde su primer commit y bajo su sección 7, así que la **condición de revisión 3 no se cumple**;
  - no trae una caché de superficies ni nuestras mejoras de GPU;
  - N2 se estima en L (semanas) y N1 en XL (meses).

**El orden de la etapa 1** ([sprint 6](../roadmap/SPRINT-06.md)):
1. primero lo que se hace en la PC: la cadena de herramientas (S6-07) y el código en `RC_NATIVE` (S6-08);
2. después, en una sola sesión de consola, las sondas de memoria y de Vulkan (S6-06, S6-10);
3. por último, el anfitrión mínimo hasta G1 sin imagen (S6-09).

## Revisión del 2026-11-29: la etapa 1 se cumple y el director elige N2

**Etapa 1, cumplida** (E90–E92). En la consola, el runtime de `native` recorre G1 sin imagen con las trazas de SVC, IPC y estado idénticas a la PC, en tres arranques en frío. Antes de eso, la consola encontró dos fallas que la PC no podía ver:
- el respaldo de la arena no arrancaba en cero;
- `std::filesystem::copy` falla sobre la SD.

**Etapa 2, decisión del director: N2.** Se porta a Horizon el *renderer* de 4u-native, cumpliendo los términos de su sección 7. Según la [auditoría de la fuente](../research/4u-native-fuente.md), es trabajo de khorne-hub y lleva escalado, caché de *pipelines*, integración de fragmentos y el *renderer* como GPU del runtime. N2 se estima en L y N1 en XL.

**Lo que se acepta con N2:**
- **Las obligaciones de la sección 7:** la atribución a khorne-hub con su página oficial, marcar la versión como modificada, no usar el nombre "4u-native" y la fuente completa al distribuir.
- **Un *renderer* que nunca corrió en la X1.**
- **Ninguna de las mejoras de GPU del híbrido:** hay que portarlas (E56, E59, E81, E85 y la pantalla de abajo a escala 1). Hasta entonces, lo esperable es que dibuje más lento que el híbrido.
- **El costo de GPU por cuadro sigue sin medir,** porque no se hizo la prueba B. La primera medida comparable, la aldea a 3× contra E82/E86, llega cuando el *renderer* dibuje.

**Se sigue en el [sprint 7](../roadmap/SPRINT-07.md).** La base del árbol pasa a ser el `mh4n/` de 4u-native, con nuestra serie de parches rebasada. La serie sobre `native` `4115c4e` se conserva como la referencia de la etapa 1.

[ADR-001](ADR-001-base-de-integracion.md) · [ADR-003](ADR-003-fastmem-codigo-traducido.md) · [ADR-004](ADR-004-ruta-hibrido-luego-nativo.md) · [Native en Horizon](../research/native-en-horizon.md) · [Prueba B](../testing/s6-prueba-b-reloj-fijo.md) · [Sprint 6](../roadmap/SPRINT-06.md)
