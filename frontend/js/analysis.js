(() => {
  const params = new URLSearchParams(window.location.search);
  const uploadId = params.get("id") || sessionStorage.getItem("matcher_upload_id");
  const token = params.get("token") || sessionStorage.getItem("matcher_token");

  const scanImage = document.getElementById("scanImage");
  const landmarkCanvas = document.getElementById("landmarkCanvas");
  const statusSubtitle = document.getElementById("statusSubtitle");
  const progressBar = document.getElementById("progressBar");
  const progressFill = document.getElementById("progressFill");
  const stageItems = Array.from(document.querySelectorAll("#stageList .stage-item"));
  const analysisError = document.getElementById("analysisError");
  const retryWrap = document.getElementById("retryWrap");

  let landmarksDrawn = false;
  let pollTimer = null;
  let isFinished = false;

  function showFailure(message) {
    isFinished = true;
    if (pollTimer) clearInterval(pollTimer);
    analysisError.textContent = message;
    analysisError.classList.add("is-visible");
    retryWrap.style.display = "flex";
    statusSubtitle.textContent = "Analysis could not be completed.";
  }

  function updateStages(currentStage, progress, stageLabel) {
    const clamped = Math.max(5, Math.min(100, Number(progress) || 0));
    progressFill.style.width = `${clamped}%`;
    progressBar.setAttribute("aria-valuenow", String(clamped));
    if (stageLabel) {
      statusSubtitle.textContent = `${stageLabel}...`;
    }

    stageItems.forEach((item) => {
      const num = Number(item.dataset.stage);
      const dot = item.querySelector(".stage-dot");
      item.classList.remove("is-active", "is-done");
      if (num < currentStage) {
        item.classList.add("is-done");
        if (dot) dot.textContent = "✓";
      } else if (num === currentStage) {
        item.classList.add("is-active");
        if (dot) dot.textContent = String(num);
      } else {
        if (dot) dot.textContent = String(num);
      }
    });
  }

  function drawLandmarks(bbox, landmarks) {
    if (landmarksDrawn || !bbox || !landmarks || landmarks.length === 0) return;

    const rect = scanImage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    landmarkCanvas.width = rect.width;
    landmarkCanvas.height = rect.height;
    const ctx = landmarkCanvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, landmarkCanvas.width, landmarkCanvas.height);

    // Draw subtle gold bounding box
    const [x1, y1, x2, y2] = bbox;
    const bx = x1 * landmarkCanvas.width;
    const by = y1 * landmarkCanvas.height;
    const bw = (x2 - x1) * landmarkCanvas.width;
    const bh = (y2 - y1) * landmarkCanvas.height;

    ctx.strokeStyle = "rgba(230, 201, 130, 0.72)";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(bx, by, bw, bh);

    // Draw landmark points & subtle connections
    ctx.fillStyle = "rgba(245, 220, 150, 0.92)";
    landmarks.forEach(([lx, ly]) => {
      const px = lx * landmarkCanvas.width;
      const py = ly * landmarkCanvas.height;
      ctx.beginPath();
      ctx.arc(px, py, 2.4, 0, Math.PI * 2);
      ctx.fill();
    });

    landmarksDrawn = true;
  }

  async function startAndPoll() {
    if (!uploadId || !token) {
      showFailure("No uploaded image session found. Please upload a photograph first.");
      return;
    }

    scanImage.src = `/api/upload-preview/${encodeURIComponent(uploadId)}?token=${encodeURIComponent(token)}`;

    try {
      const startResp = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ upload_id: uploadId, token }),
      });

      const startData = await startResp.json().catch(() => ({}));
      if (!startResp.ok) {
        showFailure(startData.error || "Failed to start facial analysis.");
        return;
      }

      const jobId = startData.job_id;

      const pollOnce = async () => {
        if (isFinished) return;
        try {
          const statusResp = await fetch(
            `/api/status/${encodeURIComponent(jobId)}?token=${encodeURIComponent(token)}`
          );
          const statusData = await statusResp.json().catch(() => ({}));
          if (!statusResp.ok) {
            showFailure(statusData.error || "Lost connection to analysis job.");
            return;
          }

          updateStages(statusData.stage, statusData.progress, statusData.stage_label);

          if (statusData.bbox && statusData.landmarks) {
            drawLandmarks(statusData.bbox, statusData.landmarks);
          }

          if (statusData.status === "completed") {
            isFinished = true;
            if (pollTimer) clearInterval(pollTimer);
            updateStages(6, 100, "Finalizing matches");
            sessionStorage.setItem("matcher_result_id", statusData.result_id);
            sessionStorage.setItem("matcher_token", token);

            const nextParams = new URLSearchParams({
              id: statusData.result_id,
              token,
            });
            setTimeout(() => {
              window.location.href = `results.html?${nextParams.toString()}`;
            }, 450);
          } else if (statusData.status === "failed") {
            showFailure(statusData.error || "Face analysis failed.");
          }
        } catch (_err) {
          showFailure("Network error while checking analysis progress.");
        }
      };

      await pollOnce();
      if (!isFinished) {
        pollTimer = setInterval(pollOnce, 250);
      }
    } catch (_err) {
      showFailure("Unable to reach analysis service.");
    }
  }

  startAndPoll();
})();
