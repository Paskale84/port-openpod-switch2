FROM docker.io/devkitpro/devkita64:20260219
RUN dkp-pacman -Sy --noconfirm devkitA64 switch-sdl2 switch-pkg-config
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates cmake make git patch gcc libc6-dev python3
RUN curl -fsSL -o /tmp/install.sh https://raw.githubusercontent.com/ouncebrew/ounce-devkit/HEAD/install.sh && sh /tmp/install.sh
ENV RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo
RUN curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain nightly-2026-10-20 -c rust-src
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg
