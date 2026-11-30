# El NRO nativo se cae o vuelve al menú HOME en la consola: cómo leerlo, y cuatro fallas que la PC no da

**Síntoma (2026-11-29, S7-04, E95–E97).** El *runner* de la base mh4n (parches de [`patches-mh4n`](../../runtime/switch_native/patches-mh4n/README.md)) anda en la PC y se cae en la consola. Hubo dos formas:
- con el volcado de nuestro gancho (`mh4n: unhandled CPU exception`, parche `0032`) por `nxlink`;
- **sin volcado:** la consola muestra «Se ha producido un error en el programa» y vuelve al menú HOME, no a hbmenu. Por `nxlink` sólo llega `exiting ...`, que imprime el propio `nxlink` en la PC al cerrarse la conexión.

## Cómo leerlo

1. **Con volcado propio.** `pc` y `lr` vienen como `module + 0x…`: se simbolizan con el ELF de **ese** NRO, `aarch64-none-elf-addr2line -f -C -i -e <elf> 0x…`. El ELF queda en el volumen de compilación (`/work/build-mh4n-nro-<variante>/bin/mh4u_native_runner_nx.elf` de `mh4g-s7`). El `esr` dice qué fue: `EC = esr >> 26`.
   - `0x24` es un *data abort*. En el ISS, el bit 6 indica escritura, y `DFSC 0x07` es una página sin mapear de nivel 3.
   - `0x20` es un *instruction abort*: por ejemplo, `pc = 0` es una llamada por un puntero nulo.
   - `0x18` es una instrucción de sistema atrapada. El ISS da `op0` en los bits [21:20], `op2` en [19:17], `op1` en [16:14], `CRn` en [13:10], `Rt` en [9:5], `CRm` en [4:1] y la dirección en el bit 0 (1 = `mrs`). Por ejemplo, `S3_3_C14_C0_2` es `CNTVCT_EL0`.
2. **Sin volcado, vuelta al menú HOME.** Horizon mató el proceso, y Atmosphère deja `sdmc:/atmosphere/crash_reports/<fecha unix>_<program id>.log`. El director lo copia con MTP Responder a `artifacts/<tarea>/crash/`, que es privado. Hay que tomar el de `Process Name: hbloader` con la fecha de la corrida; los demás son de otros programas.
   - **Si el hilo principal (`Threads[00]`) tiene el `PC` en `hbl + …`,** el programa **llamó a `exit`**: hbloader estaba descargando el NRO. Un hilo que seguía corriendo cayó en código ya desmapeado, y su excepción saltó a la base del NRO. El `Exception Info` dice *Instruction Abort* y la dirección es esa base.
   - **Las `ReturnAddress` del hilo principal** se simbolizan restándoles esa base. Ahí está quién llamó a `exit`.
   - **El `Module Info` del informe ya no lista el NRO,** porque estaba desmapeado. La base sale de la dirección del *Instruction Abort*: es la del NRO cuando la excepción salta a su `_start`.
3. **La salida de `nxlink` no pierde líneas.** El log del runtime va por `stderr`, sin *buffer*, y `stdout` va línea por línea (`switch_entry.cpp`). La última línea que llega es lo último que corrió el hilo que la escribió.

## Las cuatro fallas de S7-04

| Síntoma | Causa | Arreglo |
|---|---|---|
| Volcado en el arranque: escritura en una página sin mapear (`esr 0x92000047`) dentro del `memset` de `mh4n::host::Reserve`, a 1,1 MB del final del respaldo de 360 MiB | **Probable, sin probar: un *heap* heredado.** hbloader usa el mismo *heap* para cada NRO mientras el software siga abierto, y un NRO anterior pudo dejar páginas sin mapear. La falla se vio una sola vez, no se comprobó si hbmenu venía abierto, y no se reprodujo con un *heap* sucio a propósito | **Arrancar en frío:** HOME, **X** sobre el ícono, **Cerrar**, y después **R** ([guion](../testing/s7-04-consola.md)). El mismo NRO pasó en frío con los hashes de E92 |
| La primera corrida en tiempo real (`--play`): EC `0x18`, `mrs x2, cntvct_el0` en `GuestScheduler::AccountNowNs` (`kernel/scheduler.cpp`, de khorne-hub) | Linux y Android dejan leer el contador virtual desde un programa; **Horizon no**. G1 determinista no pasa por ahí | Parche `0036`: en Horizon se lee `CNTPCT_EL0`, el contador de `armGetSystemTick`, que tiene la misma frecuencia |
| La primera presentación: `pc = 0`, con `lr` en `Presenter::Impl::PresentToWindow`, llamado desde `VkSwapchain::WaitForPresent` | **NXVK:** `src/vulkan/wsi/wsi_switch.c` no define `wait_for_present`, a diferencia de las demás plataformas de Mesa, pero NVK anuncia `KHR_present_wait`. `wsi_WaitForPresentKHR` salta a un puntero nulo, porque el `assert` está apagado en *release* | Parche `0056`: `horizon_display` crea el presentador con `TestHooks::disable_present_wait`. FIFO marca el ritmo igual; sólo no se mide el momento en que se mostró cada cuadro |
| Después de `[mem] texture budget`: sin volcado, `2168-0001` y el menú HOME | **libnx 4.12 no define `__syscall_thread_detach`.** `pthread_detach` responde `ENOSYS` (88) y `std::thread::detach` lanza `std::system_error`. En `std::thread(...).detach()` del *pool* de decodificación (`gpu/texture/decode.cpp`), el destructor del temporal llama a `std::terminate`, que termina en `abort`, `exit` y hbloader. Así se ve en la pila del hilo principal del informe de Atmosphère | Parche `0058`: `switch_entry.cpp` define `__syscall_thread_detach`. El hilo queda en una lista, y un hilo recolector lo une (`pthread_join`) cuando su *handle* dice que terminó. Cubre los 8 `detach()` del código de khorne-hub |

**Hipótesis descartada.** Para la cuarta falla se supuso primero un desborde de pila: libnx da 128 KiB a todo hilo creado sin tamaño, como los de `std::thread` y los de Mesa. Con el parche `0057` reciben 2 MiB, y la corrida murió igual, en el mismo punto. `0057` se conserva, porque 128 KiB es poco para glslang y para el compilador de NXVK, pero no era la causa. Lo que la decidió fue el informe de Atmosphère.

## Trampa del *build*

El ELF del *runner* enlaza los módulos enteros mediante banderas de enlace (`runner/CMakeLists.txt`, parches `0030` y `0055`), así que ninja no tiene una arista de una biblioteca al ELF. Una biblioteca recompilada dejaba el ELF y el NRO viejos, **con el mismo hash**. `tools/s6_native.sh runner-nro` borra ahora el ELF y el NRO antes de llamar a ninja: el enlace tarda segundos. Hay que comparar siempre el SHA-256 del NRO nuevo con el anterior.
