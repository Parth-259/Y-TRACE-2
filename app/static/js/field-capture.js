/* Mobile field capture: open the camera, grab a frame, POST to /field/sync. */
async function startCamera(videoId) {
  const video = document.getElementById(videoId);
  if (!video) return;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    video.srcObject = stream;
    await video.play();
  } catch (e) {
    document.getElementById("field-status").textContent = "Camera unavailable — upload a photo instead.";
  }
}

async function captureAndSync(videoId, caseId) {
  const video = document.getElementById(videoId);
  const statusEl = document.getElementById("field-status");
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth || 320;
  canvas.height = video.videoHeight || 320;
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);

  const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.9));
  const fd = new FormData();
  fd.append("case_id", caseId);
  fd.append("image", blob, "strip.jpg");

  statusEl.textContent = "Syncing…";
  try {
    const res = await fetch("/field/sync", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    statusEl.innerHTML = `Result: <b class="${data.result === "positive" ? "teal" : "crimson"}">` +
      `${data.result.toUpperCase()}</b> · confidence ${data.confidence}`;
  } catch (e) {
    statusEl.textContent = "Sync failed: " + e.message;
  }
}
