# Sonda reproducible de memoria y despacho

La misma sonda de C se ejecuta en un proceso de escritorio y se compila como aplicación libnx para Switch. Utiliza 16 bytes de memoria sintética, 16 registros de 32 bits y dos entradas de función escritas a mano. Su objetivo es comparar el resultado de ambos ejecutables sin depender de archivos del juego.

## Compilar y verificar en el PC

Desde la raíz del proyecto, con un compilador C11, CMake ≥ 3.16 y Ninja en el entorno:

```sh
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/host
cd build/host
ctest -V
```

En Windows con MSVC, abrir primero la consola de desarrollador x64. CTest ejecuta `abi_probe` y comprueba su código de salida. Cada error imprime el identificador del caso y hace que el proceso termine con código 1. La línea final esperada es:

```json
{"probe":"guest-abi-v1","checks":14,"failures":0}
```

**Resultado obtenido en escritorio.** En Windows x64 se construyó `build/host/abi_probe.exe` en Release con CMake 3.31.6, Ninja 1.11.1 y Zig 0.14.1 como compilador C (Clang 19.1.7). CTest registró una prueba aprobada de una y la línea JSON anterior. La generación del NRO y su ejecución física están pendientes de verificación.

| Operación | Propiedad comprobada |
| --- | --- |
| Almacenar y leer en una dirección impar | El orden de bytes es little-endian. Los bytes vecinos conservan su valor. |
| Acceder a las últimas cuatro direcciones posibles | El rango que termina en `0xffffffff` es válido. Una palabra que cruzaría el límite se rechaza sin escritura parcial. |
| Leer antes de la región o en cero | La validación se hace antes de calcular el desplazamiento. |
| Llamar a dos destinos sintéticos | El caso ARM suma con aritmética modular de 32 bits. El caso Thumb ejecuta una operación XOR. Un bit de modo inesperado o un destino desconocido produce un fallo controlado. |

La política de accesos desalineados y las etiquetas de destino pertenecen a esta sonda. Para aceptar el ABI real habrá que contrastar por separado el código generado, las instrucciones concretas, el estado de CPU y la política de memoria del runtime con una referencia.

## Generar el NRO

En una terminal devkitPro configurada con el grupo `switch-dev`, CMake y Ninja, volver a la raíz y ejecutar:

```sh
cmake -S . -B build/switch -G Ninja -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release
cmake --build build/switch --target abi_probe_nro
```

Sin devkitPro instalado, el mismo comando se ejecuta en el contenedor oficial fijado por digest. Ver el comando completo de E05 en el [registro](../EXPERIMENTOS.md). **Resultado obtenido en compilación cruzada:** un NRO de 215 237 bytes con SHA-256 `bfccc8917495f343e6306dff6d99eca15fc01621fab4ff2c052f6052660d7bf9`, sin avisos. El hash sólo se repite si se compila en la misma ruta, porque el build-id GNU incluye el directorio de build. Su ejecución física está pendiente (G02b).

La receta usa `nx_generate_nacp` para metadatos y `nx_create_nro` para empaquetar `build/switch/abi_probe.nro`. El paquete oficial selecciona devkitA64, enlaza libnx y llama a `nacptool` y `elf2nro`. Las inicializaciones de consola y mando siguen el ejemplo de aplicación de switchbrew. [Toolchain oficial](https://github.com/devkitPro/pacman-packages/blob/master/cmake/switch/Switch.cmake) · [Funciones de empaquetado](https://github.com/devkitPro/pacman-packages/blob/master/cmake/switch/NintendoSwitch.cmake) · [Ejemplo de aplicación](https://github.com/switchbrew/switch-examples/blob/master/templates/application/source/main.c)

## Verificar en Switch 1

Copiar el NRO a `sdmc:/switch/abi_probe/abi_probe.nro`, abrirlo desde hbmenu y registrar la línea JSON de la pantalla. Pulsar **+** para volver a hbmenu. Repetir en portátil y dock. Anotar el hash SHA-256 del NRO, modelo, versiones de sistema y hbmenu, modo de lanzamiento y si regresó al menú. El ensayo pasa cuando ambos modos muestran los mismos 14 aciertos y permiten salir. Lanzada a mano, la sonda no usa la red ni modifica partidas. Lanzada con `nxlink -s`, envía la línea JSON al PC y vuelve sola a hbmenu, sin esperar +. Ver el [lanzamiento remoto](../testing/lanzamiento-remoto.md).
