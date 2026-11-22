# Reparto del cuadro en la escena quieta

Referencia para comparar los cambios de rendimiento del híbrido. Salió de E28 (S2-15): la escena quieta de E23, con recomp y el preset por defecto de Dekopon.

## Escena y método

- **Hardware:** Switch en modo aplicación, NRO lanzado con nxlink: `--cpu recomp --perf`.
- **Recorrido:** video inicial saltado, título, selección de personaje y ~2 minutos quieto, sin mover la cámara, en el primer punto jugable.
- **NRO:** el de E27 (`0004`) compilado con `PROF=1` (`tools/g06_hybrid.sh`). Incluye el perfilador por zonas de Dekopon y las zonas de `0005`.
- **Medida:** el perfilador da el tiempo propio de cada zona por hilo, sin contar sus zonas hijas, y saca un informe cada 10 s. «Cuadro» es un cuadro que el juego entrega a GSP; en esta escena coincide con la VBlank.
- **Promedio:** `python tools/zone_report.py <log> 14 30` promedia los informes 14 a 30.
- **Ajustes:** Vulkan a 1×, shaders por hardware, GPU asíncrona desactivada, `shaders_accurate_mul` activado y vsync.

El perfilador cuesta ~0,7 ms por cuadro, casi todos dentro de la GPU. Por eso estos 40,8 FPS valen 42,0 sin él (E27).

## Hilo de emulación, ms por cuadro

17 informes (170 s). Los 175 cuadros medidos con `--perf` dan una VBlank de 24,51 ms de media (24,29–25,84) y `cpu_ms` de 11,89 (11,80–11,97).

| Parte | ms | Zonas |
|---|---:|---|
| Bucle de núcleo | 12,42 | `Core/Run loop` (CPU del juego, `cpu_ms` 11,89, y planificador) |
| Emulación PICA | 3,24 | lista de comandos 1,54 · dibujo 0,98 · preparación de shaders 0,66 · transferencias 0,06 |
| Estado de Vulkan por dibujo | 5,23 | resto de `Draw` 2,06 · unidades de textura 1,05 · superficies del framebuffer 1,02 · pipeline 0,57 · LUTs y uniforms 0,50 · inicio del render 0,03 |
| Subida de vértices | 1,53 | arrays 1,16 · preparación de VS y GS 0,19 · índices 0,15 · rangos 0,03 |
| Espera | 0,55 | al hilo de Vulkan 0,43 · a la presentación 0,06 · a la GPU 0,06 |
| SVC | 1,02 | `Kernel/SVC`, sin la GPU que va dentro |
| Audio | 0,44 | `Audio/DSP HLE` |
| **Total** | **24,42** | 99,6 % del tiempo del hilo |

Por cuadro hay 353 dibujos, 196 lotes de vértices y 710 SVC. La espera a la GPU son 897 llamadas a `Scheduler::Wait` de 66 ns cada una.

Los otros hilos tienen poco tiempo en zonas medidas. El de Vulkan registra 0,07 ms de envío por cuadro, pero la grabación de comandos no tiene zona. El de presentación registra 0,48 ms entre adquirir y presentar.

## Lectura

La «GPU» del hilo de emulación es trabajo de CPU: emulación PICA y gestión de Vulkan, en serie con el código del juego. La CPU casi no espera a la GPU de la Switch.

El tiempo de trabajo de la GPU real no está medido. Ese dato decide cuánta resolución cabe, y se obtiene con consultas de marcas de tiempo en Vulkan.
