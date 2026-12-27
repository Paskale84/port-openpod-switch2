#!/bin/bash
# runs inside the container, in /kit
set -euo pipefail
export PATH="$CARGO_HOME/bin:$PATH"
LIBC_VER=0.2.191
LIB="$(rustc --print sysroot)/lib/rustlib/src/rust/library"

# download the libc sources, then patch them for the Switch
mkdir -p /tmp/fetch/src && touch /tmp/fetch/src/lib.rs
printf '[package]\nname="fetch"\nversion="0.1.0"\nedition="2021"\n[dependencies]\nlibc="=%s"\n' $LIBC_VER > /tmp/fetch/Cargo.toml
(cd /tmp/fetch && cargo fetch)
rm -rf work/libc work/library && mkdir -p work
cp -r "$CARGO_HOME"/registry/src/*/libc-$LIBC_VER work/libc
patch -s -p1 -d work/libc < patches/libc-$LIBC_VER-horizon-aarch64.patch
cp -r "$LIB" work/library
sed -i "/^\[patch.crates-io\]/a libc = { path = '/kit/work/libc' }" work/library/Cargo.toml
sed -i 's/|| (target_vendor == "nintendo" \&\& target_env == "newlib")/|| (target_vendor == "nintendo" \&\& (target_env == "newlib" || target_os == "horizon"))/' work/library/std/build.rs
grep -q 'target_os == "horizon"))' work/library/std/build.rs

# open-pod and raylib, at fixed versions
git config --global --add safe.directory '*'
rm -rf work/open-pod
git clone -q https://github.com/wberger/open-pod work/open-pod
git -C work/open-pod checkout -qf b5540b47612b5162574957c9676796c1af0dfd8f
[ -d work/raylib/.git ] || git clone -q https://github.com/raysan5/raylib work/raylib
git -C work/raylib checkout -qf dbc56a87da87d973a9c5baa4e7438a9d20121d28
# the console's driver may still be reading the vertex buffers when raylib rewrites them
# (menus flickering): give each draw fresh storage
python3 -I port/fix_raylib.py work/raylib/src/rlgl.h work/raylib/src/platforms/rcore_desktop_sdl.c

rm -rf work/glue && cp -r glue work/glue

# our changes on top of the clean open-pod checkout
python3 -I port/apply.py work/open-pod /kit/work/libc

(cd rust && RAYLIB_BINDGEN_LOCATION=/kit/bindings/raylib.rs CARGO_TARGET_DIR=/kit/rust/target \
    __CARGO_TESTS_ONLY_SRC_ROOT=/kit/work/library \
    cargo build --release --manifest-path /kit/work/open-pod/Cargo.toml -p open-pod --lib)

set +u
source "$DEVKITPRO/switch2vars.sh"
set -u
cmake -S . -B build -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/libounce/cmake/Switch2.cmake"
cmake --build build -j4
mkdir -p out && cp build/openpod.nro out/
echo "OK: out/openpod.nro"
