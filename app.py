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
from enhance import PRESETS, enhance

app = Flask(__name__)
FOLDER = "work"
os.makedirs(FOLDER, exist_ok=True)

# job id -> {"status": "working" / "done" / "error", "percent": 0-100, "message": text}
jobs = {}


def process(job_id, input_path, output_path, preset, shorts, use_ai, faces):
    job = jobs[job_id]

    def on_progress(message, percent):
        job["message"] = message
        job["percent"] = round(percent, 1)

    try:
        if use_ai:
            ai_enhance(input_path, output_path, preset, faces, on_progress)
        else:
            on_progress("Fixing lighting and quality", 0)
            enhance(input_path, output_path, preset, shorts,
                    lambda percent: on_progress("Fixing lighting and quality", percent))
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
    video = request.files["video"]
    preset = request.form.get("preset", "normal")
    if preset not in PRESETS:
        preset = "normal"

    job_id = uuid.uuid4().hex
    input_path = os.path.join(FOLDER, job_id + "_in.mp4")
    output_path = os.path.join(FOLDER, job_id + "_out.mp4")
    video.save(input_path)

    jobs[job_id] = {"status": "working", "percent": 0, "message": "Starting..."}
    # AI mode always makes vertical 1080x1920, so "shorts" only matters without AI
    thread = threading.Thread(target=process, args=(
        job_id, input_path, output_path, preset,
        "shorts" in request.form, "ai" in request.form,
        "faces" in request.form))
    thread.start()
    return jsonify(id=job_id)


@app.route("/status/<job_id>")
def status(job_id):
    return jsonify(jobs.get(job_id, {"status": "error", "percent": 0, "message": "Unknown job"}))


@app.route("/result/<job_id>")
def result(job_id):
    """The finished video, for the preview player."""
    if jobs.get(job_id, {}).get("status") != "done":
        return "Not ready", 404
    return send_from_directory(FOLDER, job_id + "_out.mp4")


@app.route("/download/<job_id>")
def download(job_id):
    if jobs.get(job_id, {}).get("status") != "done":
        return "Not ready", 404
    return send_from_directory(FOLDER, job_id + "_out.mp4", as_attachment=True,
                               download_name="sugaska_enhanced.mp4")


if __name__ == "__main__":
    app.run(port=5000)
