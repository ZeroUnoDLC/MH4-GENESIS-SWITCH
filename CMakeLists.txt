cmake_minimum_required(VERSION 3.16)
project(mh4_genesis_probe VERSION 0.1.0 LANGUAGES C)

# Output of `tools/recomp_probe.py --out <dir>`; when set, the recomp_fixture target (G05) is built.
set(MH4G_RECOMP_OUT "" CACHE PATH "C emitted for the recomp fixture, relative to the source tree")
set(MH4G_UPSTREAM "upstream/MH4UltimateDC" CACHE PATH "MH4UltimateDC checkout at the pinned revision")

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
if(NINTENDO_SWITCH)
    # libnx headers use GNU C extensions.
    set(CMAKE_C_EXTENSIONS ON)
else()
    set(CMAKE_C_EXTENSIONS OFF)
    enable_testing()
endif()

if(MSVC)
    set(MH4G_WARNINGS /W4)
else()
    set(MH4G_WARNINGS -Wall -Wextra -Wpedantic)
endif()

# Packages a probe as an NRO on Switch, or registers it with CTest on the host.
function(mh4g_probe target title test_name)
    if(NINTENDO_SWITCH)
        nx_generate_nacp(OUTPUT ${target}.nacp NAME "${title}" AUTHOR "MH4 Genesis")
        nx_create_nro(${target} OUTPUT ${target}.nro NACP ${target}.nacp)
    else()
        add_test(NAME ${test_name} COMMAND ${target})
    endif()
endfunction()

# Object libraries: linked straight into each probe, so the host toolchain needs no archiver.
add_library(mh4g_platform OBJECT app/platform.c)
target_include_directories(mh4g_platform PUBLIC app)
target_compile_options(mh4g_platform PRIVATE ${MH4G_WARNINGS})

add_executable(abi_probe app/main.c tests/abi_probe.c)
target_include_directories(abi_probe PRIVATE tests)
target_compile_options(abi_probe PRIVATE ${MH4G_WARNINGS})
target_link_libraries(abi_probe PRIVATE mh4g_platform)
mh4g_probe(abi_probe "MH4 Genesis ABI Probe" synthetic_guest_abi)

# G07: Horizon's answer to the native runtime's memory contract (Switch only).
if(NINTENDO_SWITCH)
    add_executable(memory_probe app/memory_main.c tests/memory_probe.c)
    target_include_directories(memory_probe PRIVATE tests)
    target_compile_options(memory_probe PRIVATE ${MH4G_WARNINGS})
    target_link_libraries(memory_probe PRIVATE mh4g_platform)
    mh4g_probe(memory_probe "MH4 Genesis Memory Probe" memory_probe)
endif()

if(MH4G_RECOMP_OUT)
    if(MSVC)
        message(FATAL_ERROR "recomp_fixture uses upstream's GNU/Clang flags; configure with GCC or Clang")
    endif()
    get_filename_component(recomp_out "${MH4G_RECOMP_OUT}" ABSOLUTE BASE_DIR "${CMAKE_SOURCE_DIR}")
    get_filename_component(recomp_runtime "${MH4G_UPSTREAM}/tools/recomp/runtime" ABSOLUTE
                           BASE_DIR "${CMAKE_SOURCE_DIR}")
    file(GLOB recomp_sources CONFIGURE_DEPENDS "${recomp_out}/src/*.c")
    if(NOT recomp_sources OR NOT EXISTS "${recomp_runtime}/rc_dll.c")
        message(FATAL_ERROR "recomp_fixture needs `tools/recomp_probe.py --emit-only --out ${MH4G_RECOMP_OUT}` "
                            "and the runtime in ${recomp_runtime}")
    endif()

    # Emitted code and upstream loader, with upstream's semantic flags (port/CMakeLists.txt) and
    # without the project warnings. RC_CALL_COUNTS is upstream's diagnostic build: it shows which
    # translated functions ran.
    add_library(recomp_fixture_code OBJECT ${recomp_sources} "${recomp_runtime}/rc_dll.c")
    target_include_directories(recomp_fixture_code SYSTEM PUBLIC "${recomp_runtime}")
    target_compile_definitions(recomp_fixture_code PUBLIC RC_PAGED RC_CALL_COUNTS)
    set_target_properties(recomp_fixture_code PROPERTIES C_EXTENSIONS ON)
    target_compile_options(recomp_fixture_code PRIVATE
                           -fno-strict-aliasing -fwrapv -ffp-contract=off -frounding-math)

    add_executable(recomp_fixture app/recomp_main.c tests/recomp_fixture.c)
    target_include_directories(recomp_fixture PRIVATE tests)
    target_compile_options(recomp_fixture PRIVATE ${MH4G_WARNINGS})
    target_link_libraries(recomp_fixture PRIVATE recomp_fixture_code mh4g_platform)
    mh4g_probe(recomp_fixture "MH4 Genesis Recomp Fixture" recomp_fixture)
endif()
