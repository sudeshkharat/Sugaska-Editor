"""
AI enhancement (Remini-style) for Sugaska Editor.

Steps:
  1. Cut the video into frames (small size, lighting fixed with ffmpeg)
  2. Make every frame sharper/bigger with Real-ESRGAN (uses the GPU)
  3. Join the frames back into a video and add the original audio

Usage:
    python ai_enhance.py input.mp4 output.mp4 --preset dark
    python ai_enhance.py input.mp4 output.mp4 --preset dark --faces
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from enhance import PRESETS

# Where the Real-ESRGAN program lives (see README for download steps)
REALESRGAN = os.path.join("tools", "realesrgan", "realesrgan-ncnn-vulkan")
if sys.platform.startswith("win"):
    REALESRGAN += ".exe"

# Frames are made 540x960, then the AI makes them 2x bigger = 1080x1920
SMALL_SIZE = "scale=540:960:force_original_aspect_ratio=increase,crop=540:960"


def get_fps(video):
    """Ask ffprobe for the frame rate, e.g. '30/1'."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", video],
        capture_output=True, text=True)
    return result.stdout.strip() or "30"


def run(command):
    print("Running:", " ".join(command))
    if subprocess.run(command).returncode != 0:
        raise RuntimeError("Command failed: " + command[0])


def ai_enhance(input_path, output_path, preset="normal", faces=False):
    if not os.path.exists(REALESRGAN):
        raise RuntimeError("Real-ESRGAN not found at " + REALESRGAN +
                           ". Follow the steps in README.md first.")

    work = tempfile.mkdtemp()
    frames = os.path.join(work, "frames")
    better = os.path.join(work, "better")
    face_fixed = os.path.join(work, "faces")
    os.makedirs(frames)
    os.makedirs(better)
    os.makedirs(face_fixed)

    try:
        # 1. video -> small frames, with the lighting preset applied
        small_filters = SMALL_SIZE + "," + ",".join(PRESETS[preset])
        run(["ffmpeg", "-y", "-i", input_path, "-vf", small_filters,
             "-qscale:v", "2", os.path.join(frames, "%06d.jpg")])

        # 2. AI makes each frame 2x bigger and cleaner
        run([REALESRGAN, "-i", frames, "-o", better,
             "-n", "realesr-animevideov3", "-s", "2", "-f", "jpg"])

        # 2b. optional: make blurry faces clear with GFPGAN
        final_frames = better
        if faces:
            from face_restore import restore_faces
            restore_faces(better, face_fixed)
            final_frames = face_fixed

        # 3. frames -> video, take the audio from the original (if it has any)
        run(["ffmpeg", "-y", "-framerate", get_fps(input_path),
             "-i", os.path.join(final_frames, "%06d.jpg"),
             "-i", input_path,
             "-map", "0:v", "-map", "1:a?",
             "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-shortest", output_path])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="AI enhance a video")
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--preset", choices=PRESETS.keys(), default="normal")
    parser.add_argument("--faces", action="store_true",
                        help="also restore faces with GFPGAN (slower)")
    args = parser.parse_args()
    try:
        ai_enhance(args.input, args.output, args.preset, args.faces)
    except RuntimeError as error:
        print("Error:", error)
        sys.exit(1)
    print("Done! Saved to", args.output)


if __name__ == "__main__":
    main()
