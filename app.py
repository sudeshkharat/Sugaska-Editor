"""
Sugaska Editor - simple web page.

Run:   python app.py
Open:  http://localhost:5000
"""

import os
import threading
import uuid

from flask import Flask, jsonify, request, send_from_directory

from ai_enhance import ai_enhance
from enhance import LOOKS, PRESETS, SKIN, enhance
from photo_enhance import enhance_photo

app = Flask(__name__)
FOLDER = "work"
os.makedirs(FOLDER, exist_ok=True)

PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

# job id -> {"status": "working" / "done" / "error", "percent": 0-100,
#            "message": text, "kind": "video" / "photo"}
jobs = {}
# job id -> (input file name, output file name)
files = {}


def process(job_id, kind, input_path, output_path, options):
    job = jobs[job_id]

    def on_progress(message, percent):
        job["message"] = message
        job["percent"] = round(percent, 1)

    try:
        if kind == "photo":
            enhance_photo(input_path, output_path, options["preset"], options["look"],
                          options["faces"], options["ai"], on_progress, options["skin"], options["auto"])
        elif options["ai"]:
            ai_enhance(input_path, output_path, options["preset"], options["faces"],
                       on_progress, options["look"], options["loudness"], options["skin"], options["auto"])
        else:
            on_progress("Fixing lighting and quality", 0)
            enhance(input_path, output_path, options["preset"], options["shorts"],
                    lambda percent: on_progress("Fixing lighting and quality", percent),
                    options["look"], options["loudness"], options["skin"], options["auto"])
        job["status"] = "done"
        job["percent"] = 100
        job["message"] = "Finished"
    except Exception as error:
        job["status"] = "error"
        job["message"] = str(error)


@app.route("/")
def home():
    return send_from_directory("static", "index.html")


@app.route("/start", methods=["POST"])
def start():
    kind = "photo" if request.form.get("mode") == "photo" else "video"
    upload = request.files["video"]

    preset = request.form.get("preset", "none")
    if preset not in PRESETS:
        preset = "none"
    look = request.form.get("look", "other")
    if look not in LOOKS:
        look = "other"

    skin = request.form.get("skin", "off")
    if skin not in SKIN:
        skin = "off"

    # keep the file type of a photo; videos are always saved as .mp4
    if kind == "photo":
        ext = os.path.splitext(upload.filename)[1].lower()
        if ext not in PHOTO_TYPES:
            ext = ".jpg"
        output_ext = ".jpg"
    else:
        ext = ".mp4"
        output_ext = ".mp4"

    job_id = uuid.uuid4().hex
    input_name = job_id + "_in" + ext
    output_name = job_id + "_out" + output_ext
    upload.save(os.path.join(FOLDER, input_name))

    options = {
        "preset": preset,
        "look": look,
        "skin": skin,
        "auto": "auto" in request.form,
        "ai": "ai" in request.form,
        "faces": "faces" in request.form,
        "shorts": "shorts" in request.form,
        "loudness": "loudness" in request.form,
    }
    jobs[job_id] = {"status": "working", "percent": 0, "message": "Starting...", "kind": kind}
    files[job_id] = (input_name, output_name)

    thread = threading.Thread(target=process, args=(
        job_id, kind, os.path.join(FOLDER, input_name), os.path.join(FOLDER, output_name), options))
    thread.start()
    return jsonify(id=job_id)


@app.route("/status/<job_id>")
def status(job_id):
    return jsonify(jobs.get(job_id, {"status": "error", "percent": 0, "message": "Unknown job"}))


@app.route("/original/<job_id>")
def original(job_id):
    """The file the user uploaded, for the before/after view."""
    if job_id not in files:
        return "Unknown job", 404
    return send_from_directory(FOLDER, files[job_id][0])


@app.route("/result/<job_id>")
def result(job_id):
    """The finished file, for the preview."""
    if jobs.get(job_id, {}).get("status") != "done":
        return "Not ready", 404
    return send_from_directory(FOLDER, files[job_id][1])


@app.route("/download/<job_id>")
def download(job_id):
    if jobs.get(job_id, {}).get("status") != "done":
        return "Not ready", 404
    name = files[job_id][1]
    return send_from_directory(FOLDER, name, as_attachment=True,
                               download_name="sugaska_enhanced" + os.path.splitext(name)[1])


if __name__ == "__main__":
    app.run(port=5000)
