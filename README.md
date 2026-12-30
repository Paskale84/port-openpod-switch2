# open-pod for Nintendo Switch 2

A homebrew port of [open-pod](https://github.com/wberger/open-pod), the open-source
re-implementation of POD (Ubi Soft, 1997), to Nintendo Switch 2 with kaiHEN and libounce.

This repository holds only the port: build scripts and patches. The build downloads open-pod
and applies the changes. **No game files are included.** You need your own copy of POD
(tested with POD Gold from GOG).

## Features

- The game with its menus, music and films
- 4K (3840x2160) when docked, 1080p in handheld mode
- A new "Hood" camera view, showing the car: press **-** once during a race
- All the cars in the car menu, with no need to swap them: the eight of the races, then the others
- **L** and **R** turn the pages of the track menu and change the car; a line on the screen says where you are
- Vibration with sides: a hit is felt in the hand of the side it comes from, grass and dirt under the wheels that are on them
- Right stick: down looks behind, left and right to the sides
- Tracks and cars that the game's own lists do not name, as those of POD Gold, are added to the menus (see below)
- Two players on one screen (Main menu → Multi Player → SPLIT), each with a controller: Pro Controllers, pairs of Joy-Con, or one Joy-Con each held sideways.
  Controller 1 is player 1, controller 2 is player 2; a single pair of Joy-Con is parted when the race starts

Not available: races over the network or the internet. Antialiasing is requested but the driver
refused it at 4K, so the game falls back to none.

## Download

The program ready to use, `openpod.nro`, is in the [releases](https://github.com/Paskale84/port-openpod-switch2/releases).
The films still have to be converted from your own copy: see below.

## Build

You need Linux or WSL with Docker.

```sh
sudo bash build.sh                                     # -> out/openpod.nro
sudo bash convert-videos.sh "/mnt/c/GOG Games/POD GOLD"   # -> out/Video/*.p2v
```

## Install

| From | To (SD card) |
|---|---|
| `out/openpod.nro` | `/switch/openpod/` |
| `Track02.mp3` from the game folder | `/switch/openpod/` |
| `DATA` folder from the game | `/switch/openpod/DATA/` |
| `out/Video/*.p2v` | `/switch/openpod/DATA/BINARY/Video/`, next to the `.avi` files |

## Adding tracks and cars

Copy the files into the `DATA` folder; the program finds them at the next start.

| What | Folder | Files |
|---|---|---|
| Track | `DATA/BINARY/CIRCUITS/` | `NAME.BL4`, and `NAME.BL3` if there is one |
| Car | `DATA/BINARY/VOITURES/` | `NAME.BV4`, and `NAME.BV3` if there is one |
| Picture for the menu | `DATA/BINARY/MIMG/` | `NAME.IMG`, optional |
| Sounds of a track | `DATA/BINARY/RESSON/` | `NAME.MEG`, optional |

`log.txt` lists what was added, and why a file was left out. The computer drivers keep the eight race cars.

## Options

Files in `/switch/openpod/`, read at start:

| File | Effect |
|---|---|
| `1080p` (empty) | Keep 1080p in the dock |
| `novibra.txt` (empty) | No vibration |
| `rumble.txt` | Vibration strength in percent: one number, `100` is normal |
| `noaa` (empty) | Do not request antialiasing |
| `hood.txt` | Hood camera: three numbers, `back height tilt` (default `1.8 1.5 0.12`) |

Logs: `log.txt`, `raylib.txt`, `exit.txt`.

## Credits

Thanks to the developers whose work made this possible:

- **Wolfgang Berger**, [open-pod](https://github.com/wberger/open-pod)
- **Ramon Santamaria** and contributors, [raylib](https://github.com/raysan5/raylib) and raygui
- The [raylib-rs](https://github.com/raylib-rs/raylib-rs) team
- The [SDL](https://libsdl.org) team and [devkitPro](https://devkitpro.org)
- [ouncebrew](https://github.com/ouncebrew): libounce, OunceVK and ounce-devkit; and kaiHEN
- [UprisingNX](https://github.com/Angle-Brackets/UprisingRecompiled) and FlashNX, for Rust on Horizon
- **David Reid**, [dr_libs](https://github.com/mackron/dr_libs) (dr_mp3)
- **Sean Barrett**, [stb](https://github.com/nothings/stb) (stb_image)
- [FFmpeg](https://ffmpeg.org), used to convert the films
- Porting help by Claude (Anthropic)

## License

GPL-3.0-or-later, like open-pod. Third-party files keep their own licenses
(`patches/LICENSE.UprisingNX`; raygui: zlib).

POD is a trademark of its owner. This project is not affiliated with or endorsed by Ubisoft.
