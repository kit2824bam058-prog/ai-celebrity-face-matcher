(() => {
  const params = new URLSearchParams(window.location.search);
  const resultId = params.get("id") || sessionStorage.getItem("matcher_result_id");
  const token = params.get("token") || sessionStorage.getItem("matcher_token");

  const resultsGrid = document.getElementById("resultsGrid");
  const resultsError = document.getElementById("resultsError");

  function showError(message) {
    resultsError.textContent = message;
    resultsError.classList.add("is-visible");
  }

  function createMatchCard(match) {
    const card = document.createElement("article");
    card.className = "celeb-card";

    const categoryEl = document.createElement("div");
    categoryEl.className = "celeb-card-category";
    categoryEl.textContent = match.category;

    const photoWrap = document.createElement("div");
    photoWrap.className = "celeb-photo-wrap";

    if (match.available && match.image_url) {
      const img = document.createElement("img");
      img.src = match.image_url;
      img.alt = match.full_name;
      img.loading = "eager";
      photoWrap.appendChild(img);
    } else {
      const unavailable = document.createElement("div");
      unavailable.className = "celeb-unavailable";
      unavailable.textContent = "Unavailable";
      photoWrap.appendChild(unavailable);
    }

    const nameWrap = document.createElement("div");
    nameWrap.className = "celeb-name-wrap";

    const nameEl = document.createElement("h2");
    nameEl.className = "celeb-name";
    nameEl.textContent = match.available ? match.full_name : "Unavailable";

    nameWrap.appendChild(nameEl);
    card.appendChild(categoryEl);
    card.appendChild(photoWrap);
    card.appendChild(nameWrap);

    return card;
  }

  async function loadResults() {
    if (!resultId || !token) {
      showError("No analysis results found. Please upload a portrait photograph.");
      return;
    }

    try {
      const resp = await fetch(
        `/api/results/${encodeURIComponent(resultId)}?token=${encodeURIComponent(token)}`
      );
      const data = await resp.json().catch(() => ({}));

      if (!resp.ok) {
        showError(data.error || "Unable to load celebrity matches.");
        return;
      }

      const matches = Array.isArray(data.matches) ? data.matches.slice(0, 3) : [];
      if (matches.length === 0) {
        showError("No celebrity matches returned.");
        return;
      }

      resultsGrid.innerHTML = "";
      matches.forEach((match) => {
        resultsGrid.appendChild(createMatchCard(match));
      });
    } catch (_err) {
      showError("Network error while retrieving results.");
    }
  }

  loadResults();
})();
