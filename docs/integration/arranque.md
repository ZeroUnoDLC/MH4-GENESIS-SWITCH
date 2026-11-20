# Guía ejecutable de las primeras 72 horas

Usar la raíz de MH4 Genesis como directorio inicial. Los directorios `upstream/`, `private/` y `build/` son locales. Los comandos de esta guía usan Bash en Linux o la terminal devkitPro. Para las pruebas Python en PowerShell usar `.venv\Scripts\python.exe` en lugar de activar un entorno Bash. No se requieren archivos del juego para los apartados 1–3.

## 1. Control de escritorio

```bash
git clone --branch v0.1.7 --depth 1 https://github.com/CompaLarios18/MH4UltimateDC.git upstream/MH4UltimateDC
git -C upstream/MH4UltimateDC rev-parse HEAD
python -m venv .venv
source .venv/bin/activate
python -m pip install pyelftools==0.32 pytest==8.4.2 unicorn==2.1.4 capstone==5.0.6
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/host
ctest --test-dir build/host --output-on-failure
python tools/recomp_probe.py upstream/MH4UltimateDC --cc clang
python -m pytest -q upstream/MH4UltimateDC/tests/test_build_function_table.py upstream/MH4UltimateDC/tests/test_codebin2elf.py upstream/MH4UltimateDC/tests/test_compare_svc_traces.py
```

En Windows, el toolchain host de referencia de E01 está en `.local/tools/`, ignorada por Git. Contiene CMake 3.31.6 en `cmake/data/bin/cmake.exe`, Ninja 1.11.1 en `bin/ninja.exe` y Zig 0.14.1 (Clang 19.1.7) en `ziglang/zig.exe`. Para recrearlo desde cero: `python -m pip install --target .local/tools cmake==3.31.6 ninja==1.11.1.4 ziglang==0.14.1`. Las versiones salen de los `dist-info` copiados. Este comando todavía no se ha ejecutado. Si se configura CMake con este toolchain, pasar `-DCMAKE_MAKE_PROGRAM` y `-DCMAKE_C_COMPILER` con esas rutas. Un `build/host` configurado antes del 20 de noviembre apunta a `%TEMP%` y debe regenerarse en una carpeta nueva.

Esperar `68251476c441ef0c716967b8345f1b89988dc3c8`, una prueba CTest aprobada, `recomp_probe PASS arm=42 thumb=45 fallback=0` y diez pruebas Python aprobadas. Pasar `--cc` con la ruta real a GCC, Clang o Zig. La bandera `--emit-only` sirve para aislar la etapa de generación cuando no hay compilador. Para comparar el runtime alternativo sin mover el checkout de control:

```bash
git -C upstream/MH4UltimateDC fetch origin native
git -C upstream/MH4UltimateDC worktree add --detach ../MH4UltimateDC-native 4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f
```

Leer `native/src/memory/`, `native/CMakeLists.txt` y `docs/native/STATUS.md` de ese árbol. Registrar qué prueba del runtime y qué prueba del juego avalan cada módulo.

## 2. Control físico

En Windows instalar devkitPro con la opción Switch si aún no está disponible. En un entorno con el gestor de paquetes de devkitPro, instalar el grupo `switch-dev` y verificar que aparecen el toolchain CMake y los comandos `aarch64-none-elf-gcc`, `nacptool` y `elf2nro`. En el MSYS de devkitPro el gestor se llama `pacman`. En Linux se suele invocar como `dkp-pacman`. Compilar y ejecutar las instrucciones de [la sonda](sonda.md).

```bash
cmake -S . -B build/switch -G Ninja -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release
cmake --build build/switch --target abi_probe_nro
sha256sum build/switch/abi_probe.nro
```

En hbmenu con recepción de red activa, ejecutar `nxlink -a <IP_DE_LA_SWITCH> build/switch/abi_probe.nro` sustituyendo el marcador por la IP local. También se puede copiar el archivo a `sdmc:/switch/abi_probe/`. Registrar hash, versión de hbmenu y sistema, modo de lanzamiento, portátil/dock, línea JSON final y retorno a hbmenu. Para el control de juego, usar una copia privada compatible y un perfil de guardado desechable. Priorizar región USA con actualización v1.3.0 como referencia documentada por MH4UltimateDC; el usuario todavía no ha indicado su región. Comparar la misma región y revisión en ambos sistemas.

## 3. Runner diferencial en Linux

El checkout de Azahar de este ensayo va parcheado para MH4UltimateDC. Usar otro directorio para Dekopon. El script de pruebas invoca Clang, LLD y herramientas LLVM además del compilador C de host. Instalar el conjunto base de compilación del distribuidor y las dependencias del [build Linux de upstream](https://github.com/CompaLarios18/MH4UltimateDC/blob/68251476c441ef0c716967b8345f1b89988dc3c8/.github/workflows/linux.yml). Ejecutar desde la raíz en una shell con el entorno Python anterior.

```bash
git clone https://github.com/azahar-emu/azahar.git upstream/azahar-runner
git -C upstream/azahar-runner checkout --detach 5f3306d13cab40bbd5cf38f2cf3ae8b6e6eedca6
git -C upstream/azahar-runner submodule update --init --recursive --depth 1
git -C upstream/azahar-runner apply --check ../MH4UltimateDC/port/azahar/azahar.patch
git -C upstream/azahar-runner apply ../MH4UltimateDC/port/azahar/azahar.patch
cmake -S upstream/azahar-runner -B build/runner -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DENABLE_QT=OFF -DENABLE_TESTS=OFF -DENABLE_ROOM=OFF -DENABLE_WEB_SERVICE=OFF \
  -DENABLE_SCRIPTING=OFF -DENABLE_CUBEB=OFF -DENABLE_OPENAL=OFF -DENABLE_LIBUSB=OFF \
  -DENABLE_VULKAN=OFF -DENABLE_OPENGL=OFF -DENABLE_SDL2=OFF -DCITRA_WARNINGS_AS_ERRORS=OFF \
  -DMH4U_PORT_DIR="$PWD/upstream/MH4UltimateDC/port"
cmake --build build/runner --target mh4u_runner --parallel 2
export MH4U_RUNNER="$PWD/build/runner/bin/Release/mh4u_runner"
test -x "$MH4U_RUNNER"
python -m pytest -v -rs upstream/MH4UltimateDC/tests/test_port.py
```

Inspeccionar los casos individuales: la recompilación de svc_test, el enlace de su biblioteca, la comparación de ejecución y el fallback intencionado. Un test marcado skipped no cierra la tarea. Si el runner aterriza en otra ruta, localizarlo en `build/runner` y corregir la variable.

**En Windows con Docker (E10).** `tools/g04_runner.sh` sigue este recorrido dentro de la imagen fijada que usa el CI de upstream. Trabaja en un volumen Docker en lugar de una carpeta de Windows: así el build es rápido y los checkouts quedan con LF. En esa imagen, `llvm-objcopy`, `llvm-readelf` y `llvm-nm` están en `/usr/lib/llvm-19/bin`, fuera del PATH. Sin ellos todos los tests se saltan. El script añade esa carpeta al PATH e instala `python3-venv`. Los comandos están en E10, dentro de [EXPERIMENTOS](../EXPERIMENTOS.md).

## 4. Control de Dekopon y primer puente

La [receta de Dekopon](../research/dekopon-azahar.md) incluye el SHA, los paquetes, la compilación independiente de NXVK y el target `citra_switch_nro`. Ejecutarla desde `upstream/` para que sus dos clones queden fuera del producto. Guardar `git rev-parse HEAD` para ambos proyectos, lista recursiva de submódulos y `pacman -Q` o `dkp-pacman -Q` a la hora de empaquetar. En PC comparar las interfaces de `port/src/arm_recomp.cpp` con `src/core/core.cpp` en Dekopon y el parche de la fábrica de CPU. Insertar sólo el registro estático del fixture. La primera prueba integrada deberá distinguir `backend=recomp`, destinos resueltos y uso del fallback. Un frame negro con esas métricas ya permite aislar una clase distinta de fallos.

## Datos de cada ejecución

Guardar bajo `artifacts/<id-de-ejecución>/` el manifiesto, temporización, hash de la entrada privada cuando proceda, parámetros y primera diferencia. Guardar en Git sólo un resumen saneado de la prueba. Para medir tiempos, un CSV por escena con cabecera `frame_ms`. No mezclar ticks simulados, VBlanks duplicados ni pantallas de carga con cuadros de juego. `python tools/frame_times.py artifacts/<id-de-ejecución>/frames.csv` resume la captura.
