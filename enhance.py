"""
Sugaska Editor - simple video enhancer for YouTube Shorts.

It fixes lighting, colour and sharpness of a video using ffmpeg.

Usage:
    python enhance.py input.mp4 output.mp4
    python enhance.py input.mp4 output.mp4 --preset dark
    python enhance.py input.mp4 output.mp4 --preset dark --shorts
"""

import argparse
import subprocess
import sys

# Each preset is a list of ffmpeg filters (joined with commas later).
PRESETS = {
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

# Shorts are vertical: 1080 wide x 1920 tall
SHORTS_FILTER = (
    "scale=1080:1920:force_original_aspect_ratio=increase,"
    "crop=1080:1920"
)


def build_filters(preset, shorts):
    """Return the ffmpeg filter text for a preset."""
    filters = list(PRESETS[preset])
    if shorts:
        filters.insert(0, SHORTS_FILTER)
    return ",".join(filters)


def enhance(input_path, output_path, preset="normal", shorts=False):
    """Fix lighting/sharpness with ffmpeg. Returns True if it worked."""
    command = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-vf", build_filters(preset, shorts),
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "copy",          # keep the original audio
        output_path,
    ]
    print("Running:", " ".join(command))
    return subprocess.run(command).returncode == 0


def main():
    parser = argparse.ArgumentParser(description="Enhance a video for YouTube Shorts")
    parser.add_argument("input", help="input video file")
    parser.add_argument("output", help="output video file (e.g. out.mp4)")
    parser.add_argument("--preset", choices=PRESETS.keys(), default="normal",
                        help="which kind of fix to apply")
    parser.add_argument("--shorts", action="store_true",
                        help="resize/crop to vertical 1080x1920")
    args = parser.parse_args()

    if not enhance(args.input, args.output, args.preset, args.shorts):
        print("Something went wrong. Is ffmpeg installed?")
        sys.exit(1)
    print("Done! Saved to", args.output)


if __name__ == "__main__":
    main()
