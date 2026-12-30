# Historial

## 2026-12-29 · v0.2.0: un instalador y una guía página por página

`mh4g-genesis` pasa a ser un instalador de un solo archivo, en español y en inglés, y una ventana que guía paso a paso. No pide administrador ni Docker.

- **Tus archivos:** cada uno se reconoce apenas se elige (otra región, otra versión, cifrado, los dos al revés).
- **Las texturas HD, sin Docker:** una carpeta, un `.zip` o un `.hdpk`, con las reglas del paquete explicadas ahí mismo. Se pueden agregar otro día.
- **Mientras trabaja:** los pasos y el tiempo que falta en palabras simples. Si algo falla, dice qué hacer.
- **Corregido:** al detener el programa quedaban archivos del compilador, con código del juego, en la carpeta temporal; `--work` borraba la carpeta que se le diera aunque tuviera otros archivos.
- **El juego es el mismo:** el NRO sale idéntico byte a byte al de la 0.1.0.

[E206](docs/EXPERIMENTOS.md)

## 2026-12-29 · v0.1.0: la primera versión pública

Se publica `mh4g-genesis.exe`, un programa de Windows que compila en la PC del jugador, con su propia copia del juego (EUR v1.1.0), el NRO para la Switch. No necesita Docker y no lleva nada del juego.

- **El juego a 2×, en portátil:** de 57 a 60 cuadros/s en el campo, y 49 con la táctil a la vista (E193, E204).
- **La GPU en portátil:** el NRO le pide solo a la consola 460,8 MHz (E203, E204).
- **El paquete:** arma un NRO idéntico byte a byte al que se jugó en la consola (E205).
- **La página del proyecto,** con la guía en español y en inglés: <https://zerounodlc.github.io/MH4-GENESIS-SWITCH/>.

[E193–E205](docs/EXPERIMENTOS.md)

## 2026-12-01 · S7-05: la aldea a 3× a ~29,5 cuadros por segundo en el runtime nativo

En la consola, con los relojes de portátil, la aldea a 3× pasó de 14–18 cuadros/s a **~29,5** (E102 → E124). El cambio que más aportó es **dibujar la pantalla de abajo a 1×** cuando se muestra a 1× o menos, como en la disposición *large*: dibujarla a 3× costaba ~10 ms de GPU por cuadro (E120, E122). Ahora el NRO la decide solo, y `--gpu-bottom-1x on|off` sigue mandando si se pasa. También entran por defecto en Horizon el hilo del *renderer* y la copia cero de las pantallas (`0064`), y los programas de PICA del juego compilados en la biblioteca de código (`0066`, privados). El director ve bien la pantalla de abajo.

- **Las herramientas nuevas:**
  - `--env` para el NRO;
  - los contadores sumados del *renderer*;
  - el registro de tiempos, con la línea de tiempo de la GPU y de cada envío (`0065`, `0067`, `0069`);
  - `tools/pacing_report.py`;
  - `tools/audio_align` para el audio.
- **Lo que no cambió:** el límite más cercano ahora es la CPU del *renderer* (31 ms por cuadro), así que 30 parejos todavía no están asegurados.

[E102–E124](docs/EXPERIMENTOS.md)

## 2026-11-29 · S7-04: la primera imagen del runtime nativo en la consola

El runtime nativo, con el *renderer* de 4u-native (khorne-hub, versión modificada), dibuja MH4U del encendido al título en la Switch. Lo presenta el `swapchain/` de `native` sobre VI con NXVK, sin OpenGL. El director vio el título correcto en el panel, y las tres capturas que se abrieron lo muestran:
- **la GPU:** 1,6–3,3 ms por cuadro a 1× en el título (corregido, E104);
- **la caché de *pipelines*:** la segunda corrida arranca sin compilar nada;
- **la base nueva:** G1 determinista da las mismas trazas que E92;
- **el audio y la entrada de la consola:** funcionan.

La consola mostró cuatro fallas que la PC no da: una caída en el arranque que no se repitió en frío (probablemente un *heap* heredado entre NRO, sin probar), la lectura del contador virtual de la CPU, `present_wait` en la superficie VI de NXVK y `pthread_detach`, que libnx no implementa. [E95–E98](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-12: el *geometry shader* de la iluminación, medido

`--no-gs` apaga el *geometry shader* con el que Dekopon corrige los cuaterniones de la iluminación por fragmento. A 3× sube los FPS un 8–12 %, pero el sombreado de superficies curvas, como el arma, cambia a la vista, así que queda encendido por defecto. Jugando ~13 minutos con el ritmo nuevo (CPU al 100 % y tope de 30), el juego va a 30 cuadros parejos, y el peor 1 % de los cuadros de la aldea bajó de 52 a 38 ms. La conversión y2r con NEON sólo acorta el video de introducción. [E53](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-09, S3-10 y S3-11: 30 cuadros parejos, y adónde va la GPU

- **El ritmo definitivo.** La CPU emulada al 100 % con el tope del propio juego en 29,92 FPS da 30 cuadros parejos y tiempo real en la aldea y en el mapa grande. El reloj a 35 % dejaba cuadros disparejos.
- **Adónde va la GPU.** El perfilador mide la GPU de cada pasada de render. A 3×, la pantalla de arriba se lleva el ~80 %, y buena parte de ese tiempo no depende de la resolución.
- **y2r con NEON.** La conversión de imágenes que el juego pide usa NEON, y da exactamente los mismos píxeles que antes.

[E52](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-06 y S3-09: cuánto cuesta 3× en la GPU, y el tope de FPS del propio juego

- **El tope de FPS del propio juego.** El híbrido usa por primera vez los puntos de enganche que ya trae el código del juego. `--fps-cap` fija ese tope y `--no-filters` salta los filtros pesados de postproceso. En el mapa grande, el tope a 30 con la CPU emulada al 100 % da 30 cuadros parejos a tiempo real, con menos CPU y menos GPU que el reloj a 35 %. En la aldea todavía pierde algo de velocidad.
- **El costo de la resolución.** Medida bien la GPU (su reloj cuenta a 614,4 MHz), un cuadro del mapa grande cuesta ~20 ms a 1×, ~36 a 2× y ~65 a 3×. 2× a 30 FPS está cerca; 3× necesita la mitad del trabajo de GPU.

[E51](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-07: de dónde vienen los tirones de carga

Con `--perf`, el híbrido informa cada segundo del trabajo del caché de texturas en el hilo de GPU, de las esperas del juego a la GPU, de los huecos entre imágenes presentadas y de cada llamada al sistema de 4 ms o más. `tools/load_report.py` lo resume. En 15 minutos de aldea y misión, los tirones de más de 100 ms son de dos tipos:
- El juego abre carpetas de sus datos guardados en la SD: al arrancar, en la zona de StreetPass y al guardar.
- La decodificación de texturas en los cambios de zona, que la transición del juego tapa.

A 1× casi no se perciben. [E50](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-02c: el mapa grande a tiempo real

Con el "CPU Clock" del menú rápido de Dekopon a 35 %, el mapa grande va a velocidad completa a 1×: quieto, caminando y en ~7,5 minutos de peleas, con una media de 104,9 % y sin cambios en el audio ni en las animaciones. Al 100 %, la CPU emulada es más rápida que la de la consola, así que el juego dibujaba un cuadro por VBlank y se quedaba en ~79–89 %. Cada línea `perf` lleva ahora `clk=` con el valor en vigor. Siguen los tirones al cambiar de zona. [E49](docs/EXPERIMENTOS.md)

## 2026-11-24 · S3-02b: tiempos de cada cuadro en el log de rendimiento

Con `--perf`, cada línea `perf` lleva ahora la resolución interna (`res=`) y va seguida de una línea `mh4g-ft` con la duración de cada cuadro del juego. `tools/frame_times.py --log` calcula con ellas la media, p95, p99 y los intervalos de más de 50 ms, por tramo. La primera medición mostró dos cosas:
- Cada instrucción que se añade a los accesos a memoria del código traducido cuesta ~0,7 ms por cuadro.
- En el mapa grande, el juego dibuja un cuadro por cada VBlank, el doble que en la aldea.

[E48](docs/EXPERIMENTOS.md)

## 2026-11-23 · S3-02: el código traducido accede a la memoria por la arena *fastmem*

Con `--cpu recomp`, el híbrido activa la arena *fastmem* de Dekopon. Las 40 562 funciones traducidas leen y escriben la memoria del invitado en `arena + dirección`, mirando un mapa de un byte por página, sin pasar por la tabla de páginas. Corre sin errores ni paradas. En una comparación quieta contra el NRO anterior, la aldea gasta un 1,6 % menos de CPU por cuadro, y la zona lenta del mapa grande no cambia (15,7 ms por VBlank, 88 % de velocidad). `--no-fastmem` la apaga. [E47](docs/EXPERIMENTOS.md)

## 2026-11-23 · S2-24: sin tirones por shaders nuevos

Los congelamientos de medio segundo tenían dos causas: la compilación de shaders la primera vez que aparece un efecto (el primer golpe a un monstruo) y la carga de texturas al cambiar de zona. Con la compilación asíncrona de Dekopon (`--async-shaders`), los shaders se compilan sin frenar el juego. Además, ahora los dibujos chicos (iluminación, pantalla completa) esperan su shader, como hace Azahar fuera de Switch, para que no aparezcan zonas oscuras. En zonas nuevas, 8,6 s de compilación ya no congelan nada. Queda algún parpadeo ocasional la primera vez que aparece cada efecto. [E42–E44](docs/EXPERIMENTOS.md)

## 2026-11-23 · ADR 002 cerrado: 16 minutos de juego sin errores

El NRO de producción, sin perfilador ni interruptores, recorrió video, título, aldea, menús, guardado y la primera misión sin errores gráficos, cierres ni paradas del modo estricto. La misión fue a velocidad completa el 96 % del tiempo, con picos de 51 FPS. Quedan congelamientos de ~0,5 s que no vienen de la CPU del juego, y bajones de CPU en momentos de mucha lógica. [E41](docs/EXPERIMENTOS.md) · [ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md)

## 2026-11-22 · ADR 002, pasos 2 y 3: la aldea a velocidad completa sin interruptores

El híbrido usa por defecto la GPU asíncrona de Dekopon, sin tocar la configuración guardada (`--sync-gpu` la apaga). Las lecturas de la CPU sólo esperan al hilo de GPU si tocan memoria que la GPU escribió. Esa memoria la anotan la caché del rasterizador y los comandos de GSP, y en la aldea son 6 zonas y 3 MiB. Sin ningún interruptor, la aldea va a 28,8 FPS a velocidad completa, sin una sola espera de lectura, y el arreglo no cuesta nada medible por dibujo. Con la GPU síncrona, todo sigue como antes. Los experimentos `--flush-no-wait` y `--async-gpu` quedan sustituidos. [E38–E40](docs/EXPERIMENTOS.md) · [ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md)

## 2026-11-22 · ADR 002, paso 1: los VBlanks repetidos ya no esperan a la GPU

Primer arreglo definitivo del ADR 002, en un parche nuevo que se aplica en todos los builds (`0006`). Cuando un VBlank no trae cuadro nuevo, Dekopon envía el trabajo a la GPU sin esperar a que termine, como ya hacía con los cuadros que presenta. En la aldea, con la GPU asíncrona, el hilo de GPU pasa de esperar 25,4 ms por cuadro a 0,24, y el juego va a 30 FPS a velocidad completa. El experimento `--dup-flush` queda retirado. [E37](docs/EXPERIMENTOS.md) · [ADR 002](docs/decisions/ADR-002-sincronizacion-gpu-asincrona.md)

## 2026-11-22 · S2-22: los tres arreglos hacen falta

Con la GPU síncrona de Dekopon y sólo el arreglo de los VBlanks repetidos, la aldea va a 27,6 FPS con la emulación al 46 %: cada VBlank gasta 20,2 ms de emulación de GPU en el mismo hilo que el juego. La GPU asíncrona es imprescindible, y con ella el arreglo de las lecturas de E35. [E36](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-22: en la aldea hace falta el arreglo de coherencia

Con la GPU asíncrona y `--dup-flush`, pero sin `--flush-no-wait`, la aldea cae a 26 FPS con la emulación al 44 %: el hilo de emulación vuelve a esperar 22,8 ms por cuadro en lecturas de memoria que no descargan nada de la GPU. Con la GPU asíncrona, el arreglo correcto de esas esperas es necesario. [E35](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-21: la aldea a 31 FPS

Con un experimento del build del perfilador (`--dup-flush`), los VBlanks sin cuadro nuevo se envían a la GPU sin esperar a que termine, como ya se hacía con los que se presentan. Junto con la GPU asíncrona y el experimento de E31, la aldea pasa de 20 a 31 FPS a velocidad completa: el juego entrega un cuadro cada dos VBlanks (según E36, por la GPU asíncrona, no por un tope del juego). La GPU real sigue gastando ~15 ms por cuadro. Son experimentos; los arreglos definitivos quedan pendientes de un ADR. La aldea es la escena de referencia desde hoy. [E34](docs/EXPERIMENTOS.md) · [Aldea](docs/performance/aldea.md)

## 2026-11-22 · S2-20: la GPU real está ociosa; la cola se serializa

El build del perfilador mide con marcas de tiempo de Vulkan cuánto trabaja la GPU de la Switch. En la aldea son ~15 ms por cuadro del juego, el 30 % del tiempo, pero el juego va a 20 FPS con la emulación a tiempo real. La espera está en un solo sitio: cuando un VBlank no trae cuadro nuevo, Dekopon no lo presenta y llama a `scheduler.Finish()`, que espera a que la GPU termine todo, dos veces por cuadro del juego. [E33](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-19: el límite no es el vsync

Con `--no-vsync` (sólo en el build del perfilador, sin tocar la configuración), la swapchain usa el modo immediate, pero la escena quieta sigue en 42 cuadros por segundo. La presentación y el hilo de GPU esperan lo mismo que con vsync. Falta medir el tiempo real de la GPU por cuadro. [E32](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-18: el techo sin las esperas inútiles

Un experimento del build del perfilador (`--flush-no-wait`) deja que las lecturas chicas de la CPU no esperen al hilo de GPU. En la escena quieta, la emulación pasa del 69 % al 92 % de velocidad, pero los cuadros visibles siguen en 42 por segundo: el límite pasa al hilo de GPU, que espera a la GPU real y a la presentación. No es un arreglo: sería incorrecto si el juego leyera algo escrito por la GPU. [E31](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-17: qué espera al hilo de GPU

El build del perfilador registra la pila y el motivo de cada espera al hilo de GPU, y `tools/wait_report.py` la resuelve con los símbolos del ELF. En la escena quieta, los 9,7 ms de espera por cuadro son lecturas de 4 bytes del código del juego sobre cinco zonas de memoria; una de ellas, una vez por cuadro, se lleva el 69 %. Ninguna lectura descarga datos de la GPU: Dekopon vacía la cola antes de comprobar si hace falta. [E30](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-16: la GPU asíncrona, probada en la escena quieta

`--async-gpu` enciende la GPU asíncrona de Dekopon para una corrida sin tocar la configuración guardada. La imagen es la misma y el video pasa de 20,0 a 21,6 FPS, pero la escena quieta sigue en 41: el hilo de emulación espera al hilo de GPU 10,1 ms por cuadro, mientras ejecuta el código del juego. Dekopon vacía la cola de la GPU cada vez que la CPU lee memoria que usa la GPU; falta saber qué lectura del juego provoca las esperas. [E29](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-15: la GPU de la escena quieta es trabajo de CPU

Con el perfilador por zonas de Dekopon (`PROF=1`), el cuadro de 24,4 ms de la escena quieta se reparte en 12,4 ms de CPU del juego, 10,5 de GPU, 1,0 de SVC y 0,4 de audio, todo en el mismo hilo. De la GPU, sólo 0,55 ms son espera. El resto es emulación PICA (3,2 ms), gestión de Vulkan en 353 dibujos por cuadro (5,2) y subida de vértices (1,5). La CPU casi no espera a la GPU de la Switch. [E28](docs/EXPERIMENTOS.md) · [Reparto](docs/performance/reparto-escena-quieta.md)

## 2026-11-22 · S2-14: flags sólo donde se leen

El traductor calcula, por función, qué flags NZCV se leen después de cada instrucción, y deja de guardarlos en retornos, llamadas y SVC cuando nadie los va a leer. Además lee la tabla de páginas una vez por función y aparta los caminos lentos. En PC se comporta igual que antes en las 40 562 funciones y en el juego. En AArch64, el código baja un 15 %: la función más llamada pasa de 48 a 39 instrucciones. En la consola, la escena quieta pasa de 31 a 42 FPS: el código del juego gasta 11,9 ms de CPU por VBlank, frente a 20,1 antes y 14,2 con Dynarmic. El video inicial pasa de 15,8 a 19,7 FPS. [E26, E27](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-11: tiempo de CPU medido en el núcleo

`--perf` separa el tiempo del código del juego en los núcleos (`cpu_ms`) del resto del hilo de emulación (`other_ms`). En la misma escena quieta, el código traducido gasta 20,1 ms por VBlank y Dynarmic 14,2. En el video inicial el traducido es unas 2,6 veces más rápido. [E23](docs/EXPERIMENTOS.md)

## 2026-11-22 · G08: el juego corre en Switch con su código traducido

En la consola, el híbrido con las 40 562 funciones traducidas llega del arranque a la partida sin ninguna parada del modo estricto, y se comporta como el Dekopon de control. El medidor `--perf` muestra que el juego va a ~55 % de velocidad con los dos backends. En el video inicial, que es CPU pura, el código traducido necesita unas 2,5 veces menos tiempo que Dynarmic. hbloader deja 2926 MiB y el juego usa como máximo 950. [E22](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-04: el código del juego dentro del NRO

Las 40 562 funciones traducidas del juego se compilan para AArch64 y se enlazan estáticamente en el híbrido, sin avisos sobre el código. El build tarda 26 minutos, el enlace 45 s, y el NRO pesa 267 MB. Lleva además el medidor `--perf` de S2-10, que aún no se ha ejecutado. El NRO contiene código del juego y no sale del equipo del director. [E21](docs/EXPERIMENTOS.md)

## 2026-11-22 · S2-07 y S2-08: salida automática y guardas de pila

Con `--exit`, el híbrido sale de Dekopon cuando el programa invitado termina, y nxlink se cierra solo. Las pilas de fibra tienen una página de guarda. En Switch, `svc_test` sigue dando la salida de E10. [E16](docs/EXPERIMENTOS.md)

## 2026-11-22 · Cierre del sprint 1: ruta híbrida

El director acepta el ADR 001: Dekopon conserva su sistema y sustituye sólo la CPU por el backend recompilado de MH4UltimateDC. `native` queda como fuente de componentes. La decisión se apoya en E10 y E13–E15, y define tres condiciones de revisión. [ADR 001](docs/decisions/ADR-001-base-de-integracion.md)

## 2026-11-22 · G07, memoria en Horizon

`tests/memory_probe.c` mide en Switch el presupuesto según el modo de lanzamiento (aplicación 3189 MiB, applet 394 MiB) y qué partes del contrato de memoria de `native` ofrece Horizon a un homebrew. La reserva de 4 GiB cabe, pero el compromiso bajo demanda (`svcMapPhysicalMemory`) falla con `InvalidState`. `svcMapMemory` y `svcSetMemoryPermission` sí funcionan. [E15](docs/EXPERIMENTOS.md) · [Tabla](docs/platform/memoria-horizon.md)

## 2026-11-21 · G06b, accesos que cruzan una página

`tests/guest/page_test.c` y `tools/build_guest.py` comprueban lecturas y escrituras desalineadas, dobles, múltiples y VFP que cruzan el borde de una página de 4 KiB. Las cuatro combinaciones (PC y Switch, cada una con JIT y con recomp) dan la misma salida, y los valores se comprobaron a mano. Con esto G06 queda completa. [E14](docs/EXPERIMENTOS.md)

## 2026-11-21 · G06, código traducido dentro de Dekopon

El backend recompilado de MH4UltimateDC (`ARM_Recomp` y sus fibras) corre dentro de Dekopon en Switch 1. Lo hacen posible dos ganchos en el núcleo (`SetCPUFactory`, `SetSVCObserver`), un parche que adapta el backend a Horizon y el código de `svc_test` enlazado estáticamente. La salida es idéntica a la referencia de PC, y la traza de 73 llamadas al sistema en 4 hilos es idéntica a la de Dynarmic. [E13](docs/EXPERIMENTOS.md) · [Diseño](docs/architecture/g06-backend-recompilado.md)

## 2026-11-20 · Lector de cabeceras de volcados

`tools/rom_info.py` lee sólo la cabecera NCSD/NCCH de un volcado propio. Informa Title ID, región, código de producto, si está cifrado y si está completo, sin copiar contenido del juego. Tiene 5 pruebas sintéticas. Con él se identificó por qué Dekopon no listaba la copia del director: está cifrada. [E12](docs/EXPERIMENTOS.md)

## 2026-11-20 · G03, Dekopon de control compilado

El NRO de control de Dekopon (`dfba28f5`, Vulkan/NXVK `a5841f80`, LSFG desactivado) se compila en contenedores fijados con `tools/g03_dekopon.sh`. Es reproducible byte a byte gracias a `SOURCE_DATE_EPOCH` y se acompaña del mapa de enlace. La prueba física con el juego queda pendiente. [E11](docs/EXPERIMENTOS.md) · [Receta](docs/platform/dekopon-nxvk.md)

## 2026-11-20 · G04, referencia diferencial en PC

`mh4u_runner` (Azahar `5f3306d1` con el parche de MH4UltimateDC `68251476`) se compila en la imagen fijada de upstream mediante `tools/g04_runner.sh`. `test_port.py`: 74 aprobadas y 1 omitida, la que necesita el juego. `svc_test` produce la misma salida con JIT y con recomp, incluidos los hilos, VFP, LDREX/STREX y el mutex del kernel. [E10](docs/EXPERIMENTOS.md)

## 2026-11-20 · G05, código traducido en Switch

Las dos funciones emitidas por MH4UltimateDC (ARM y Thumb) se enlazan estáticamente en un NRO y se despachan con `rc_code_init`/`rc_call`. En PC y en Switch dan 42 y 45 con salida idéntica, sin fallback, y el destino ausente a propósito queda registrado en el contador. La sonda ABI pasa a usar el runner compartido `app/platform.c`. También se repitió G01 con herramientas dentro del proyecto (E08) y se fijaron los finales de línea LF. [E08–E09](docs/EXPERIMENTOS.md) · [Fixture](docs/recompilation/fixture-estatico.md)

## 2026-11-20 · G02c, salida remota con nxlink

Lanzada con `nxlink -s`, la sonda envía su línea JSON al PC y vuelve sola a hbmenu. Se corrigió un fatal 2168-0002 al salir: stdout y stderr seguían apuntando a un socket cuyo dispositivo ya se había eliminado. La causa se localizó con el crash report simbolizado, y el arreglo se verificó en hardware. [E07](docs/EXPERIMENTOS.md) · [Incidencia](docs/troubleshooting/nxlink-stdio-fatal-2168-0002.md)

## 2026-11-20 · G02b en portátil

Primera ejecución en Switch 1. El NRO de E05 se lanzó con nxlink en modo portátil y mostró 14 comprobaciones y cero fallos, el mismo resultado que en Windows. **+** volvió a hbmenu. El dock se pospuso a la fase gráfica. [E06](docs/EXPERIMENTOS.md) · [Lanzamiento remoto](docs/testing/lanzamiento-remoto.md)

## 2026-11-20 · G02a, NRO sintético

Compilación cruzada de la sonda ABI a `abi_probe.nro` en un contenedor devkitA64 fijado por digest. Hash `bfccc891…0d7bf9`, sin avisos, reproducible byte a byte en la misma ruta. La ejecución en consola está pendiente (G02b). [E05](docs/EXPERIMENTOS.md)

## 2026-11-20 · Relevo de planificación

Plan de ingeniería, auditoría de fuentes fijadas y primer sprint con encargos para agentes económicos. Se registraron una sonda de escritorio de 14 comprobaciones, la ejecución de dos funciones emitidas por MH4UltimateDC y diez pruebas upstream aprobadas. [Resultados y límites](docs/EXPERIMENTOS.md)
