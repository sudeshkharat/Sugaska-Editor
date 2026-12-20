# Sugaska Editor

Fix lighting and quality of videos for YouTube Shorts (like Remini, but for video).

## Quick start (every time you want to use it)

Open PowerShell and run these one by one:

    cd E:\SUGASKA\Sugaska-Editor\Sugaska-Editor
    .\venv\Scripts\Activate.ps1
    python app.py

Then open http://localhost:5000 in your browser. Stop the app with `Ctrl+C`.

- The prompt must start with `(venv)` after the second line. If it says something
  else (like `(tfbase)`), run `deactivate` and then the second line again.
- If it says "running scripts is disabled", run this once:
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- If you get "WinError 2", ffmpeg is not found in this window. Run this, then
  `python app.py` again (use your own ffmpeg folder):
  `$env:Path += ";C:\ffmpeg\ffmpeg-2026-12-17-git-56e11dfd4e-essentials_build\bin"`
- To get the newest version of the app first: `git pull`

### First time only

    py -m venv venv
    .\venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

(this also installs `waitress`, the server used when sharing)

(then follow the setup steps below for ffmpeg and Real-ESRGAN)

## Share it with family in another city (private, with Tailscale)

Tailscale is a free app that makes a private network between your laptop and
the devices you invite. Nobody else on the internet can reach your laptop.
Family only opens the app in a browser, and your laptop's GPU does the work.

**One time, on your laptop**
1. Make a file called `password.txt` in the project folder with a password on one
   line (long and hard to guess). It is never uploaded to GitHub. Tell your
   family the password by phone, not in a public chat. To change it, edit the
   file and restart the app.
2. Install Tailscale from https://tailscale.com/download and sign in.
3. In Windows: Settings > System > Power > set sleep to **Never** while plugged in.
   Keep the charger connected and the vents clear.

**For each family member**
1. They install Tailscale on their phone or computer and sign in (any account).
2. On your laptop's Tailscale admin page (https://login.tailscale.com/admin/machines)
   click the three dots next to your laptop > **Share** and send them the link.
   They accept it. They only see this one laptop, not your other devices.
3. They open `http://<your laptop name>:5000` in a browser (the name is shown in
   Tailscale) and type the password.

**Every time you want it available:** start the app (see Quick start). The first
time, Windows may ask to allow Python through the firewall: choose Private networks.

I wrote these Tailscale steps from how it is documented. I have not tried them.

**How the app keeps it safe**
- Without `password.txt` the app only listens on your own computer.
- With a password, each person only sees their own uploads and results.
- One job runs at a time, others wait in line (so the 4 GB graphics card is not overloaded).
- Each person can have one job at a time. Uploads are limited to 500 MB.
- Finished files are deleted after 2 hours, and everything is cleared when the app starts.
- 8 wrong passwords from one place means a 10 minute wait.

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

Then open http://localhost:5000 in your browser. Choose **Video** or **Photo**,
pick what is in it, and click Enhance. When it finishes you see before/after:
videos play side by side, photos can be switched or shown side by side. For a
photo you can also add your Remini result to compare it with ours (it stays on
your computer).

**What is in it?**
- **Food**: richer, warmer colours and brighter shadows.
- **People**: gentle colours that keep skin natural. The AI boost and face
  restore are switched on for you.
- **Other**: no colour change.

**Auto lighting** measures the video or photo and makes it a little brighter or
darker so the average brightness is about right. A clip that is already fine is
left alone. It never pushes very hard (that would add noise).

**Steady shaky video** (videos only: Off / Light / Normal / Strong) measures how the
camera moved and cancels it. It zooms in a little so there are no black edges,
and more for Strong. It runs first, so the other fixes work on the steady video.
Pans and walking shots are smoothed, not removed.

**Skin brightness** (Off / Slight / More) lifts skin tones. It works on the whole
picture, not only faces. The Food look leaves skin colours alone on purpose.

**Even out the sound** (videos) makes the volume match YouTube (-14 LUFS).

Command line:

    python enhance.py in.mp4 out.mp4 --look food --shorts          # fast, no AI
    python ai_enhance.py in.mp4 out.mp4 --look food                # AI boost, slow
    python ai_enhance.py in.mp4 out.mp4 --look people --faces      # AI + faces
    python photo_enhance.py photo.jpg better.jpg --look people --faces
    python stabilize.py shaky.mp4 steady.mp4 --strength normal

Extra fixes (`--preset`): `none`, `normal`, `dark`, `bright`, `sharp`.
Add `--no-loudness` to keep the original volume, `--auto` for auto lighting,
`--skin slight` (or `more`) for brighter skin.

## Which AI model is used

See the `MODELS` table at the top of `ai_enhance.py`. Videos use
`realesr-animevideov3` (fast). Photos use `realesrgan-x4plus` (made for real
photos). Change a line there to try another model from `tools/realesrgan/models`.

## Your logo

Save the Sugaska logo as `static/logo.png` (inside the project folder). It shows
at the top of the web page. If the file is missing, only the name is shown.

## Notes

- Photos: the longest side is made at most 1024 first, then the AI makes it 4x bigger (up to 4096).
- The AI boost cuts the video into 540x960 frames, makes each one 2x bigger
  with Real-ESRGAN, and joins them back. Output is always 1080x1920.
- It is slow: a 30 second video has about 900 frames, so expect many minutes.
  Try a short clip first.
