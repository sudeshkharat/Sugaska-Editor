"""
Make shaky videos steady (uses ffmpeg's vidstab, two passes):
  1. measure how the camera moved
  2. move every frame the opposite way, and zoom in a little so there are no black edges

Usage:
    python stabilize.py shaky.mp4 steady.mp4 --strength normal
"""

import argparse
import os
import shutil
import sys
import tempfile

from enhance import get_duration, run_ffmpeg

# strength -> (how shaky the video is expected to be 1-10, how many frames are smoothed together)
STRENGTHS = {
    "light": (4, 10),
    "normal": (6, 20),
    "strong": (8, 35),
}


def stabilize(input_path, output_path, strength="normal", on_progress=None):
    """on_progress(message, percent) is called while it works. Raises RuntimeError on failure."""
    shakiness, smoothing = STRENGTHS[strength]
    duration = get_duration(input_path)
    input_path = os.path.abspath(input_path)
    output_path = os.path.abspath(output_path)

    def report(message, start, end):
        def inner(percent):
            if on_progress:
                on_progress(message, start + (end - start) * percent / 100)
        inner(0)
        return inner

    # ffmpeg runs inside a temporary folder so the measurement file has a simple name
    work = tempfile.mkdtemp()
    try:
        run_ffmpeg(["ffmpeg", "-y", "-i", input_path,
                    "-vf", "vidstabdetect=shakiness=%d:accuracy=15:result=moves.trf" % shakiness,
                    "-f", "null", "-"],
                   duration, report("Stabilizing: measuring the shake", 0, 45), cwd=work)

        run_ffmpeg(["ffmpeg", "-y", "-i", input_path,
                    "-vf", "vidstabtransform=input=moves.trf:smoothing=%d:optzoom=1:zoom=0,unsharp=5:5:0.5" % smoothing,
                    "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", output_path],
                   duration, report("Stabilizing: steadying the video", 45, 100), cwd=work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Stabilize a shaky video")
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--strength", choices=STRENGTHS.keys(), default="normal")
    args = parser.parse_args()
    try:
        stabilize(args.input, args.output, args.strength,
                  lambda message, percent: print("%3d%%  %s" % (percent, message)))
    except RuntimeError as error:
        print("Error:", error)
        sys.exit(1)
    print("Done! Saved to", args.output)


if __name__ == "__main__":
    main()
