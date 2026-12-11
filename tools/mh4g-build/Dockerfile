# MH4 Genesis: the image of the player's build tool (S7-09b, docs/platform/herramienta-mh4g-build.md).
# Built ON THE PLAYER'S MACHINE; it holds no game content and is never distributed. It is the toolchain image of NXVK
# (switch/docker/Dockerfile of the pinned commit) with every version we can pin, pinned: the base by digest, the Python
# and Rust tools by version. The Debian packages (apt) are the one thing that cannot be pinned by digest.
FROM docker.io/devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282

ENV DEBIAN_FRONTEND=noninteractive
ARG NXVK_SHA=a5841f80f80567a15a27653ded53a50d565d28c9

# One compiler for every build of this project (S7-09d): devkitA64 r30 = GCC 16.1.0, binutils 2.46.0, libnx 4.12.0, the versions of
# the Windows installer. The base image (r29.2, GCC 15.2.0) is upgraded with devkitPro's own package manager; the versions are
# then CHECKED, so a later change of the repository fails the build instead of changing the compiler without notice.
RUN dkp-pacman -Syu --noconfirm --needed devkitA64 devkita64-gcc devkita64-binutils \
    && dkp-pacman -Q devkitA64 devkita64-gcc devkita64-binutils devkita64-newlib libnx switch-tools | tee /opt/toolchain-versions.txt \
    && grep -q '^devkitA64 r30-1$' /opt/toolchain-versions.txt \
    && grep -q '^devkita64-gcc 16.1.0-1$' /opt/toolchain-versions.txt \
    && grep -q '^devkita64-binutils 2.46.0-1$' /opt/toolchain-versions.txt \
    && grep -q '^libnx 4.12.0-1$' /opt/toolchain-versions.txt \
    && /opt/devkitpro/devkitA64/bin/aarch64-none-elf-gcc --version | head -1 | tee -a /opt/toolchain-versions.txt

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3-pip bison flex curl ca-certificates pkg-config git \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --break-system-packages --no-cache-dir 'meson==1.12.1' 'mako==1.4.3' 'pyyaml==6.0.3'

ENV RUSTUP_HOME=/opt/rust/rustup CARGO_HOME=/opt/rust/cargo
ENV PATH="/opt/rust/cargo/bin:${PATH}"
ENV RUST_NIGHTLY=nightly-2026-07-02
ARG RUSTUP_ATTEMPT=1
RUN echo "rustup attempt ${RUSTUP_ATTEMPT}" && curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | \
        sh -s -- -y --default-toolchain ${RUST_NIGHTLY} --profile minimal --component rust-src \
    && rustc --version && cargo --version

RUN cargo install --locked bindgen-cli@0.73.2 cbindgen@0.29.4 && bindgen --version && cbindgen --version

RUN rustup component add rustfmt && rustfmt --version

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake \
        llvm-15-dev clang-15 libclang-15-dev \
        libclc-15-dev libclc-15 \
        llvm-spirv-15 libllvmspirvlib-15-dev \
        libdrm-dev \
        glslang-tools \
    && rm -rf /var/lib/apt/lists/* \
    && glslangValidator --version
ENV LLVM_CONFIG=/usr/bin/llvm-config-15
ENV LIBCLANG_PATH=/usr/lib/llvm-15/lib

RUN echo "deb http://deb.debian.org/debian trixie main" > /etc/apt/sources.list.d/trixie.list \
    && printf 'Package: *\nPin: release n=trixie\nPin-Priority: 100\n' > /etc/apt/preferences.d/trixie-pin \
    && apt-get update \
    && apt-get install -y --no-install-recommends -t trixie spirv-tools \
    && rm -rf /var/lib/apt/lists/*

# Cross-build plumbing (NXVK's own: the stubs come from its repository at the pinned commit)
RUN mkdir -p /opt/switch-cross-include/libdrm \
    && cp /usr/include/xf86drm.h /usr/include/xf86drmMode.h /opt/switch-cross-include/ 2>/dev/null || true \
    && cp -r /usr/include/libdrm/* /opt/switch-cross-include/ 2>/dev/null || true \
    && cp -r /usr/include/libdrm/* /opt/switch-cross-include/libdrm/ 2>/dev/null || true
RUN git init -q /tmp/nxvk && cd /tmp/nxvk \
    && git remote add origin https://github.com/PalindromicBreadLoaf/nxvk.git \
    && git config core.sparseCheckout true && echo "switch/docker/cross-include/" > .git/info/sparse-checkout \
    && git fetch -q --depth 1 --filter=blob:none origin ${NXVK_SHA} \
    && git checkout -q FETCH_HEAD \
    && cp -r switch/docker/cross-include/. /opt/switch-cross-include/ \
    && cd / && rm -rf /tmp/nxvk

RUN XDIR=/opt/devkitpro/portlibs/switch/lib/pkgconfig; mkdir -p "$XDIR"; \
    for name in libclc LLVMSPIRVLib SPIRV-Tools SPIRV-Tools-shared SPIRV-Headers; do \
      f=$(find /usr -name "$name.pc" 2>/dev/null | head -1); \
      if [ -n "$f" ]; then cp "$f" "$XDIR/"; echo "baked $f"; fi; \
    done

RUN /opt/devkitpro/devkitA64/bin/aarch64-none-elf-ar rcs /opt/devkitpro/portlibs/switch/lib/libdl.a

# Pillow: the NRO's icon is made from the player's own game (S7-09d)
RUN python3 -m pip install --break-system-packages --no-cache-dir 'pillow==13.0.0'

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8
WORKDIR /work
