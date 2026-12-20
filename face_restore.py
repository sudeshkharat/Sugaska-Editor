"""
Face restoration with GFPGAN (makes blurry faces clear).

It is used by ai_enhance.py when you pick the face option.
Needs the extra packages from requirements-faces.txt.
"""

import os

MODEL_URL = "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth"


def make_restorer():
    # Imported here so the rest of the app works without torch installed
    try:
        import torch
        from gfpgan import GFPGANer
    except ImportError as error:
        raise RuntimeError(
            "Face restore is not installed (" + str(error) + "). "
            "Untick 'Restore faces' to continue without it, or follow the "
            "'Face restoration' steps in README.md to install it.")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("Warning: no GPU found for PyTorch, face restore will be very slow.")

    return GFPGANer(
        model_path=MODEL_URL,   # downloaded automatically the first time
        upscale=1,              # the picture is already big, so don't resize
        arch="clean",
        channel_multiplier=2,
        bg_upsampler=None,
        device=device,
    )


def fix_one(restorer, path_in, path_out):
    import cv2
    picture = cv2.imread(path_in)
    # weight 0.5 = half original, half restored, so faces look natural
    _, _, fixed = restorer.enhance(
        picture, has_aligned=False, only_center_face=False,
        paste_back=True, weight=0.5)
    cv2.imwrite(path_out, fixed)


def restore_image(path_in, path_out):
    """Fix the faces in one picture."""
    fix_one(make_restorer(), path_in, path_out)


def restore_faces(frames_folder, output_folder, on_progress=None):
    """Read every picture in frames_folder, fix the faces, save to output_folder."""
    restorer = make_restorer()
    names = sorted(f for f in os.listdir(frames_folder) if f.endswith((".jpg", ".png")))
    for number, name in enumerate(names, start=1):
        fix_one(restorer, os.path.join(frames_folder, name), os.path.join(output_folder, name))
        if on_progress:
            on_progress(number / len(names) * 100)
