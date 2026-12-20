# Sugaska Editor

Fix lighting and quality of videos for YouTube Shorts (like Remini, but for video).

## Setup (Windows laptop with RTX 3050)

1. Install Python from python.org (tick "Add Python to PATH").
2. Install ffmpeg: open a terminal and run `winget install ffmpeg`, then restart the terminal.
3. Install Flask: `pip install -r requirements.txt`
4. For the AI boost, download **realesrgan-ncnn-vulkan** (Windows zip) from
   https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/releases
   and unzip it so that this file exists:
   `tools/realesrgan/realesrgan-ncnn-vulkan.exe`
   (the `models` folder must sit next to the .exe).

## Face restoration (optional, GFPGAN)

Makes blurry faces clear. It runs after the AI boost, so it is slower still.

1. Install PyTorch with CUDA from https://pytorch.org (pick Windows, Pip, CUDA).
2. `pip install -r requirements-faces.txt`
3. Run with `--faces` (command line) or tick "Restore faces" (web page).

The first run downloads the GFPGAN model (about 350 MB) by itself.

Known problems (not tested by me, these are common reports from other users):
- `pip install gfpgan` can fail while building `basicsr`
  (`KeyError: '__version__'`). Python 3.10 or 3.11 usually avoids this.
- After install you may see `No module named 'torchvision.transforms.functional_tensor'`.
  Open the file named in the error (`basicsr/data/degradations.py`) and change
  `functional_tensor` to `functional`.

## Use it

Web page (easiest):

    python app.py

Then open http://localhost:5000 in your browser.

Command line:

    python enhance.py in.mp4 out.mp4 --preset dark --shorts      # fast, no AI
    python ai_enhance.py in.mp4 out.mp4 --preset dark            # AI boost, slow
    python ai_enhance.py in.mp4 out.mp4 --preset dark --faces    # AI boost + faces, slowest

Presets: `normal`, `dark`, `bright`, `sharp`.

## Notes

- The AI boost cuts the video into 540x960 frames, makes each one 2x bigger
  with Real-ESRGAN, and joins them back. Output is always 1080x1920.
- It is slow: a 30 second video has about 900 frames, so expect many minutes.
  Try a short clip first.
