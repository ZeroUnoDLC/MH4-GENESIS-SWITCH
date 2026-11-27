# MH4 Genesis G06: upstream's recompiled CPU backend inside Dekopon (Switch). Dekopon's
# src/citra_switch/CMakeLists.txt adds this directory when MH4G_RUNTIME_DIR is set
# (patches/0001-dekopon-mh4g-hooks.patch). tools/g06_hybrid.sh prepares the inputs.

set(MH4G_PORT_SRC "" CACHE PATH "upstream port/src with patches/0002-mh4u-port-switch.patch applied")
set(MH4G_RECOMP_RUNTIME "" CACHE PATH "upstream tools/recomp/runtime (recomp.h, rc_dll.c)")
set(MH4G_RECOMP_SRC "" CACHE PATH "C emitted for the guest program (its src/ folder)")
foreach(input MH4G_PORT_SRC MH4G_RECOMP_RUNTIME MH4G_RECOMP_SRC)
    if(NOT IS_DIRECTORY "${${input}}")
        message(FATAL_ERROR "${input} is not set or missing: '${${input}}'")
    endif()
endforeach()
file(GLOB mh4g_guest_sources CONFIGURE_DEPENDS "${MH4G_RECOMP_SRC}/*.c")
if(NOT mh4g_guest_sources)
    message(FATAL_ERROR "no emitted C in ${MH4G_RECOMP_SRC}")
endif()

# The guest's emitted code and upstream's loader glue, with the flags upstream uses for code
# libraries (port/CMakeLists.txt, mh4u_add_code_library). Dekopon's src/ flags add -flto and
# -Werror with C++-only warning options (E13): the emitted code is built without LTO, as upstream
# builds it, so its floating-point flags apply per object.
add_library(mh4g_guest_code OBJECT ${mh4g_guest_sources} "${MH4G_RECOMP_RUNTIME}/rc_dll.c")
target_include_directories(mh4g_guest_code PRIVATE "${MH4G_RECOMP_RUNTIME}" "${MH4G_RECOMP_SRC}")
target_compile_definitions(mh4g_guest_code PRIVATE RC_PAGED)
target_compile_options(mh4g_guest_code PRIVATE
                       -O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w
                       -fno-lto -Wno-error)
set_target_properties(mh4g_guest_code PROPERTIES C_STANDARD 11 C_EXTENSIONS ON)

add_library(mh4g_runtime STATIC
    "${MH4G_PORT_SRC}/arm_recomp.cpp"
    "${MH4G_PORT_SRC}/fiber.cpp"
    "${MH4G_PORT_SRC}/fiber_arm64.S"
    mh4g_clock.cpp
    mh4g_hooks.cpp
    mh4g_runtime.cpp
    $<TARGET_OBJECTS:mh4g_guest_code>
)
target_include_directories(mh4g_runtime
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}"
    PRIVATE "${MH4G_PORT_SRC}" "${MH4G_RECOMP_RUNTIME}")
target_link_libraries(mh4g_runtime PRIVATE citra_core citra_common video_core)
# Upstream's backend is built under Dekopon's warning flags; warnings are reported, not fatal.
target_compile_options(mh4g_runtime PRIVATE -Wno-error)

# S2-12 diagnostic build: per-function call counts (upstream's RC_CALL_COUNTS) and the event
# counters of patches/0003-recomp-runtime-stats.patch, which MH4G_RECOMP_RUNTIME must contain.
# --perf then prints them every 10 s. Every guest function pays a counter, so the speed of this
# build is not representative; only the counts per VBlank are.
option(MH4G_RC_STATS "Count calls and recompiled-code events (diagnostic build, S2-12)" OFF)
if(MH4G_RC_STATS)
    target_compile_definitions(mh4g_guest_code PRIVATE RC_CALL_COUNTS)
    target_compile_definitions(mh4g_runtime PRIVATE MH4G_RC_STATS)
endif()

# S3-02b experiment: this many extra page checks on every guest memory access (the probes of
# patches/0009-recomp-access-probe.patch, which MH4G_RECOMP_RUNTIME must then contain), to measure
# what the checks cost. 0 in every other build.
set(MH4G_RC_PROBE 0 CACHE STRING "Extra page checks per recompiled memory access (S3-02b)")
if(MH4G_RC_PROBE GREATER 0)
    target_compile_definitions(mh4g_guest_code PRIVATE RC_ACCESS_PROBE=${MH4G_RC_PROBE})
endif()
