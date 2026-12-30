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

# Every track and car of the DATA folder, and a quick way to them.
# The menus list what CIRCUITS.BIN, VOITURES.BIN and VOITURE2.BIN name; files these do not name are
# added after them, if they can be read. The tracks and cars that the Gold edition added have only
# their 3dfx file (.BL4, .BV4): that is enough.
game_data = "crates/open-pod-data/src/game_data.rs"
edit(game_data, "        self.parse(TRACK_LIST, open_pod_formats::track_list::parse)\n",
     '''        let mut tracks = self.parse(TRACK_LIST, open_pod_formats::track_list::parse)?;
        let listed: Vec<String> = tracks.iter().map(|track| track.file.clone()).collect();
        for id in self.unlisted(TRACK_DIR, TRACK_EXTENSION, &listed) {
            let entry = TrackEntry {
                id: id.clone(),
                variant: AssetVariant::Voodoo,
            };
            match self.load_track(&entry) {
                Ok(track) => {
                    let mut levels = track.forward.difficulties.iter();
                    let length = levels
                        .find_map(|level| level.graph.as_ref())
                        .map_or(0.0, |graph| graph.length.to_f32());
                    if track.forward.grid.is_empty() {
                        log::warn!("track {id}: not in the list, and it has no starting grid");
                        continue;
                    }
                    log::info!("track {id}: added to the menus");
                    tracks.push(TrackListEntry {
                        name: title(&id),
                        level: title(&id),
                        file: id,
                        shown: true,
                        mirrored: track.reverse.is_some(),
                        laps: if length > 0.0 {
                            (12_000.0 / length).round().clamp(2.0, 8.0) as u8
                        } else {
                            3
                        },
                        length: length.max(0.0) as u32,
                    });
                }
                Err(error) => log::warn!("track {id}: not in the list, and not readable: {error}"),
            }
        }
        let shown = tracks.iter().filter(|track| track.shown).count();
        log::info!("tracks: {} listed, {shown} shown", tracks.len());
        Ok(tracks)
''')
edit(game_data, "        self.car_list(BONUS_CARS)\n",
     '''        let mut bonus = self.car_list(BONUS_CARS)?;
        let race = self.race_car_list()?;
        let listed: Vec<String> = race.iter().chain(&bonus).map(|c| c.file.clone()).collect();
        for id in self.unlisted(CAR_DIR, CAR_EXTENSION, &listed) {
            let entry = CarEntry {
                id: id.clone(),
                variant: AssetVariant::Voodoo,
            };
            match self.load_car(&entry) {
                Ok(_) => {
                    log::info!("car {id}: added to the menus");
                    bonus.push(CarListEntry::new(&id, &id));
                }
                Err(error) => log::warn!("car {id}: not in the lists, and not readable: {error}"),
            }
        }
        log::info!("cars: {} to race, {} more", race.len(), bonus.len());
        Ok(bonus)
''')
edit(game_data, "    /// The race cars as shipped, `VOIRESET.BIN`.\n",
     '''    /// The 3dfx files of a folder that a list does not name; `TEST` is the test drive's own.
    fn unlisted(&self, dir: &str, extension: &str, listed: &[String]) -> Vec<String> {
        let stems = |variant| self.stems(dir, &suffix(extension, variant)).unwrap_or_default();
        let known = |id: &String| listed.contains(id) || id == "TEST";
        let mut found = stems(AssetVariant::Voodoo);
        for id in stems(AssetVariant::Software) {
            if !known(&id) && !found.contains(&id) {
                log::warn!("{dir}/{id}: not in the list; its {extension}4 file is missing");
            }
        }
        found.retain(|id| !known(id));
        found
    }

    /// The race cars as shipped, `VOIRESET.BIN`.
''')
text = (root / game_data).read_text()
text = text.replace("#[cfg(test)]\nmod tests {", '''/// A file's name as the menus write it: `Beltane`.
fn title(id: &str) -> String {
    let lower = id.to_ascii_lowercase();
    let mut letters = lower.chars();
    letters.next().map_or_else(String::new, |first| {
        first.to_ascii_uppercase().to_string() + letters.as_str()
    })
}

#[cfg(test)]
mod tests {
    #[test]
    fn unlisted_files_need_their_3dfx_version() {
        let mut src = MemorySource::new();
        for file in ["OLD.BL3", "OLD.BL4", "NEW.BL3", "NEW.BL4", "GOLD.BL4", "SOFT.BL3", "TEST.BL4"] {
            src.insert(&format!("BINARY/CIRCUITS/{file}"), vec![]);
        }
        let data = GameData::new(src);
        let found = data.unlisted(TRACK_DIR, TRACK_EXTENSION, &["OLD".to_owned()]);
        assert_eq!(found, ["GOLD", "NEW"]);
        assert_eq!(title("NEWTRACK"), "Newtrack");
    }
''', 1)
(root / game_data).write_text(text)

# All the cars in the car menu, one after the other: the eight of the races, then the others. The
# car swap has nothing left to do, and its button goes.
menus = "apps/game/src/menus.rs"
edit(menus, "        cars: choices(&race, CAR_PREVIEWS)?,\n        bonus_cars: choices(&bonus, BONUS_PREVIEWS)?,\n",
     """        cars: {
            let mut cars = choices(&race, CAR_PREVIEWS)?;
            cars.extend(choices(&bonus, BONUS_PREVIEWS)?);
            cars
        },
        bonus_cars: Vec::new(),
""")
edit("crates/open-pod-menu/src/handlers.rs", "        self.set_state(cars::SWAP, OptionState::Selectable);\n",
     """        let swap = if self.catalog.bonus_cars.is_empty() {
            OptionState::Hidden
        } else {
            OptionState::Selectable
        };
        self.set_state(cars::SWAP, swap);
""")
# a championship's save names a car past the eight by its own list too
edit("apps/game/src/championship_files.rs", "    let entries = data.race_cars(AssetVariant::Voodoo).unwrap_or_default();\n    // Each player's table.",
     "    let entries = data.race_cars(AssetVariant::Voodoo).unwrap_or_default();\n    // Each player's table: the eight race cars' (another car's setup is not kept).")

# L and R: the pages of the track menu, the car before and the next.
front_end = "crates/open-pod-menu/src/front_end.rs"
edit(front_end, "    /// F1: the help screen.\n    Help,\n}",
     "    /// F1: the help screen.\n    Help,\n    /// Switch 2 port: L, the page or the car before.\n    PageBack,\n"
     "    /// Switch 2 port: R, the next page or another car.\n    PageOn,\n}")
edit(front_end, "                Action::Escape => self.escape(),\n",
     "                Action::Escape => self.escape(),\n"
     "                Action::PageBack | Action::PageOn => {\n"
     "                    self.shoulder(action == Action::PageOn);\n"
     "                    None\n                }\n")
pads = "apps/game/src/pads.rs"
edit(pads, "                Button::East => Some(Action::Escape),\n",
     "                Button::East => Some(Action::Escape),\n"
     "                Button::LeftTrigger => Some(Action::PageBack),\n"
     "                Button::RightTrigger => Some(Action::PageOn),\n")
menu_lib = "crates/open-pod-menu/src/lib.rs"
edit(menu_lib, "mod car_swap;\n", "mod car_swap;\nmod shoulders;\n")
replace("shoulders.rs", "crates/open-pod-menu/src/shoulders.rs")
edit("crates/open-pod-menu/src/draw.rs", "        frame.texts.extend(self.track_info_texts(menu));\n",
     "        frame.texts.extend(self.track_info_texts(menu));\n        frame.texts.extend(self.shoulder_hint(menu));\n")

# Vibration by side, and the look around with the right stick (files/feel.rs).
car = "crates/open-pod-physics/src/car.rs"
edit(car, "    /// External force, from car hits.\n",
     "    /// Switch 2 port: the last tick's hits as the left and the right hand feel them.\n"
     "    pub knocks: [Fixed; 2],\n    /// External force, from car hits.\n")
edit(car, "            sound_events: Vec::new(),\n", "            sound_events: Vec::new(),\n            knocks: [Fixed::ZERO; 2],\n")
edit("crates/open-pod-physics/src/tick.rs", "        self.sound_events.clear();\n",
     "        self.sound_events.clear();\n        self.knocks = [Fixed::ZERO; 2];\n")
walls = "crates/open-pod-physics/src/walls.rs"
edit(walls, "                self.damage_hit(ZONE_SINGLE[index], strength);\n",
     "                self.damage_hit(ZONE_SINGLE[index], strength);\n                self.note_knock(-n, corner_side(index), strength);\n")
edit(walls, "                self.damage_hit(zones, j.sar(HIT_SHARE_SHIFT));\n",
     "                self.damage_hit(zones, j.sar(HIT_SHARE_SHIFT));\n                self.note_knock(-n, corner_side(index), j.sar(HIT_SHARE_SHIFT));\n")
edit(walls, "    /// A hit on the body: damage, and the wear of the wheels next to broken zones.\n",
     '''    /// Notes a hit coming `from` a direction, taken on a side of the car (left positive, 0 the
    /// middle): from the flank nearly all of it is that hand's; from the front or behind, more the
    /// hand's of the corner that takes it.
    pub(crate) fn note_knock(&mut self, from: FixedVec3, at: Fixed, strength: Fixed) {
        const FLANK: Fixed = Fixed::from_raw(32_768);
        let across = from.dot(self.rot[1]);
        let (side, tenths) = if across > FLANK || across < -FLANK {
            (across, 1)
        } else {
            (at, 4)
        };
        let other = Fixed::from_raw((i64::from(strength.raw()) * tenths / 10) as i32);
        let [left, right] = if side > Fixed::ZERO {
            [strength, other]
        } else if side < Fixed::ZERO {
            [other, strength]
        } else {
            [strength, strength]
        };
        self.knocks[0] += left;
        self.knocks[1] += right;
    }

    /// A hit on the body: damage, and the wear of the wheels next to broken zones.
''')
with open(root / walls, "a") as f:
    f.write('''
/// The side of a part: the wheels 0 and 1 are the right ones, 2 and 3 the left ones.
fn corner_side(index: usize) -> Fixed {
    match index {
        0 | 1 => -Fixed::ONE,
        2 | 3 => Fixed::ONE,
        _ => Fixed::ZERO,
    }
}

#[cfg(test)]
mod knock_tests {
    use super::*;

    #[test]
    fn a_hit_is_felt_on_its_side() {
        let mut car = Car::new(
            &open_pod_formats::car::CarParams::from_bytes([0; open_pod_formats::car::CAR_PARAMS_SIZE]),
            &[],
            FixedVec3::ZERO,
        );
        // Heading along Y: the car's left is -X.
        let one = Fixed::ONE;
        let zero = Fixed::ZERO;
        car.rot = [
            FixedVec3::new(zero, one, zero),
            FixedVec3::new(-one, zero, zero),
            FixedVec3::new(zero, zero, one),
        ];
        let ten = Fixed::from_int(10);
        let mut felt = |from: FixedVec3, at: Fixed| {
            car.knocks = [zero; 2];
            car.note_knock(from, at, ten);
            car.knocks.map(|k| (k.to_f32() * 10.0).round() as i32)
        };
        // From the right flank, even on a left corner; from the left; the front, by corner.
        assert_eq!(felt(FixedVec3::new(one, zero, zero), one), [10, 100]);
        assert_eq!(felt(FixedVec3::new(-one, zero, zero), -one), [100, 10]);
        assert_eq!(felt(FixedVec3::new(zero, one, zero), -one), [40, 100]);
        assert_eq!(felt(FixedVec3::new(zero, one, zero), zero), [100, 100]);
        assert_eq!(corner_side(0), -one);
        assert_eq!(corner_side(3), one);
    }
}
''')
collide = "crates/open-pod-physics/src/collide.rs"
edit(collide, "    b.damage_hit(zones_b, j);\n",
     "    b.damage_hit(zones_b, j);\n    b.note_knock(-n, (contact.point - b.pos).dot(b.rot[1]), j.sar(2));\n")
edit(collide, "    a.damage_hit(zones_a, j);\n",
     "    a.damage_hit(zones_a, j);\n    a.note_knock(n, (contact.point - a.pos).dot(a.rot[1]), j.sar(2));\n")
edit("crates/open-pod-physics/src/objects.rs", "    car.damage_hit(hit_zones, j);\n",
     "    car.damage_hit(hit_zones, j);\n    car.note_knock(n, (contact.point - car.pos).dot(car.rot[1]), j.sar(2));\n")
replace("feel.rs", "apps/game/src/feel.rs")
edit(main, "mod display;\n", "mod display;\nmod feel;\n")
edit("apps/game/src/session.rs", "        self.drive_cars();\n        self.camera_events();\n",
     "        self.drive_cars();\n        if run == TickRun::First && !self.humans.is_empty() {\n"
     "            for (player, car) in self.cars[..self.humans.len()].iter().enumerate() {\n"
     "                crate::feel::tick(player, car);\n            }\n        }\n        self.camera_events();\n")
edit("apps/game/src/session/views.rs",
     "        let view = &self.viewers[view].view;\n        view.0.lerp(&view.1, self.clock.interpolation_alpha())\n",
     '''        let viewer = &self.viewers[view];
        let shown = viewer.view.0.lerp(&viewer.view.1, self.clock.interpolation_alpha());
        let player = viewer.watched;
        if viewer.owner != Some(player) || player >= self.humans.len() {
            return shown;
        }
        // The right stick turns the picture about the car; on the bonnet, about the eye.
        let pivot = if viewer.camera.mode == CameraMode::Bonnet {
            shown.pos
        } else {
            glam::Vec3::from(self.car_pose(player).chassis)
        };
        crate::feel::looked(player, shown, pivot)
''')
loop = "apps/game/src/race_loop.rs"
edit(loop, "        renderer.update_trails(&self.session);\n",
     '''        // One player: every controller is theirs; two: each their own.
        gilrs::racing(self.session.humans.len() as i32);
        for (player, human) in self.session.humans.iter().enumerate() {
            let racing = !(human.race.as_ref())
                .is_some_and(|race| race.progress.finish_time.is_some());
            let stick = host.peripherals.pads.right_stick(player);
            let seconds = frame_micros as f32 / MICROS_PER_SECOND;
            crate::feel::frame(player, stick, seconds, racing);
        }
        renderer.update_trails(&self.session);
''')
edit(loop, "            return Ok(None);\n        };\n        // *Port:* a session's race is left",
     "            return Ok(None);\n        };\n        crate::feel::stop();\n        // *Port:* a session's race is left")
edit(loop, "    speakers.new_race();\n    log::info!(\"audio: {} underruns\"",
     "    crate::feel::stop();\n    speakers.new_race();\n    log::info!(\"audio: {} underruns\"")
edit(pads, "    /// A pad's button went down this frame: films end.\n",
     '''    /// Switch 2 port: a player's right stick, right and up positive.
    pub(crate) fn right_stick(&self, player: usize) -> (f32, f32) {
        (self.gilrs.as_ref())
            .and_then(|gilrs| gilrs.gamepads().nth(player))
            .map_or((0.0, 0.0), |(_, pad)| {
                (
                    pad.value(GilrsAxis::RightStickX),
                    pad.value(GilrsAxis::RightStickY),
                )
            })
    }

    /// A pad's button went down this frame: films end.
''')

# What only has a 3dfx file does not take the other styles away from the rest: Optimized uses that
# file alone, and a race with it in the Software style is drawn as Optimized.
edit(menus, "        let all_tracks = holds(&tracks, catalog.tracks.iter().map(|t| &t.file));\n",
     """        // Missing in software only: no matter.
        let gold = |file: &String| {
            let has = |ids: Vec<String>| ids.iter().any(|id| id.eq_ignore_ascii_case(file));
            let stems = |variant| {
                let mut ids: Vec<String> = Vec::new();
                ids.extend(data.tracks(variant).into_iter().flatten().map(|e| e.id));
                ids.extend(data.cars(variant).into_iter().flatten().map(|e| e.id));
                ids
            };
            variant == AssetVariant::Software
                && !has(stems(AssetVariant::Software))
                && has(stems(AssetVariant::Voodoo))
        };
        let wanted = catalog.tracks.iter().map(|t| &t.file).filter(|f| !gold(f));
        let all_tracks = holds(&tracks, wanted);
""")
edit(menus, "holds(&cars, cars_shown.map(|c| &c.file))", "holds(&cars, cars_shown.map(|c| &c.file).filter(|f| !gold(f)))")
# a car without a portrait shows its model
edit(menus, "                    file: car.file.clone(),\n                    preview,\n",
     """                    file: car.file.clone(),
                    preview: match data.load_preview(&car.file) {
                        Ok(Some(_)) => preview,
                        _ => {
                            log::info!("car {}: no portrait, its model instead", car.file);
                            -1
                        }
                    },
""")
edit("crates/open-pod-menu/src/graphics.rs", "        self.settings.graphics.cars == CarView::Model\n",
     "        self.settings.graphics.cars == CarView::Model || self.catalog.cars[self.car].preview < 0\n")
with open(root / "apps/game/src/look.rs") as f:
    text = f.read()
mark = "#[cfg(test)]\nmod tests {"
if text.count(mark) != 1:
    sys.exit("apply.py: look.rs tests not found")
text = text.replace(mark, """/// `style`, or Optimized where Software lacks a file: the Gold tracks and cars have only the 3dfx.
pub(crate) fn fitted<S: AssetSource>(
    data: &GameData<S>,
    style: Style,
    track: Option<&str>,
    cars: &[&str],
) -> Style {
    if style != Style::Software {
        return style;
    }
    let tracks = data.tracks(AssetVariant::Software).unwrap_or_default();
    let known = data.cars(AssetVariant::Software).unwrap_or_default();
    let whole = track.is_none_or(|id| tracks.iter().any(|t| t.id.eq_ignore_ascii_case(id)))
        && (cars.iter()).all(|id| known.iter().any(|c| c.id.eq_ignore_ascii_case(id)));
    if whole { style } else { Style::Optimized }
}

""" + mark)
(root / "apps/game/src/look.rs").write_text(text)
edit(loop, "    } = RaceAssets::load(data, setup, setup.style)?;\n", "    } = RaceAssets::load(data, setup, style)?;\n")
edit(loop, "        load_rivals(data, setup.style, &track, difficulty,", "        load_rivals(data, style, &track, difficulty,")
edit(loop, "RaceRenderer::upload(rl, thread, &track, cars, setup.split, setup.style)?", "RaceRenderer::upload(rl, thread, &track, cars, setup.split, style)?")
edit(loop, "    // The loading screen while the race loads, then until its bar is full.\n",
     """    let style = {
        let racers = setup.racers();
        let cars: Vec<&str> = racers.iter().map(|racer| racer.car).collect();
        crate::look::fitted(data, setup.style, Some(&setup.track), &cars)
    };
    // The loading screen while the race loads, then until its bar is full.
""")
edit("apps/game/src/demo.rs", "    let style = setup.style;\n", "    let style = crate::look::fitted(data, setup.style, Some(&setup.track), &[]);\n")
edit("apps/game/src/menu_views.rs", "                    let newest = self.car.newest();\n",
     "                    let style = crate::look::fitted(data, style, None, &[file.as_str()]);\n                    let newest = self.car.newest();\n")

# A second controller for the split screen. A player without a pad in controls.toml gets one: player
# 2 the actions as player 1 has them, on the second pad; player 1 the shoulders and the left stick.
inputs = "apps/game/src/input.rs"
edit(inputs, "pub(crate) fn load_bindings<S: AssetSource>(data: &GameData<S>) -> Bindings {\n",
     """pub(crate) fn load_bindings<S: AssetSource>(data: &GameData<S>) -> Bindings {
    with_pads(saved_bindings(data))
}

/// Switch 2 port: each player's pad, where none is bound.
fn with_pads(mut bindings: Bindings) -> Bindings {
    use open_pod_input::{Action, Direction, PadAxis, PadButton, Source};
    let pad = |number| Pad {
        uuid: *b"switch2-pad-0001",
        number,
    };
    let usual = |action, pad| match action {
        Action::Accelerate => Source::PadButton { pad, button: PadButton::RightTrigger },
        Action::Brake => Source::PadButton { pad, button: PadButton::LeftTrigger },
        Action::GearUp => Source::PadButton { pad, button: PadButton::RightBumper },
        Action::GearDown => Source::PadButton { pad, button: PadButton::LeftBumper },
        Action::TurnLeft => Source::PadAxis {
            pad,
            axis: PadAxis::LeftStickX,
            direction: Direction::Negative,
        },
        Action::TurnRight => Source::PadAxis {
            pad,
            axis: PadAxis::LeftStickX,
            direction: Direction::Positive,
        },
    };
    for (player, number) in Player::ALL.into_iter().zip([1, 2]) {
        let has_pad = Action::ALL.into_iter().any(|action| {
            (bindings.source(player, action)).is_some_and(|source| source.pad().is_some())
        });
        if has_pad || bindings.player_of_pad(pad(number)).is_some() {
            continue;
        }
        for action in Action::ALL {
            let source = match bindings.source(Player::One, action) {
                Some(Source::PadButton { button, .. }) if player == Player::Two => {
                    Source::PadButton { pad: pad(number), button }
                }
                Some(Source::PadAxis { axis, direction, .. }) if player == Player::Two => {
                    Source::PadAxis { pad: pad(number), axis, direction }
                }
                _ => usual(action, pad(number)),
            };
            bindings.bind(player, action, source);
        }
    }
    bindings
}

fn saved_bindings<S: AssetSource>(data: &GameData<S>) -> Bindings {
""")
