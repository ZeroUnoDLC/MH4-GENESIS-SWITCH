#!/usr/bin/env bash
# S7-09d part B: the game-free prebuilt set of the Windows .exe, from the build that the Docker tool made with GCC 16.1
# (volume mh4g-build-work, build directory build-mh4n-nro-view) and the NXVK of volume mh4g-build-nxvk. Runs in the tool's image:
#   docker run --rm -v mh4g-build-work:/work:ro -v mh4g-build-nxvk:/nxvk:ro -v <repo>/tools:/tools:ro -v <out>:/out \
#       mh4g-build:s7-09d bash /tools/mh4g-build/exe/make_prebuilt.sh
# Output /out/prebuilt: lib/ (83 runtime archives), nxvk/ (18 NXVK archives made thick + zlib + expat), obj/ (3 objects), link.json,
# MANIFEST.sha256, VERSIONS.txt. Debug info is stripped and archive members get zero dates (-D), so two runs give the same bytes.
set -euo pipefail
D=/opt/devkitpro/devkitA64/bin/aarch64-none-elf
B=/work/build-mh4n-nro-view
N=/nxvk/switch/build/cross
O=/out/prebuilt
rm -rf "$O" /tmp/thick; mkdir -p "$O/lib" "$O/nxvk" "$O/obj" /tmp/thick
for f in "$B"/lib/*.a; do $D-strip --strip-debug -D -o "$O/lib/$(basename "$f")" "$f"; done
for a in src/nouveau/vulkan/libnvk.a src/util/libmesa_util.a src/util/libmesa_util_simd.a src/util/blake3/libblake3.a \
         src/c11/impl/libmesa_util_c11.a src/nouveau/compiler/libnak.a src/nouveau/compiler/libnak_rs.a \
         src/compiler/rust/libcompiler_c_helpers.a src/nouveau/headers/libnvidia_headers_c.a src/nouveau/nil/libnil.a \
         src/nouveau/nil/liblibnil_format_table.a src/compiler/nir/libnir.a src/compiler/libcompiler.a \
         src/nouveau/mme/libnouveau_mme.a src/nouveau/winsys/libnouveau_ws.a src/vulkan/util/libvulkan_util.a \
         src/compiler/spirv/libvtn.a src/util/libxmlconfig.a; do
    b=$(basename "$a")
    # thick copy (MRI addlib resolves the thin archive's members) and then repacked in the thin archive's own member order: the link
    # takes members in archive order, and addlib does not keep it
    printf 'create /tmp/thick/%s\naddlib %s/%s\nsave\nend\n' "$b" "$N" "$a" | $D-ar -M
    members=$($D-ar t "$N/$a" | sed 's#.*/##')
    rm -rf /tmp/x && mkdir /tmp/x && (cd /tmp/x && $D-ar x "/tmp/thick/$b" && $D-ar crsD "$O/nxvk/$b" $members)
    $D-strip --strip-debug -D "$O/nxvk/$b"
done
cp /opt/devkitpro/portlibs/switch/lib/libz.a /opt/devkitpro/portlibs/switch/lib/libexpat.a "$O/nxvk/"
R=$B/runner/CMakeFiles
cp "$R/mh4u_native_runner_nx.dir/main.o" "$R/mh4u_native_runner_nx.dir/switch_entry.o" "$R/mh4n_runner_nxvk_compat.dir/nxvk/switch/smoke/nvk_compat.o" "$O/obj/"
for o in "$O"/obj/*.o; do $D-strip --strip-debug "$o"; done
(cd $B && ninja -t commands mh4u_native_runner_nx_nro | tail -3) > /tmp/commands.txt
python3 /tools/mh4g-build/exe/make_link_json.py /tmp/commands.txt "$O/link.json"
{
    echo "built with: $($D-gcc --version | head -1)"
    dkp-pacman -Q devkitA64 devkita64-gcc devkita64-binutils devkita64-newlib libnx switch-tools
    echo "NXVK a5841f80f80567a15a27653ded53a50d565d28c9 (Mesa 26.2.2)"
    echo "runtime: 4u-native cd1b36ed502c4a457497ee457ab64ebeae220bb4 mh4n/ + patches-mh4n (series 0001-0176 without 0111)"
} > "$O/VERSIONS.txt"
(cd "$O" && find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
echo "prebuilt: $(ls $O/lib | wc -l) runtime archives, $(ls $O/nxvk | wc -l) NXVK/zlib/expat, $(ls $O/obj | wc -l) objects, $(du -sm $O | cut -f1) MB; manifest $(wc -l < $O/MANIFEST.sha256) files"
