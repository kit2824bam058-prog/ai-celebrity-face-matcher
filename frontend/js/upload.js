(() => {
  const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
  const ALLOWED_EXTS = new Set(["jpg", "jpeg", "png", "webp"]);
  const MAX_BYTES = 10 * 1024 * 1024;

  const fileInput = document.getElementById("fileInput");
  const dropzone = document.getElementById("dropzone");
  const selectFileBtn = document.getElementById("selectFileBtn");
  const previewBox = document.getElementById("previewBox");
  const previewImage = document.getElementById("previewImage");
  const previewMeta = document.getElementById("previewMeta");
  const changeImageBtn = document.getElementById("changeImageBtn");
  const removeImageBtn = document.getElementById("removeImageBtn");
  const analyzeBtn = document.getElementById("analyzeBtn");
  const errorBanner = document.getElementById("errorBanner");

  let selectedFile = null;
  let objectUrl = null;

  function showError(message) {
    errorBanner.textContent = message;
    errorBanner.classList.add("is-visible");
  }

  function clearError() {
    errorBanner.textContent = "";
    errorBanner.classList.remove("is-visible");
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function validateFile(file) {
    if (!file) return "Please select an image file.";
    const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
    if (!ALLOWED_EXTS.has(ext) && !ALLOWED_TYPES.has(file.type)) {
      return "Unsupported format. Please upload a JPG, JPEG, PNG, or WEBP image.";
    }
    if (file.size === 0) {
      return "The selected file is empty.";
    }
    if (file.size > MAX_BYTES) {
      return "Image exceeds the 10 MB size limit. Please choose a smaller file.";
    }
    return null;
  }

  function setSelectedFile(file) {
    clearError();
    const validationError = validateFile(file);
    if (validationError) {
      showError(validationError);
      return;
    }

    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
    }

    selectedFile = file;
    objectUrl = URL.createObjectURL(file);
    previewImage.src = objectUrl;
    previewMeta.textContent = `${file.name} (${formatBytes(file.size)})`;

    dropzone.style.display = "none";
    previewBox.classList.add("is-visible");
    analyzeBtn.disabled = false;
  }

  function clearSelectedFile() {
    clearError();
    selectedFile = null;
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
      objectUrl = null;
    }
    fileInput.value = "";
    previewImage.src = "";
    previewMeta.textContent = "";
    previewBox.classList.remove("is-visible");
    dropzone.style.display = "flex";
    analyzeBtn.disabled = true;
  }

  selectFileBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });

  changeImageBtn.addEventListener("click", () => {
    fileInput.click();
  });

  removeImageBtn.addEventListener("click", () => {
    clearSelectedFile();
  });

  dropzone.addEventListener("click", () => {
    fileInput.click();
  });

  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });

  fileInput.addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0];
    if (file) {
      setSelectedFile(file);
    }
  });

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("is-dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("is-dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("is-dragover");
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) {
      setSelectedFile(file);
    }
  });

  analyzeBtn.addEventListener("click", async () => {
    if (!selectedFile) return;

    clearError();
    analyzeBtn.disabled = true;
    const originalText = analyzeBtn.textContent;
    analyzeBtn.textContent = "VALIDATING FACE...";

    try {
      const formData = new FormData();
      formData.append("image", selectedFile);

      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(payload.error || "Unable to validate the uploaded image.");
        analyzeBtn.disabled = false;
        analyzeBtn.textContent = originalText;
        return;
      }

      sessionStorage.setItem("matcher_upload_id", payload.upload_id);
      sessionStorage.setItem("matcher_token", payload.token);

      const params = new URLSearchParams({
        id: payload.upload_id,
        token: payload.token,
      });
      window.location.href = `analysis.html?${params.toString()}`;
    } catch (_err) {
      showError("Network error while uploading image. Please ensure the backend server is running.");
      analyzeBtn.disabled = false;
      analyzeBtn.textContent = originalText;
    }
  });
})();
