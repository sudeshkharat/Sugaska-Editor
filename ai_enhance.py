"""
AI enhancement (Remini-style) for Sugaska Editor.

Steps:
  1. Cut the video into frames (small size, lighting fixed with ffmpeg)
  2. Make every frame sharper/bigger with Real-ESRGAN (uses the GPU)
  3. (optional) Fix blurry faces with GFPGAN
  4. Join the frames back into a video and add the original audio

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
import time

from enhance import LOOKS, PRESETS, SKIN, audio_args, auto_exposure, get_duration, look_filters, run_ffmpeg

# Where the Real-ESRGAN program lives (see README for download steps)
REALESRGAN = os.path.join("tools", "realesrgan", "realesrgan-ncnn-vulkan")
if sys.platform.startswith("win"):
    REALESRGAN += ".exe"

# Which Real-ESRGAN model to use: (model name, scale). Change a line here to try another model.
# Video uses a fast model (a video has hundreds of frames). Photos use the
# slower model made for real photos.
MODELS = {
    "video": {
        "food": ("realesr-animevideov3", 2),
        "people": ("realesr-animevideov3", 2),
        "other": ("realesr-animevideov3", 2),
    },
    "photo": {
        "food": ("realesrgan-x4plus", 4),
        "people": ("realesrgan-x4plus", 4),
        "other": ("realesrgan-x4plus", 4),
    },
}

# Frames are made 540x960, then the AI makes them 2x bigger = 1080x1920
SMALL_SIZE = "scale=540:960:force_original_aspect_ratio=increase,crop=540:960"


def get_fps(video):
    """Ask ffprobe for the frame rate, e.g. '30/1'."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", video],
        capture_output=True, text=True)
    return result.stdout.strip() or "30"


def make_stage(on_progress, message, start, end):
    """
    Returns a function report(percent). It tells on_progress(message, overall)
    where overall is somewhere between start and end (the stage's share of the job).
    """
    def report(percent):
        if on_progress:
            on_progress(message, start + (end - start) * percent / 100)
    report(0)
    return report


def run_realesrgan(frames, better, log_path, report, model="realesr-animevideov3", scale=2):
    """Run Real-ESRGAN and report progress by counting the finished frames."""
    total = len([f for f in os.listdir(frames) if f.endswith(".jpg")])
    command = [REALESRGAN, "-i", frames, "-o", better,
               "-n", model, "-s", str(scale), "-f", "jpg"]
    print("Running:", " ".join(command))
    with open(log_path, "w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        while process.poll() is None:
            done = len([f for f in os.listdir(better) if f.endswith(".jpg")])
            report(done / max(total, 1) * 100)
            time.sleep(1)
    if process.returncode != 0:
        with open(log_path) as log:
            details = log.read()[-300:]
        raise RuntimeError("Real-ESRGAN failed. Check your graphics driver. " + details)
    report(100)


def ai_enhance(input_path, output_path, preset="normal", faces=False, on_progress=None,
               look="other", loudness=True, skin="off", auto=False):
    """on_progress(message, percent) is called while it works."""
    if not os.path.exists(REALESRGAN):
        raise RuntimeError("Real-ESRGAN not found at " + REALESRGAN +
                           ". Follow the steps in README.md first.")

    # Share of the whole job for each step (in percent)
    if faces:
        steps = [(0, 8), (8, 50), (50, 92), (92, 100)]
    else:
        steps = [(0, 8), (8, 92), (92, 92), (92, 100)]
    total_steps = 4 if faces else 3

    work = tempfile.mkdtemp()
    frames = os.path.join(work, "frames")
    better = os.path.join(work, "better")
    face_fixed = os.path.join(work, "faces")
    for folder in (frames, better, face_fixed):
        os.makedirs(folder)

    try:
        duration = get_duration(input_path)
        extra = auto_exposure(input_path) if auto else []

        # 1. video -> small frames, with the lighting preset applied
        report = make_stage(on_progress, "Step 1 of %d: cutting video into frames" % total_steps, *steps[0])
        small_filters = ",".join([SMALL_SIZE] + PRESETS[preset] + extra + look_filters(look, skin))
        run_ffmpeg(["ffmpeg", "-y", "-i", input_path, "-vf", small_filters,
                    "-qscale:v", "2", os.path.join(frames, "%06d.jpg")], duration, report)

        # 2. AI makes each frame 2x bigger and cleaner
        report = make_stage(on_progress, "Step 2 of %d: AI quality boost (slowest part)" % total_steps, *steps[1])
        model, scale = MODELS["video"][look]
        run_realesrgan(frames, better, os.path.join(work, "realesrgan.log"), report, model, scale)

        # 3. optional: make blurry faces clear with GFPGAN
        final_frames = better
        if faces:
            from face_restore import restore_faces
            report = make_stage(on_progress, "Step 3 of 4: restoring faces", *steps[2])
            restore_faces(better, face_fixed, report)
            final_frames = face_fixed

        # 4. frames -> video, take the audio from the original (if it has any)
        report = make_stage(on_progress, "Step %d of %d: building the final video" % (total_steps, total_steps), *steps[3])
        run_ffmpeg(["ffmpeg", "-y", "-framerate", get_fps(input_path),
                    "-i", os.path.join(final_frames, "%06d.jpg"),
                    "-i", input_path,
                    "-map", "0:v", "-map", "1:a?",
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-shortest"] + audio_args(loudness) + [output_path],
                   duration, report)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="AI enhance a video")
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--preset", choices=PRESETS.keys(), default="normal")
    parser.add_argument("--faces", action="store_true",
                        help="also restore faces with GFPGAN (slower)")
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
        ai_enhance(args.input, args.output, args.preset, args.faces,
                   lambda message, percent: print("%3d%%  %s" % (percent, message)),
                   args.look, not args.no_loudness, args.skin, args.auto)
    except RuntimeError as error:
        print("Error:", error)
        sys.exit(1)
    print("Done! Saved to", args.output)


if __name__ == "__main__":
    main()
