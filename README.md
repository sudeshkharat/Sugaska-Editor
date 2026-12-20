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

Use **Python 3.10 or 3.11** (3.12 and newer fail to install GFPGAN).

1. Install PyTorch with CUDA (version 2.5.1; newer versions cannot load GFPGAN's model files):

       pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu121

2. `pip install -r requirements-faces.txt`
3. One-line fix: open `basicsr/data/degradations.py` inside your Python
   `site-packages` folder and change `torchvision.transforms.functional_tensor`
   to `torchvision.transforms.functional`.
4. Run with `--faces` (command line) or tick "Restore faces" (web page).

The first run downloads the GFPGAN model (about 330 MB) by itself.

Tested on Linux (CPU) with Python 3.11 and the steps above: the model loads and
runs on frames. Not tested on Windows or with a real face video yet.

## Use it

Web page (easiest):

    python app.py

Then open http://localhost:5000 in your browser.

Command line:

    python enhance.py in.mp4 out.mp4 --preset dark --shorts      # fast, no AI
    python ai_enhance.py in.mp4 out.mp4 --preset dark            # AI boost, slow
    python ai_enhance.py in.mp4 out.mp4 --preset dark --faces    # AI boost + faces, slowest

Presets: `normal`, `dark`, `bright`, `sharp`.

## Your logo

Save the Sugaska logo as `static/logo.png` (inside the project folder). It shows
at the top of the web page. If the file is missing, only the name is shown.

## Notes

- The AI boost cuts the video into 540x960 frames, makes each one 2x bigger
  with Real-ESRGAN, and joins them back. Output is always 1080x1920.
- It is slow: a 30 second video has about 900 frames, so expect many minutes.
  Try a short clip first.
