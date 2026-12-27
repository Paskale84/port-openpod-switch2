#!/usr/bin/env python3
"""Converts POD's AVI films for the Switch 2 port. Usage: convert_videos.py VIDEO_DIR OUT_DIR"""
import json
import struct
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

RATE = 48000


def run(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE).stdout


def jpegs(data):
    at = 0
    while True:
        start = data.find(b"\xff\xd8", at)
        if start < 0:
            return
        end = data.find(b"\xff\xd9", start + 2)
        if end < 0:
            return
        yield data[start:end + 2]
        at = end + 2


def convert(source, target):
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(source)))
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_sound = any(s["codec_type"] == "audio" for s in info["streams"])
    fps = Fraction(video["r_frame_rate"])
    width, height = video["width"], video["height"]
    pictures = list(jpegs(run("ffmpeg", "-v", "error", "-i", str(source), "-map", "0:v:0",
                              "-r", str(fps), "-fps_mode", "cfr", "-c:v", "mjpeg", "-q:v", "3",
                              "-pix_fmt", "yuvj420p", "-f", "image2pipe", "-")))
    sound = b""
    if has_sound:
        sound = run("ffmpeg", "-v", "error", "-i", str(source), "-map", "0:a:0",
                    "-ar", str(RATE), "-ac", "2", "-f", "s16le", "-")
    milliseconds = int(len(pictures) * 1000 / fps)
    with open(target, "wb") as out:
        out.write(b"P2V1" + struct.pack("<IIII", width, height, milliseconds, int(bool(sound))))
        done = 0
        for index, picture in enumerate(pictures):
            end = int((index + 1) * RATE / fps) * 4
            piece = sound[done:end]
            done += len(piece)
            if piece:
                out.write(b"\x01" + struct.pack("<I", len(piece)) + piece)
            out.write(b"\x00" + struct.pack("<II", int(index * 1000 / fps), len(picture)) + picture)
        if done < len(sound):
            out.write(b"\x01" + struct.pack("<I", len(sound) - done) + sound[done:])
    print(f"{source.name}: {width}x{height}, {len(pictures)} pictures, "
          f"{'with' if sound else 'no'} sound -> {target.name}")


def main():
    source_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    films = [p for p in sorted(source_dir.iterdir()) if p.suffix.lower() == ".avi"]
    if not films:
        sys.exit(f"no .avi files in {source_dir}")
    for film in films:
        convert(film, out_dir / (film.stem + ".p2v"))


if __name__ == "__main__":
    main()
