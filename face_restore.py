"""
Face restoration with GFPGAN (makes blurry faces clear).

It is used by ai_enhance.py when you pick the face option.
Needs the extra packages from requirements-faces.txt.
"""

import os

MODEL_URL = "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth"


def restore_faces(frames_folder, output_folder):
    """Read every .jpg in frames_folder, fix the faces, save to output_folder."""
    # Imported here so the rest of the app works without torch installed
    import cv2
    import torch
    from gfpgan import GFPGANer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("Warning: no GPU found for PyTorch, face restore will be very slow.")

    restorer = GFPGANer(
        model_path=MODEL_URL,   # downloaded automatically the first time
        upscale=1,              # frames are already big, so don't resize
        arch="clean",
        channel_multiplier=2,
        bg_upsampler=None,
        device=device,
    )

    names = sorted(f for f in os.listdir(frames_folder) if f.endswith(".jpg"))
    for number, name in enumerate(names, start=1):
        frame = cv2.imread(os.path.join(frames_folder, name))
        # weight 0.5 = half original, half restored, so faces look natural
        _, _, fixed = restorer.enhance(
            frame, has_aligned=False, only_center_face=False,
            paste_back=True, weight=0.5)
        cv2.imwrite(os.path.join(output_folder, name), fixed)
        if number % 20 == 0:
            print("Faces: %d / %d frames" % (number, len(names)))
