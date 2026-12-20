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

# job id -> "working" / "done" / "error: ..."
jobs = {}

PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Sugaska Editor</title>
  <style>
    body { font-family: Arial; max-width: 480px; margin: 40px auto; }
    label, button { display: block; margin: 14px 0; }
    button { padding: 10px 20px; font-size: 16px; }
  </style>
</head>
<body>
  <h2>Sugaska Editor</h2>
  <p>Fix lighting and quality of your Shorts video.</p>

  <form id="form">
    <label>Video: <input type="file" name="video" accept="video/*" required></label>
    <label>Fix type:
      <select name="preset">
        <option value="normal">Normal</option>
        <option value="dark">Dark video</option>
        <option value="bright">Too bright</option>
        <option value="sharp">Blurry</option>
      </select>
    </label>
    <label><input type="checkbox" name="shorts" checked> Make vertical for Shorts (1080x1920)</label>
    <label><input type="checkbox" name="ai"> AI quality boost (slow, needs GPU setup)</label>
    <label><input type="checkbox" name="faces"> Restore faces (needs AI boost, slower)</label>
    <button type="submit">Enhance</button>
  </form>

  <p id="status"></p>

  <script>
    var form = document.getElementById("form");
    var status = document.getElementById("status");

    form.onsubmit = function (event) {
      event.preventDefault();
      status.textContent = "Uploading...";
      fetch("/start", { method: "POST", body: new FormData(form) })
        .then(function (r) { return r.json(); })
        .then(function (data) { checkJob(data.id); });
    };

    function checkJob(id) {
      fetch("/status/" + id)
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data.status === "working") {
            status.textContent = "Working... please wait";
            setTimeout(function () { checkJob(id); }, 3000);
          } else if (data.status === "done") {
            status.innerHTML = '<a href="/download/' + id + '">Download your video</a>';
          } else {
            status.textContent = data.status;
          }
        });
    }
  </script>
</body>
</html>
"""


def process(job_id, input_path, output_path, preset, shorts, use_ai, faces):
    try:
        if use_ai:
            ai_enhance(input_path, output_path, preset, faces)
        elif not enhance(input_path, output_path, preset, shorts):
            raise RuntimeError("ffmpeg failed")
        jobs[job_id] = "done"
    except Exception as error:
        jobs[job_id] = "error: " + str(error)


@app.route("/")
def home():
    return PAGE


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

    jobs[job_id] = "working"
    # AI mode always makes vertical 1080x1920, so "shorts" only matters without AI
    thread = threading.Thread(target=process, args=(
        job_id, input_path, output_path, preset,
        "shorts" in request.form, "ai" in request.form,
        "faces" in request.form))
    thread.start()
    return jsonify(id=job_id)


@app.route("/status/<job_id>")
def status(job_id):
    return jsonify(status=jobs.get(job_id, "error: unknown job"))


@app.route("/download/<job_id>")
def download(job_id):
    if jobs.get(job_id) != "done":
        return "Not ready", 404
    return send_from_directory(FOLDER, job_id + "_out.mp4", as_attachment=True)


if __name__ == "__main__":
    app.run(port=5000)
