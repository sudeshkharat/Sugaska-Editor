"""
Photo enhancement (Remini-style) for Sugaska Editor.

Steps:
  1. Make the photo a sensible size and fix lighting (ffmpeg)
  2. Make it 4x bigger and clearer with Real-ESRGAN (uses the GPU)
  3. (optional) Fix blurry faces with GFPGAN
  4. Apply the colour look (food / people / other) and save as JPG

Usage:
    python photo_enhance.py photo.jpg better.jpg --look people --faces
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from ai_enhance import MODELS, REALESRGAN, make_stage
from enhance import LOOKS, PRESETS, SKIN, auto_exposure, look_filters, run_ffmpeg

# Big photos are made smaller first (longest side 1024) so the AI step is fast
# and fits in 4 GB of graphics memory. After the 4x boost it is up to 4096 pixels.
SMALL_FILTER = "scale=w='min(1024,iw)':h='min(1024,ih)':force_original_aspect_ratio=decrease"


def enhance_photo(input_path, output_path, preset="none", look="other",
                  faces=False, use_ai=True, on_progress=None, skin="off", auto=False):
    """on_progress(message, percent) is called while it works."""
    if use_ai and not os.path.exists(REALESRGAN):
        raise RuntimeError("Real-ESRGAN not found at " + REALESRGAN +
                           ". Follow the steps in README.md first.")

    extra = auto_exposure(input_path) if auto else []    # auto lighting fix (or nothing)
    work = tempfile.mkdtemp()
    try:
        # Without AI: just fix the lighting and colours, keep the size
        if not use_ai:
            report = make_stage(on_progress, "Fixing lighting and colours", 0, 100)
            filters = PRESETS[preset] + extra + look_filters(look, skin)
            command = ["ffmpeg", "-y", "-i", input_path]
            if filters:
                command += ["-vf", ",".join(filters)]
            run_ffmpeg(command + ["-qscale:v", "2", output_path])
            report(100)
            return

        total_steps = 4 if faces else 3

        # 1. smaller copy, lighting fixed
        make_stage(on_progress, "Step 1 of %d: preparing the photo" % total_steps, 0, 10)
        small = os.path.join(work, "small.png")
        filters = [SMALL_FILTER] + PRESETS[preset] + extra
        run_ffmpeg(["ffmpeg", "-y", "-i", input_path, "-vf", ",".join(filters), small])

        # 2. AI makes it bigger and clearer
        make_stage(on_progress, "Step 2 of %d: AI quality boost (can take a minute)" % total_steps, 10, 70)
        model, scale = MODELS["photo"][look]
        big = os.path.join(work, "big.png")
        log_path = os.path.join(work, "realesrgan.log")
        command = [REALESRGAN, "-i", small, "-o", big, "-n", model, "-s", str(scale)]
        print("Running:", " ".join(command))
        with open(log_path, "w") as log:
            code = subprocess.run(command, stdout=log, stderr=log).returncode
        if code != 0 or not os.path.exists(big):
            with open(log_path) as log:
                details = log.read()[-300:]
            raise RuntimeError("Real-ESRGAN failed. Check your graphics driver. " + details)

        # 3. optional: faces
        current = big
        if faces:
            make_stage(on_progress, "Step 3 of 4: restoring faces", 70, 92)
            from face_restore import restore_image
            fixed = os.path.join(work, "faces.png")
            restore_image(big, fixed)
            current = fixed

        # 4. colour look, save as high quality JPG
        make_stage(on_progress, "Step %d of %d: final colours" % (total_steps, total_steps), 92, 100)
        command = ["ffmpeg", "-y", "-i", current]
        colours = look_filters(look, skin)
        if colours:
            command += ["-vf", ",".join(colours)]
        run_ffmpeg(command + ["-qscale:v", "2", output_path])
        if on_progress:
            on_progress("Finished", 100)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Enhance a photo")
    parser.add_argument("input")
    parser.add_argument("output", help="output file, e.g. better.jpg")
    parser.add_argument("--preset", choices=PRESETS.keys(), default="none")
    parser.add_argument("--look", choices=LOOKS.keys(), default="other")
    parser.add_argument("--faces", action="store_true", help="restore faces (GFPGAN)")
    parser.add_argument("--no-ai", action="store_true", help="only fix lighting and colours")
    parser.add_argument("--skin", choices=SKIN.keys(), default="off", help="make skin tones brighter")
    parser.add_argument("--auto", action="store_true", help="auto lighting")
    args = parser.parse_args()
    try:
        enhance_photo(args.input, args.output, args.preset, args.look, args.faces,
                      not args.no_ai,
                      lambda message, percent: print("%3d%%  %s" % (percent, message)),
                      args.skin, args.auto)
    except RuntimeError as error:
        print("Error:", error)
        sys.exit(1)
    print("Done! Saved to", args.output)


if __name__ == "__main__":
    main()
