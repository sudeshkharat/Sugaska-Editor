"""
Sugaska Editor - simple video enhancer for YouTube Shorts.

It fixes lighting, colour and sharpness of a video using ffmpeg.

Usage:
    python enhance.py input.mp4 output.mp4
    python enhance.py input.mp4 output.mp4 --preset dark
    python enhance.py input.mp4 output.mp4 --preset dark --shorts
"""

import argparse
import math
import re
import subprocess
import sys

# Each preset is a list of ffmpeg filters (joined with commas later).
PRESETS = {
    # No extra fix (only the "look" is applied)
    "none": [],
    # Normal video, just a little cleanup
    "normal": [
        "eq=contrast=1.05:saturation=1.1",
        "unsharp=5:5:0.8",
    ],
    # Dark / low light video: make it brighter and remove noise
    "dark": [
        "hqdn3d=4:3:6:6",                        # remove noise
        "eq=brightness=0.08:contrast=1.15:gamma=1.3:saturation=1.15",
        "unsharp=5:5:1.0",
    ],
    # Very bright / washed out video
    "bright": [
        "eq=brightness=-0.05:contrast=1.15:gamma=0.85:saturation=1.1",
        "unsharp=5:5:0.8",
    ],
    # Blurry video: stronger sharpening
    "sharp": [
        "hqdn3d=2:2:3:3",
        "unsharp=7:7:1.5",
        "eq=contrast=1.05",
    ],
}

# A "look" is the colour style, chosen by what is in the video
LOOKS = {
    "food": [
        "curves=all='0/0.04 0.25/0.30 0.5/0.56 0.75/0.82 1/1'",   # lift dark parts and midtones
        "huesaturation=saturation=0.45:colors=y+g",               # richer yellow/green food, skin tones left alone
        "eq=saturation=1.06",
        "unsharp=5:5:0.6",
    ],
    "people": [
        "eq=contrast=1.04:saturation=1.08:brightness=0.02",  # gentle, keeps skin natural
        "colorbalance=rm=0.02:bm=-0.02",
    ],
    "other": [],
}


# Skin brightness: lifts the red/orange/yellow tones that skin is made of.
# It works on the whole picture (not only faces), so wood or lips get a bit lighter too.
SKIN = {
    "off": [],
    "slight": ["selectivecolor=reds=0 0 0 -0.15:yellows=0 0 0 -0.12"],
    "more": ["selectivecolor=reds=0 0 0 -0.35:yellows=0 0 0 -0.28"],
}


def look_filters(look, skin="off"):
    """Colour filters for a look (food/people/other) plus the skin brightness."""
    return LOOKS[look] + SKIN[skin]


TARGET_BRIGHTNESS = 112     # the average brightness we aim for (0-255)


def auto_exposure(path):
    """
    Measure how bright the video/photo is and return a filter list
    that makes it brighter or darker so it lands near TARGET_BRIGHTNESS.
    Returns [] if it is already fine (or cannot be measured).
    """
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path,
         "-vf", "fps=2,scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
         "-f", "null", "-"],
        capture_output=True, text=True)
    values = [float(line.split("=")[1]) for line in result.stdout.splitlines()
              if line.startswith("lavfi.signalstats.YAVG=")]
    if not values:
        return []
    average = sum(values) / len(values)
    if abs(average - TARGET_BRIGHTNESS) < 15:
        return []                                   # already fine
    # gamma that moves the average to the target, but never too extreme
    gamma = math.log(average / 255) / math.log(TARGET_BRIGHTNESS / 255)
    gamma = max(0.8, min(1.5, gamma))
    print("Auto lighting: average brightness %.0f, gamma %.2f" % (average, gamma))
    return ["eq=gamma=%.2f" % gamma]


def audio_args(loudness):
    """ffmpeg audio options. Loudness fix makes the volume match YouTube (-14 LUFS)."""
    if loudness:
        return ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k"]
    return ["-c:a", "copy"]


# Shorts are vertical: 1080 wide x 1920 tall
SHORTS_FILTER = (
    "scale=1080:1920:force_original_aspect_ratio=increase,"
    "crop=1080:1920"
)


def build_filters(preset, shorts, look="other", skin="off", extra=()):
    """Return the ffmpeg filter text for a fix type + look."""
    filters = list(PRESETS[preset]) + list(extra) + look_filters(look, skin)
    if shorts:
        filters.insert(0, SHORTS_FILTER)
    return ",".join(filters) or "null"    # "null" = do nothing (ffmpeg needs something)


def get_duration(video):
    """Length of the video in seconds (0 if unknown)."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video],
        capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0


def run_ffmpeg(command, duration=0, on_progress=None, cwd=None):
    """
    Run an ffmpeg command. While it runs, call on_progress(percent) (0-100).
    Raises RuntimeError if ffmpeg fails.
    """
    command = command[:1] + ["-progress", "pipe:1", "-nostats", "-loglevel", "error"] + command[1:]
    process = subprocess.Popen(command, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, cwd=cwd)
    error_lines = []
    for line in process.stdout:
        line = line.strip()
        if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
            try:
                seconds = int(line.split("=")[1]) / 1000000   # value is in microseconds
            except ValueError:
                continue    # ffmpeg says N/A at the very start
            if duration and on_progress:
                on_progress(min(seconds / duration * 100, 100))
        elif not re.match(r"^[a-z_0-9]+=", line):
            error_lines.append(line)    # not a progress line, so it is an error message
    process.wait()
    if process.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + " ".join(error_lines[-3:]))


def enhance(input_path, output_path, preset="normal", shorts=False, on_progress=None,
            look="other", loudness=True, skin="off", auto=False):
    """Fix lighting/sharpness with ffmpeg. Raises RuntimeError if it fails."""
    command = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-vf", build_filters(preset, shorts, look, skin, auto_exposure(input_path) if auto else []),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    ] + audio_args(loudness) + [output_path]
    run_ffmpeg(command, get_duration(input_path), on_progress)


def main():
    parser = argparse.ArgumentParser(description="Enhance a video for YouTube Shorts")
    parser.add_argument("input", help="input video file")
    parser.add_argument("output", help="output video file (e.g. out.mp4)")
    parser.add_argument("--preset", choices=PRESETS.keys(), default="normal",
                        help="which kind of fix to apply")
    parser.add_argument("--shorts", action="store_true",
                        help="resize/crop to vertical 1080x1920")
    parser.add_argument("--look", choices=LOOKS.keys(), default="other",
                        help="what is in the video: food, people or other")
    parser.add_argument("--no-loudness", action="store_true",
                        help="keep the original audio volume")
    parser.add_argument("--skin", choices=SKIN.keys(), default="off",
                        help="make skin tones brighter")
    parser.add_argument("--auto", action="store_true",
                        help="auto lighting: measure the video and fix too dark / too bright")
    args = parser.parse_args()

    try:
        enhance(args.input, args.output, args.preset, args.shorts,
                lambda percent: print("\r%3d%%" % percent, end=""),
                args.look, not args.no_loudness, args.skin, args.auto)
    except RuntimeError as error:
        print("\nError:", error)
        sys.exit(1)
    print("\nDone! Saved to", args.output)


if __name__ == "__main__":
    main()
