// ---------- page elements ----------
var form = document.getElementById("form");
var modeInput = document.getElementById("mode");
var fileInput = document.getElementById("video");
var fileName = document.getElementById("fileName");
var fileHint = document.getElementById("fileHint");
var aiBox = document.getElementById("ai");
var aiHint = document.getElementById("aiHint");
var facesBox = document.getElementById("faces");
var lookSelect = document.getElementById("look");
var goButton = document.getElementById("go");

var progressBox = document.getElementById("progressBox");
var resultBox = document.getElementById("resultBox");
var errorBox = document.getElementById("errorBox");
var message = document.getElementById("message");
var fill = document.getElementById("fill");
var percentText = document.getElementById("percent");
var timeText = document.getElementById("time");

var startTime = 0;
var mode = "video";

// ---------- Video / Photo switch ----------
var modeButtons = document.querySelectorAll("#modeTabs button");
for (var i = 0; i < modeButtons.length; i++) {
  modeButtons[i].onclick = function () { setMode(this.getAttribute("data-mode")); };
}

function setMode(newMode) {
  mode = newMode;
  modeInput.value = mode;
  form.setAttribute("data-mode", mode);
  for (var i = 0; i < modeButtons.length; i++) {
    modeButtons[i].className = modeButtons[i].getAttribute("data-mode") === mode ? "active" : "";
  }
  fileInput.value = "";
  if (mode === "photo") {
    fileInput.accept = "image/*";
    fileName.textContent = "Click to choose a photo";
    fileHint.textContent = "JPG, PNG or WEBP";
    aiBox.checked = true;                      // the AI boost is the main point for photos
    aiHint.textContent = "makes the photo 4x bigger and clearer";
  } else {
    fileInput.accept = "video/*";
    fileName.textContent = "Click to choose a video";
    fileHint.textContent = "MP4, MOV and more";
    aiBox.checked = false;
    aiHint.textContent = "slow, always vertical 1080x1920";
  }
  applyLookDefaults();
}

// Show the chosen file name
fileInput.onchange = function () {
  if (fileInput.files.length > 0) {
    fileName.textContent = fileInput.files[0].name;
  }
};

// People: turn on the AI boost and face restore. Food: no face restore needed.
function applyLookDefaults() {
  if (lookSelect.value === "people") {
    aiBox.checked = true;
    facesBox.checked = true;
  } else {
    facesBox.checked = false;
  }
}
lookSelect.onchange = applyLookDefaults;

// Face restore needs the AI boost
facesBox.onchange = function () {
  if (facesBox.checked) { aiBox.checked = true; }
};
aiBox.onchange = function () {
  if (!aiBox.checked) { facesBox.checked = false; }
};

// ---------- progress ----------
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
  document.body.className = "";
  document.getElementById("vNew").pause();
  document.getElementById("vOrig").pause();
}

document.getElementById("again").onclick = reset;
document.getElementById("retry").onclick = reset;

// ---------- upload and wait ----------
form.onsubmit = function (event) {
  event.preventDefault();
  goButton.disabled = true;
  form.hidden = true;
  progressBox.hidden = false;
  timeText.textContent = "";
  showProgress("Uploading...", 0);

  var request = new XMLHttpRequest();
  request.open("POST", "/start");

  request.upload.onprogress = function (e) {
    if (e.lengthComputable) {
      showProgress("Uploading...", e.loaded / e.total * 100);
    }
  };

  request.onload = function () {
    if (request.status !== 200) {
      var text = "Upload failed. Please try again.";
      try { text = JSON.parse(request.responseText).error || JSON.parse(request.responseText).message || text; } catch (e) {}
      showError(text);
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
      if (job.status === "waiting") {
        showProgress(job.message, 0);
        timeText.textContent = "";
        setTimeout(function () { checkJob(id); }, 2000);
        startTime = Date.now();          // the timer starts when the work starts
      } else if (job.status === "working") {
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
        showResult(id, job.kind);
      } else {
        showError(job.message);
      }
    })
    .catch(function () {
      showError("Lost connection to the app. Is it still running?");
    });
}

// ---------- results ----------
function showResult(id, kind) {
  progressBox.hidden = true;
  resultBox.hidden = false;
  document.body.className = "wide";
  document.getElementById("downloadLink").href = "/download/" + id;
  document.getElementById("videoCompare").hidden = (kind !== "video");
  document.getElementById("photoCompare").hidden = (kind !== "photo");

  if (kind === "video") {
    showVideoResult(id);
  } else {
    showPhotoResult(id);
  }
}

// Video: two players, the original follows the enhanced one
function showVideoResult(id) {
  var original = document.getElementById("vOrig");
  var enhanced = document.getElementById("vNew");
  original.src = "/original/" + id;
  enhanced.src = "/result/" + id;

  enhanced.onplay = function () { original.currentTime = enhanced.currentTime; original.play(); };
  enhanced.onpause = function () { original.pause(); };
  enhanced.onseeked = function () { original.currentTime = enhanced.currentTime; };
  enhanced.ontimeupdate = function () {
    if (Math.abs(original.currentTime - enhanced.currentTime) > 0.3) {
      original.currentTime = enhanced.currentTime;
    }
  };
}

// Photo: tabs, or all pictures side by side
var photoGrid = document.getElementById("photoGrid");
var photoTabs = document.querySelectorAll("#photoTabs button[data-show]");
var selected = "new";
var sideBySide = false;

function showPhotoResult(id) {
  document.getElementById("pOrig").src = "/original/" + id;
  document.getElementById("pNew").src = "/result/" + id;
  selected = "new";
  sideBySide = false;
  updatePhotoView();
}

function updatePhotoView() {
  photoGrid.className = sideBySide ? "grid" : "";
  var pictures = photoGrid.querySelectorAll("figure");
  for (var i = 0; i < pictures.length; i++) {
    var name = pictures[i].getAttribute("data-pic");
    var available = !(name === "remini" && document.getElementById("pRemini").src === "");
    var visible = available && (sideBySide || name === selected);
    pictures[i].hidden = !available;
    pictures[i].className = visible ? "shown" : "";
  }
  for (var j = 0; j < photoTabs.length; j++) {
    photoTabs[j].className = (!sideBySide && photoTabs[j].getAttribute("data-show") === selected) ? "active" : "";
  }
  document.getElementById("gridToggle").className = sideBySide ? "active" : "";
}

for (var t = 0; t < photoTabs.length; t++) {
  photoTabs[t].onclick = function () {
    selected = this.getAttribute("data-show");
    sideBySide = false;
    updatePhotoView();
  };
}

document.getElementById("gridToggle").onclick = function () {
  sideBySide = !sideBySide;
  updatePhotoView();
};

// Add a photo from Remini (or anything else) to compare. It stays in the browser.
document.getElementById("reminiFile").onchange = function () {
  var file = this.files[0];
  if (!file) { return; }
  document.getElementById("pRemini").src = URL.createObjectURL(file);
  document.getElementById("reminiTab").disabled = false;
  selected = "remini";
  updatePhotoView();
};
