// Page elements
var form = document.getElementById("form");
var fileInput = document.getElementById("video");
var fileName = document.getElementById("fileName");
var aiBox = document.getElementById("ai");
var facesBox = document.getElementById("faces");
var goButton = document.getElementById("go");

var progressBox = document.getElementById("progressBox");
var resultBox = document.getElementById("resultBox");
var errorBox = document.getElementById("errorBox");
var message = document.getElementById("message");
var fill = document.getElementById("fill");
var percentText = document.getElementById("percent");
var timeText = document.getElementById("time");

var startTime = 0;

// Show the chosen file name
fileInput.onchange = function () {
  if (fileInput.files.length > 0) {
    fileName.textContent = fileInput.files[0].name;
  }
};

// Face restore needs the AI boost
facesBox.onchange = function () {
  if (facesBox.checked) { aiBox.checked = true; }
};
aiBox.onchange = function () {
  if (!aiBox.checked) { facesBox.checked = false; }
};

function showProgress(text, percent) {
  message.textContent = text;
  fill.style.width = percent + "%";
  percentText.textContent = Math.round(percent) + "%";
}

function formatTime(seconds) {
  var minutes = Math.floor(seconds / 60);
  var rest = Math.floor(seconds % 60);
  return minutes + ":" + (rest < 10 ? "0" : "") + rest;
}

function showError(text) {
  progressBox.hidden = true;
  errorBox.hidden = false;
  document.getElementById("errorText").textContent = text;
}

function reset() {
  progressBox.hidden = true;
  resultBox.hidden = true;
  errorBox.hidden = true;
  form.hidden = false;
  goButton.disabled = false;
}

document.getElementById("again").onclick = reset;
document.getElementById("retry").onclick = reset;

// When the user clicks Enhance: upload the video, then wait for the result
form.onsubmit = function (event) {
  event.preventDefault();
  goButton.disabled = true;
  form.hidden = true;
  progressBox.hidden = false;
  timeText.textContent = "";
  showProgress("Uploading video...", 0);

  var request = new XMLHttpRequest();
  request.open("POST", "/start");

  request.upload.onprogress = function (e) {
    if (e.lengthComputable) {
      showProgress("Uploading video...", e.loaded / e.total * 100);
    }
  };

  request.onload = function () {
    if (request.status !== 200) {
      showError("Upload failed. Please try again.");
      return;
    }
    startTime = Date.now();
    checkJob(JSON.parse(request.responseText).id);
  };

  request.onerror = function () {
    showError("Could not reach the app. Is it still running?");
  };

  request.send(new FormData(form));
};

// Ask the app every second how far the job is
function checkJob(id) {
  fetch("/status/" + id)
    .then(function (response) { return response.json(); })
    .then(function (job) {
      if (job.status === "working") {
        showProgress(job.message, job.percent);
        var elapsed = (Date.now() - startTime) / 1000;
        var text = "Time: " + formatTime(elapsed);
        if (job.percent > 3) {
          var left = elapsed / job.percent * (100 - job.percent);
          text += "  |  about " + formatTime(left) + " left";
        }
        timeText.textContent = text;
        setTimeout(function () { checkJob(id); }, 1000);
      } else if (job.status === "done") {
        progressBox.hidden = true;
        resultBox.hidden = false;
        document.getElementById("player").src = "/result/" + id;
        document.getElementById("downloadLink").href = "/download/" + id;
      } else {
        showError(job.message);
      }
    })
    .catch(function () {
      showError("Lost connection to the app. Is it still running?");
    });
}
