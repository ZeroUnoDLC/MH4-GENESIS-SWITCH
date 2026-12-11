# runtime/switch_native

El puerto del runtime `native` de MH4UltimateDC a Horizon ([ADR-005](../../docs/decisions/ADR-005-port-runtime-nativo-horizon.md), etapa 1: la plataforma sin imagen). Vive **fuera** de `native/`, como el resto de nuestros añadidos: el árbol de upstream (`upstream/MH4UltimateDC-native`, `4115c4e`) no se edita. Los cambios sobre él son parches.

**Dos series** de parches:
- **`patches/`, sobre `native` `4115c4e`:** es la de la etapa 1 (E87–E92), y se conserva como referencia.
- **[`patches-mh4n/`](patches-mh4n/README.md), sobre el `mh4n/` de 4u-native `cd1b36ed`:** es la base de la etapa 2, desde S7-01 (N2, decisión del director). Es una **versión modificada** de material de khorne-hub, bajo los términos de la sección 7 de su `ADDITIONAL-TERMS`, copiado en esa carpeta. Su README lleva la lista de cumplimiento.

`tools/s6_native.sh` elige la serie con `BASE=native` (la de siempre) o `BASE=mh4n`.

## Los parches

`patches/NNNN-<tema>.patch`, para `git apply` sobre el árbol de upstream en `4115c4e`, en orden de número. Cada uno lleva al principio un comentario con qué cambia y por qué. Se generan con `git diff` dentro del árbol del volumen `mh4g-s6`.

| Rango | Tarea | Contenido |
|---|---|---|
| `0001`–`0009` | S6-07 | Compilar los módulos sin imagen con devkitA64: CMake, fibras, memoria, archivos. |
| `0010`–`0019` | S6-08 | El código del juego en `RC_NATIVE` (`recomp/`). |
| `0020`–`0029` | S6-10 | `vkprobe` como NRO con NXVK enlazado estático: volk y el sondeo sin `dlopen`, la superficie VI ([prueba](../../docs/testing/s6-10-vkprobe.md)). |
| `0030`–`0039` | S6-09 | El anfitrión mínimo de Horizon: el *runner* de `native` como NRO con su entrada (`0030`), `Commit`/`Decommit` sobre la arena (`0031`), el gancho de fallos (`0032`), archivos con un descriptor por hilo (`0033`) y los hilos fuera del núcleo del planificador (`0034`) ([prueba](../../docs/testing/s6-09-g1-consola.md)). |
| `0040`–`0049` | S6-11 | El audio (`audout`, remuestreo de 32 728 a 48 000 Hz) y la entrada (mandos y pantalla táctil) del *runner* en Horizon, con `--play`; nada cambia en modo determinista ([prueba](../../docs/testing/s6-11-audio-entrada.md)). |

Los dos rangos tocan los mismos ficheros de `native/src/cpu/` (`code_library.cpp`, `CMakeLists.txt`). Por eso `0013` y `0015` de S6-08 están rebasados sobre `0002` y `0003`, y la serie entera aplica en orden. `prepare` la aplica completa por defecto; `PATCH_GLOB='000?-*.patch'` aplica sólo la de S6-07. Lo de S6-08 queda detrás de opciones de CMake (`MH4N_STATIC_CODE_LIBRARY`, `MH4N_PREEMPT_DIRECT`), así que sin ellas los módulos compilan igual. Su prueba en la PC está en [s6-08-rc-native-pc](../../docs/testing/s6-08-rc-native-pc.md).

## Compilar los módulos (S6-07)

Compilación cruzada en la PC, sin consola. (Desde S7-09d la imagen de las construcciones nuevas es `mh4g-build:s7-09d`: devkitA64 r30, GCC 16.1.0; ver docs/platform/dekopon-nxvk.md.) La imagen es `mh4g-nxvk:a5841f80` (devkitA64 r29.2, GCC 15.2.0, libnx 4.12.0, CMake 3.31.6). Desde la raíz del repositorio, en Git Bash:

```bash
W=$(pwd -W); IMG=mh4g-nxvk:a5841f80; docker volume create mh4g-s6
# El árbol: el commit fijado, exportado con finales de línea LF, más los parches.
git -C upstream/MH4UltimateDC-native -c core.autocrlf=false -c core.eol=lf archive --format=tar 4115c4e |
  MSYS_NO_PATHCONV=1 docker run --rm -i -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
    -v "$W/runtime:/runtime:ro" $IMG bash /tools/s6_native.sh prepare
# Las 52 bibliotecas estáticas, en /work/build-switch/lib de ese volumen.
MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
  -v "$W/runtime:/runtime:ro" $IMG bash /tools/s6_native.sh switch-modules
# Que todas enlacen juntas con las especificaciones del NRO (sin símbolos sin definir).
MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s6:/work -v "$W/tools:/tools:ro" $IMG bash /tools/s6_native.sh link-check
```

Repetir `prepare` y `switch-modules` no hace nada si los parches no cambiaron (una huella con sus hashes). Detalle de cada parche y de cada hallazgo: [native-switch-build](../../docs/platform/native-switch-build.md).
