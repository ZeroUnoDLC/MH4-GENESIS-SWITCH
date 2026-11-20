# Ficha G03 · control físico con Dekopon

Objetivo: obtener la referencia física de MH4U en Dekopon sin modificar, antes de sustituir la CPU en G06. La escena principal es el menú de equipo: Azahar registró un fallo de MH4U con Vulkan en ese menú y lo corrigió en 2126.1.1 ([informe](../research/dekopon-azahar.md#qué-demuestra-la-evidencia-para-mh4u)).

## Antes de empezar

- **NRO:** `artifacts/G03-20261120/dekopon.nro` (37 MB), SHA-256 `3ae817b78535bbe12c29f31ba09cb9e183385b22ea354ff068445d427e77d442`. Copiarlo a la SD en `sdmc:/switch/dekopon/dekopon.nro`. Por su tamaño, es más práctico copiarlo a la SD que enviarlo con nxlink.
- **Juego:** una copia propia de MH4U, volcada de tu consola o cartucho, en `sdmc:/switch/dekopon/roms/`. Dekopon acepta `.3ds`, `.cci`, `.cxi`, `.app` y `.cia`, pero **sólo si están descifrados**: `ncch_container.cpp` rechaza cualquier NCCH cifrado (`ErrorEncrypted`) y no tiene alternativa con claves. Un `.3ds` cifrado **ni siquiera aparece** en la biblioteca, y no hay ningún aviso: `TryLoad` lo descarta porque `IsExecutable` falla. La etiqueta LOCKED sólo sale cuando la cabecera está descifrada y el icono no. Antes de copiar el archivo, compruébalo en el PC con `.venv\Scripts\python.exe tools\rom_info.py <volcado>`. Ese comando lee sólo la cabecera y da el Title ID, la región, el código de producto, si está cifrado y si está completo. `0004000000126300` es USA y `0004000000126100` es EUR. Un volcado cifrado se descifra en la consola donde se hizo. Un `.3ds` de cartucho contiene el juego base; la actualización se instala aparte. La referencia de upstream es USA v1.3.0; EUR v1.1.0 tiene menos pruebas. Anota en privado la región, la versión y el SHA-256 del archivo. Ni el archivo ni sus datos entran en Git.
- **Guardado:** un perfil desechable. Si hace falta, se puede llevar con el formato de carpetas de Checkpoint que documenta Dekopon. No uses el guardado principal.
- **Lanzamiento:** abre hbmenu **manteniendo R al iniciar un juego instalado** (modo aplicación). Desde el Álbum, el emulador tiene mucha menos memoria.
- **Modo:** portátil. El dock queda diferido.
- **Ajustes:** Vulkan (por defecto), resolución interna 1× y sin mejoras. LSFG no está incluido en este build.

## Pasos

1. Abre hbmenu en modo aplicación y luego Dekopon. Anota la versión que muestra.
2. Inicia MH4U. Cronometra cuánto tarda en llegar a la pantalla de título.
3. Carga el perfil desechable y entra en la aldea.
4. Abre el menú de equipo. Anota si abre, si hay texturas o sombras negras o corruptas, y si el juego se cuelga.
5. Cierra el menú, camina unos segundos por la aldea y sal de Dekopon de forma normal.
6. Si Dekopon muestra un contador de FPS, anota el valor en la aldea y en el menú.

## Qué traer

Modelo, firmware, Atmosphère, versión de hbmenu, modo de lanzamiento, región y versión del juego (sin el archivo), hash del NRO y el resultado de cada paso. Si algo crashea, anota el código de error y trae el informe de `sdmc:/atmosphere/crash_reports/` y la carpeta `sdmc:/switch/dekopon/log/`, que incluye el `crash.txt` propio de Dekopon. El ELF de este build (`artifacts/G03-20261120/citra_switch.elf`, `3671a6e0…`) permite simbolizarlo con el procedimiento de E07.
