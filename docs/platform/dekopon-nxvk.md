# Dekopon con NXVK: receta reproducible

Receta verificada en E11 para el NRO de control de G03, compilado en Windows con Docker. Las fuentes y los builds viven en el volumen `mh4g-g03`; los registros y artefactos, en `artifacts/G03-20261120/`. Todo lo hace `tools/g03_dekopon.sh`.

**Limpieza del 30 de noviembre de 2026.** Se borró `/work/dekopon`, el árbol de control de E11 con su build (6,9 GB), porque ya nada lo usa.
- **Lo que queda en el volumen:** `nxvk` (lo usa el nativo) y las carpetas `g06-*`.
- **Para rehacer el control:** `fetch` y `build`, como dicen los comandos de abajo. Hace falta también para preparar un `dekopon-g06` nuevo desde cero.

**Limpieza del 9 de diciembre de 2026.** Se borró `/work/dekopon-g06`, el árbol y el build del híbrido de los sprints 2 a 5 (46 GB), porque mh4n lo reemplazó en S7. Para volver a él: rehacer el control y después `prepare` y `build` de [`tools/g06_hybrid.sh`](../../tools/g06_hybrid.sh).

**Nota de S7-09d (11 de diciembre de 2026): una sola cadena de compilación, devkitA64 r30 (GCC 16.1.0).** La imagen `mh4g-nxvk:a5841f80` de arriba (devkitA64 r29.2, GCC 15.2.0) queda como **historia**: todo lo que se construya desde ahora (NXVK, el *runtime*, el código del juego, el NRO) usa `mh4g-build:s7-09d`, que sale de `tools/mh4g-build/Dockerfile`: la misma base fijada por *digest* (`devkitpro/devkita64@sha256:1fc388c3…`, la última imagen publicada de devkitPro, de febrero de 2026) y, encima, `dkp-pacman -Syu devkitA64 devkita64-gcc devkita64-binutils`, con una **comprobación** de que quedan `devkitA64 r30-1`, `devkita64-gcc 16.1.0-1`, `devkita64-binutils 2.46.0-1` y `libnx 4.12.0-1` (si el repositorio cambia, la construcción falla). **No existe una imagen de devkitPro con GCC 16.1 en Docker Hub** (la última, `20260219`, es r29.2): por eso se mejora en la propia construcción. El NXVK construido con GCC 16.1 da el mismo número de avisos (8, los mismos) y su `libnvk.a` (delgada) otro SHA-256; el árbol del *runtime* da **0 avisos**.

## Comandos

Desde la raíz, en Git Bash:

```bash
DKP=devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282
W=$(pwd -W); A=artifacts/G03-20261120; docker volume create mh4g-g03
# 1. Fuentes fijadas: Dekopon dfba28f5 y NXVK (rama switch) en /work/dekopon y /work/nxvk del volumen.
MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-g03:/work "$DKP" bash -lc 'cd /work &&
  git clone -q https://github.com/PalindromicBreadLoaf/dekopon.git &&
  git -C dekopon checkout -q --detach dfba28f5e5342310c1ccff5963363be8512862f6 &&
  git clone -q --branch switch https://github.com/PalindromicBreadLoaf/nxvk.git'
MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-g03:/work -v "$W/tools:/tools:ro" -v "$W/$A:/out" "$DKP" bash /tools/g03_dekopon.sh fetch
# 2. Imagen de NXVK con la base fijada (el contexto se envía como tar con el FROM sustituido).
MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-g03:/work "$DKP" bash -c 'cp -r /work/nxvk/switch/docker /tmp/ctx &&
  sed -i "s|^FROM docker.io/devkitpro/devkita64$|FROM '"$DKP"'|" /tmp/ctx/Dockerfile &&
  tar -C /tmp/ctx -c .' | docker build -t mh4g-nxvk:a5841f80 -
# 3. Driver: sólo la carpeta nxvk del volumen montada en /work.
MSYS_NO_PATHCONV=1 docker run --rm --mount type=volume,src=mh4g-g03,dst=/work,volume-subpath=nxvk \
  -v "$W/tools:/tools:ro" -v "$W/$A:/out" mh4g-nxvk:a5841f80 bash /tools/g03_dekopon.sh nxvk
# 4. Dekopon.
MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-g03:/work -v "$W/tools:/tools:ro" -v "$W/$A:/out" \
  "$DKP" bash -lc 'bash /tools/g03_dekopon.sh build'
```

En E11, la imagen de NXVK se construyó modificando el Dockerfile dentro del checkout y restaurándolo después con `git checkout`. El paso 2 deja el checkout intacto. Se verificó que produce las mismas capas que la imagen de E11: `docker image inspect --format '{{json .RootFS.Layers}}'` da los mismos digests. El ID de la imagen cambia en cada build, porque su configuración incluye la fecha de creación. Para comparar imágenes hay que mirar las capas, no el ID.

## Lo que no está en la documentación de upstream

| Hallazgo | Consecuencia y manejo |
|---|---|
| Dekopon declara `externals/nxvk` en `.gitmodules`, pero no tiene gitlink. | `--recursive` no trae NXVK. Se usa un checkout independiente con `-DNXVK_ROOT`. CMake exige `switch/build/cross/src/nouveau/vulkan/libnvk.a`, 17 bibliotecas de soporte y `switch/smoke/nvk_compat.c`. |
| El Makefile de NXVK usa `podman` por defecto y monta el repo en `/work`. | Con `CONTAINER=` vacío, los pasos se ejecutan en el contenedor actual. Los scripts fijan `/work` como raíz (`RUST_TARGET_PATH=/work/switch/rust`). Con el repo en otra ruta, Rust falla con `could not find specification for target "aarch64-switch-horizon"`. |
| El Dockerfile de NXVK parte de `devkitpro/devkita64` sin versión fija. meson, bindgen y cbindgen tampoco están fijados. | La base se fija al digest de E05, así que todo NRO del proyecto usa el mismo devkitA64 y libnx. Las demás versiones se registran en `nxvk-toolchain.txt`. Rust queda fijado por el propio Dockerfile. |
| La imagen devkitA64 ya trae las portlibs que pide Dekopon. | `dkp-pacman --needed` las salta. Las versiones quedan en `dekopon-pacman-Q.txt`. |
| `scm_rev` incrusta la hora del build. | Sin `SOURCE_DATE_EPOCH`, cada configuración da otro NRO: cambian el build-id y la fecha. El script la fija a la fecha del commit de Dekopon. |
| `CMAKE_EXE_LINKER_FLAGS` contiene `-specs=switch.specs`. | El mapa de enlace se pide con `CMAKE_EXE_LINKER_FLAGS_RELEASE`, que está vacío, para no sobrescribir los flags del toolchain. |
