cmake_minimum_required(VERSION 3.13)
project(openpod C)

set(RAYLIB ${CMAKE_SOURCE_DIR}/work/raylib/src)
set(GLUE ${CMAKE_SOURCE_DIR}/work/glue)
add_executable(openpod
    source/main.c source/shims.c source/pad.c source/audio.c source/media.c
    ${GLUE}/rgui_wrapper.c ${GLUE}/utils_log.c
    ${RAYLIB}/rcore.c ${RAYLIB}/rshapes.c ${RAYLIB}/rtextures.c ${RAYLIB}/rtext.c ${RAYLIB}/rmodels.c)

find_package(PkgConfig REQUIRED)
pkg_check_modules(SDL2 REQUIRED sdl2)

target_include_directories(openpod PRIVATE ${RAYLIB} ${GLUE} ${SDL2_STATIC_INCLUDE_DIRS})
target_compile_definitions(openpod PRIVATE
    PLATFORM_DESKTOP_SDL GRAPHICS_API_OPENGL_33 SUPPORT_MODULE_RAUDIO=0 _GNU_SOURCE
    SUPPORT_FILEFORMAT_JPG=1 RL_DEFAULT_BATCH_BUFFERS=4)
target_link_directories(openpod PRIVATE ${SDL2_STATIC_LIBRARY_DIRS})
target_link_libraries(openpod
    ${CMAKE_SOURCE_DIR}/rust/target/aarch64-nintendo-switch-freestanding/release/libopen_pod.a
    ${SDL2_STATIC_LDFLAGS} m)
target_link_options(openpod PRIVATE -Wl,--wrap=pthread_create)

nx_generate_nacp(${CMAKE_BINARY_DIR}/openpod.nacp NAME "open-pod" AUTHOR "wberger, Switch 2 port" VERSION "1.3.3")
nx_create_nro(openpod OUTPUT ${CMAKE_BINARY_DIR}/openpod.nro NACP ${CMAKE_BINARY_DIR}/openpod.nacp)
