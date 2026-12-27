#!/usr/bin/env python3
"""Turns a clean open-pod checkout into the Switch 2 version. Usage: apply.py OPEN_POD_DIR [LIBC_DIR]"""
import re
import shutil
import sys
from pathlib import Path

port = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()


def edit(path, old, new):
    file = root / path
    text = file.read_text()
    if text.count(old) != 1:
        sys.exit(f"apply.py: expected once in {path}: {old!r} (found {text.count(old)})")
    file.write_text(text.replace(old, new))


def drop(path, *names):
    """Removes dependency lines from a Cargo.toml."""
    file = root / path
    text = file.read_text()
    for name in names:
        text, count = re.subn(rf"(?m)^{re.escape(name)}(\.workspace)?\s*=.*\n", "", text)
        if not count:
            sys.exit(f"apply.py: no {name} in {path}")
    file.write_text(text)


def replace(source, target):
    shutil.copyfile(port / "files" / source, root / target)


shutil.copytree(port / "stubs", root / "stubs", dirs_exist_ok=True)

# workspace: our small gilrs and sys-locale, a logger without extras
edit("Cargo.toml", 'gilrs = "0.11"', 'gilrs = { path = "stubs/gilrs" }')
edit("Cargo.toml", 'sys-locale = "0.3"', 'sys-locale = { path = "stubs/sys-locale" }')
edit("Cargo.toml", 'env_logger = "0.11"', 'env_logger = { version = "0.11", default-features = false }')
edit("Cargo.toml", 'members = ["crates/*", "apps/*"]', 'members = ["crates/*", "apps/game"]\nexclude = ["stubs"]')
if len(sys.argv) > 2:
    with open(root / "Cargo.toml", "a") as cargo:
        cargo.write(f"\n[patch.crates-io]\nlibc = {{ path = '{sys.argv[2]}' }}\n")

# no home folder on the console
drop("crates/open-pod-data/Cargo.toml", "dirs")
edit("crates/open-pod-data/src/locate.rs", "dirs::data_dir(),", 'Some(PathBuf::from("sdmc:/switch")),')

# films and music: not yet
drop("crates/open-pod-video/Cargo.toml", "ffmpeg-next", "static-ffmpeg")
replace("video_error.rs", "crates/open-pod-video/src/error.rs")
replace("video_film.rs", "crates/open-pod-video/src/film.rs")
replace("video_music.rs", "crates/open-pod-video/src/music.rs")
edit("crates/open-pod-video/src/lib.rs", "mod reorder;\n", "")

# no internet races
drop("crates/open-pod-iroh/Cargo.toml", "iroh", "iroh-tickets", "tokio")
replace("iroh_lib.rs", "crates/open-pod-iroh/src/lib.rs")

# audio over SDL; raylib is built by CMake, its bindings come with the kit
replace("audio.rs", "crates/open-pod-device/src/audio.rs")
edit("crates/open-pod-device/Cargo.toml", "raylib.workspace = true\n",
     'raylib.workspace = true\nraylib-sys = { version = "6", features = ["nobuild", "nobindgen"] }\n')

# the game, as a library that source/main.c starts
drop("apps/game/Cargo.toml", "rfd", "static-ffmpeg")
edit("apps/game/Cargo.toml", "[dependencies]",
     '[lib]\nname = "open_pod"\npath = "src/main.rs"\ncrate-type = ["staticlib"]\n\n[dependencies]')
edit("apps/game/Cargo.toml", "[package]\n", "[package]\nautobins = false\n")
replace("data_picker.rs", "apps/game/src/data_picker.rs")
main = "apps/game/src/main.rs"
edit(main, '.default_filter_or("info")).init();',
     '.default_filter_or("info"))\n        .target(log_target())\n        .init();')
edit(main, "Cli::parse();", 'Cli::parse_from(["open-pod"]);')
edit(main, ".resizable()\n        .msaa_4x()\n        ", "")
# the screen's own size: 1080p in the hand, up to 4K in the dock
edit(main, ".size(WIDTH as i32, HEIGHT as i32)", ".size(screen_size().0 as i32, screen_size().1 as i32)")
edit(main, "open_pod_menu::Resolution::new(WIDTH, HEIGHT)",
     "open_pod_menu::Resolution::new(screen_size().0, screen_size().1)")
edit(main, "/// The window's size until the settings are applied.\nconst WIDTH: u32 = 1280;\nconst HEIGHT: u32 = 800;\n", "")
display = "apps/game/src/display.rs"
# 4x antialiasing, unless a file named "noaa" is in the game's folder
edit(main, "let (mut rl, thread) = builder.build();",
     '''if !std::path::Path::new("sdmc:/switch/openpod/noaa").exists() {
        builder.msaa_4x();
        log::info!("antialiasing: 4x");
    }
    let (mut rl, thread) = builder.build();''')
# one fixed window: the console has no window modes
edit(display, "for step in steps(self.window, wanted) {", "for step in steps(self.window, wanted).into_iter().take(0) {")
text = (root / display).read_text()
text, count = re.subn(r"(?s)(pub\(crate\) fn monitor\(\) -> Resolution \{\n).*?(\n\})",
                      r"\1    let (width, height) = crate::screen_size();\n    Resolution::new(width, height)\2", text)
if count != 1:
    sys.exit("apply.py: monitor() not found")
(root / display).write_text(text)
with open(root / main, "a") as file:
    file.write((port / "files" / "switch_entry.rs").read_text())

print("open-pod: Switch 2 changes applied")

# A new view, "Hood": just above the bonnet, with the car in sight. It comes first on the camera key.
options = "crates/open-pod-options/src/camera.rs"
edit(options, "    SplitFar,\n}", "    SplitFar,\n    /// Switch 2 port: over the bonnet, the car shown.\n    Hood,\n}")
edit(options, "(_, Self::Bonnet)\n", "(_, Self::Bonnet | Self::Hood)\n")
edit(options, "            (Views::Single, Self::Bonnet) => Self::ChaseNear,",
     "            (_, Self::Hood) => Self::Bonnet,\n            (Views::Single, Self::Bonnet) => Self::ChaseNear,")
edit(options, "_ => Self::Bonnet,", "_ => Self::Hood,")

physics = "crates/open-pod-physics/src/camera.rs"
edit(physics, "CameraMode::Bonnet => None,", "CameraMode::Bonnet | CameraMode::Hood => None,")
edit(physics, "CameraMode::Bonnet => car.rot[0],", "CameraMode::Bonnet | CameraMode::Hood => car.rot[0],")
edit(physics, "if self.blending && self.mode == CameraMode::Bonnet {",
     "if self.blending && matches!(self.mode, CameraMode::Bonnet | CameraMode::Hood) {")
edit(physics, "        if self.mode == CameraMode::Bonnet {\n            return;",
     "        if matches!(self.mode, CameraMode::Bonnet | CameraMode::Hood) {\n            return;")
edit(physics, "            _ => self.chase(car, target, dt),", """            CameraMode::Hood => {
                let [x, y, z] = car.rot;
                let [back, up, tilt] = hood_place();
                self.pose.forward = x - z.scale(tilt);
                self.pose.right = y;
                self.pose.up = z + x.scale(tilt);
                self.pose.pos = target + z.scale(up) - x.scale(back);
            }
            _ => self.chase(car, target, dt),""")
with open(root / physics, "a") as f:
    f.write('''
/// The hood view's place: behind the front wheels, above them, and tilt downwards. Read once from
/// `hood.txt` (three numbers) so that it can be adjusted without building again.
fn hood_place() -> [Fixed; 3] {
    static PLACE: std::sync::OnceLock<[i32; 3]> = std::sync::OnceLock::new();
    PLACE
        .get_or_init(|| {
            let mut place = [1.8_f32, 1.5, 0.12];
            if let Ok(text) = std::fs::read_to_string("sdmc:/switch/openpod/hood.txt") {
                let numbers = text.split_whitespace().map(|n| n.replace(',', ".").parse::<f32>());
                for (slot, number) in place.iter_mut().zip(numbers) {
                    if let Ok(number) = number
                        && number.abs() <= 10.0
                    {
                        *slot = number;
                    }
                }
            }
            place.map(|value| (value * 65536.0) as i32)
        })
        .map(Fixed::from_raw)
}
''')

settings = "crates/open-pod-menu/src/settings_file.rs"
edit(settings, "    SplitFar,\n}", "    SplitFar,\n    Hood,\n}")
edit(settings, "CameraFile, CameraMode, ChaseFar, Bonnet, ChaseNear, SplitNear, SplitFar\n",
     "CameraFile, CameraMode, ChaseFar, Bonnet, ChaseNear, SplitNear, SplitFar, Hood\n")

# Leaving the game: stop the sound, then let libnx close the screen. Each step is logged, and
# raylib's and SDL's teardown, a suspect for a black screen, is left out.
edit(main, "    play(&mut rl, &thread, &data, &cli, &mut menus, &mut peripherals)\n",
     '''    let result = play(&mut rl, &thread, &data, &cli, &mut menus, &mut peripherals);
    log::info!("exit: menus closed");
    if let Err(error) = &result {
        log::error!("{error:?}");
    }
    drop(menus);
    drop(speakers);
    log::info!("exit: sound stopped");
    std::thread::sleep(std::time::Duration::from_millis(200));
    log::info!("exit: leaving");
    std::process::exit(i32::from(result.is_err()))
''')
