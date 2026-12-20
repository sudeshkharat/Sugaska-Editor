"""
Sugaska Editor - simple web page.

Only on this computer (no password needed):
    python app.py

Shared with family (see README): put a password in password.txt, then
    python app.py
"""

import hmac
import os
import secrets
import shutil
import threading
import time
import uuid

from flask import Flask, abort, jsonify, redirect, request, send_from_directory, session

from ai_enhance import ai_enhance
from enhance import LOOKS, PRESETS, SKIN, enhance
from photo_enhance import enhance_photo
from stabilize import STRENGTHS, stabilize

app = Flask(__name__)
app.secret_key = os.environ.get("SUGASKA_SECRET") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024      # biggest upload: 500 MB
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

FOLDER = "work"
PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
KEEP_SECONDS = 2 * 60 * 60        # finished files are deleted after 2 hours


def read_password():
    """The password comes from the SUGASKA_PASSWORD setting or the file password.txt."""
    password = os.environ.get("SUGASKA_PASSWORD", "")
    if not password and os.path.exists("password.txt"):
        with open("password.txt") as password_file:
            password = password_file.readline().strip()
    return password


PASSWORD = read_password()

# job id -> {"status": "waiting" / "working" / "done" / "error", "percent": 0-100,
#            "message": text, "kind": "video" / "photo", "owner": person id,
#            "input": file name, "output": file name, "finished": time}
jobs = {}
tasks = {}              # job id -> what to run
line = []               # job ids in order. The first one is being worked on.
line_changed = threading.Condition()


# ---------- the worker: one job at a time, so the GPU is never overloaded ----------

def process(job_id, kind, input_path, output_path, options):
    job = jobs[job_id]

    def on_progress(message, percent):
        job["message"] = message
        job["percent"] = round(percent, 1)

    steady_path = input_path + ".steady.mp4"
    try:
        report = on_progress
        # Stabilizing (videos only) takes the first 30% of the progress bar
        if kind == "video" and options["stabilize"] != "off":
            stabilize(input_path, steady_path, options["stabilize"],
                      lambda message, percent: on_progress(message, percent * 0.3))
            input_path = steady_path
            report = lambda message, percent: on_progress(message, 30 + percent * 0.7)

        if kind == "photo":
            enhance_photo(input_path, output_path, options["preset"], options["look"],
                          options["faces"], options["ai"], report, options["skin"], options["auto"])
        elif options["ai"]:
            ai_enhance(input_path, output_path, options["preset"], options["faces"],
                       report, options["look"], options["loudness"], options["skin"], options["auto"])
        else:
            report("Fixing lighting and quality", 0)
            enhance(input_path, output_path, options["preset"], options["shorts"],
                    lambda percent: report("Fixing lighting and quality", percent),
                    options["look"], options["loudness"], options["skin"], options["auto"])
        job["status"] = "done"
        job["percent"] = 100
        job["message"] = "Finished"
    except Exception as error:
        job["status"] = "error"
        job["message"] = str(error)
    if os.path.exists(steady_path):
        os.remove(steady_path)
    job["finished"] = time.time()


def worker():
    while True:
        with line_changed:
            while not line:
                line_changed.wait()
            job_id = line[0]
        jobs[job_id]["status"] = "working"
        process(job_id, *tasks.pop(job_id))
        with line_changed:
            line.remove(job_id)


def clean_old_jobs(max_age=KEEP_SECONDS):
    """Delete finished jobs (and their files) that are older than max_age seconds."""
    now = time.time()
    for job_id in list(jobs):
        job = jobs.get(job_id)
        if job and job["status"] in ("done", "error") and now - job.get("finished", now) > max_age:
            for name in (job["input"], job["output"]):
                path = os.path.join(FOLDER, name)
                if os.path.exists(path):
                    os.remove(path)
            jobs.pop(job_id, None)


def cleaner():
    """Every 10 minutes remove old finished jobs."""
    while True:
        time.sleep(600)
        clean_old_jobs()


# ---------- login ----------

failures = {}           # ip address -> (wrong tries, time of first one)


@app.before_request
def check_login():
    if "uid" not in session:
        session["uid"] = secrets.token_hex(8)       # every browser gets its own id
    if not PASSWORD or request.endpoint in ("login", "static"):
        return
    if not session.get("ok"):
        if request.path == "/":
            return redirect("/login")
        return jsonify(status="error", percent=0, message="Please log in again (reload the page)."), 401


@app.route("/login", methods=["GET", "POST"])
def login():
    if not PASSWORD:
        return redirect("/")
    if request.method == "GET":
        return send_from_directory("static", "login.html")

    ip = request.remote_addr
    count, since = failures.get(ip, (0, time.time()))
    if time.time() - since > 600:
        count, since = 0, time.time()
    if count >= 8:
        return "Too many wrong tries. Please wait 10 minutes.", 429

    if hmac.compare_digest(request.form.get("password", "").encode(), PASSWORD.encode()):
        failures.pop(ip, None)
        session["ok"] = True
        return redirect("/")
    failures[ip] = (count + 1, since)
    time.sleep(1)                                   # makes guessing slow
    return redirect("/login?wrong=1")


# ---------- pages ----------

def my_job(job_id):
    """The job, but only if it belongs to this browser."""
    job = jobs.get(job_id)
    if not job or job["owner"] != session["uid"]:
        abort(404)
    return job


@app.route("/")
def home():
    return send_from_directory("static", "index.html")


@app.route("/start", methods=["POST"])
def start():
    for other in jobs.values():
        if other["owner"] == session["uid"] and other["status"] in ("waiting", "working"):
            return jsonify(error="You already have one in progress. Please wait for it to finish."), 429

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
    steady = request.form.get("stabilize", "off")
    if steady not in STRENGTHS:
        steady = "off"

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
        "stabilize": steady,
        "auto": "auto" in request.form,
        "ai": "ai" in request.form,
        "faces": "faces" in request.form,
        "shorts": "shorts" in request.form,
        "loudness": "loudness" in request.form,
    }
    jobs[job_id] = {"status": "waiting", "percent": 0, "message": "Waiting...", "kind": kind,
                    "owner": session["uid"], "input": input_name, "output": output_name}
    tasks[job_id] = (kind, os.path.join(FOLDER, input_name), os.path.join(FOLDER, output_name), options)
    with line_changed:
        line.append(job_id)
        line_changed.notify()
    return jsonify(id=job_id)


@app.route("/status/<job_id>")
def status(job_id):
    job = my_job(job_id)
    answer = {"status": job["status"], "percent": job["percent"],
              "message": job["message"], "kind": job["kind"]}
    if job["status"] == "waiting" and job_id in line:
        ahead = line.index(job_id)
        answer["message"] = "Waiting in line: %d ahead of you" % ahead
    return jsonify(answer)


@app.route("/original/<job_id>")
def original(job_id):
    """The file the user uploaded, for the before/after view."""
    return send_from_directory(FOLDER, my_job(job_id)["input"])


@app.route("/result/<job_id>")
def result(job_id):
    """The finished file, for the preview."""
    job = my_job(job_id)
    if job["status"] != "done":
        abort(404)
    return send_from_directory(FOLDER, job["output"])


@app.route("/download/<job_id>")
def download(job_id):
    job = my_job(job_id)
    if job["status"] != "done":
        abort(404)
    return send_from_directory(FOLDER, job["output"], as_attachment=True,
                               download_name="sugaska_enhanced" + os.path.splitext(job["output"])[1])


@app.errorhandler(413)
def too_big(error):
    return jsonify(error="That file is too big (the limit is 500 MB)."), 413


# ---------- start ----------

def main():
    # start fresh: remove files left over from the last time
    shutil.rmtree(FOLDER, ignore_errors=True)
    os.makedirs(FOLDER)
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=cleaner, daemon=True).start()

    if not PASSWORD:
        print("No password set: the app is only open on THIS computer.")
        print("Open http://localhost:5000")
        app.run(host="127.0.0.1", port=5000)
        return

    print("Password is ON: other computers on your private network can open it.")
    print("Open http://localhost:5000 here, or http://<laptop name or Tailscale address>:5000 from other devices.")
    try:
        from waitress import serve
    except ImportError:
        print("(waitress is not installed, using the simple test server)")
        app.run(host="0.0.0.0", port=5000)
        return
    serve(app, host="0.0.0.0", port=5000, threads=8)


if __name__ == "__main__":
    main()
