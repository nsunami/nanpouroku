(() => {
  const reader = document.querySelector(".reader");
  if (!reader) return;

  const lines = Array.from(document.querySelectorAll(".line[data-line-id]"));
  const boxes = new Map(
    Array.from(document.querySelectorAll(".bbox[data-line-id]")).map((box) => [
      box.dataset.lineId,
      box,
    ])
  );

  let activeId = null;
  let pinnedId = null;

  function setActive(id) {
    if (activeId === id) return;
    if (activeId && boxes.has(activeId)) {
      boxes.get(activeId).classList.remove("is-active");
    }
    for (const line of lines) {
      if (line.dataset.lineId === activeId) line.classList.remove("is-active");
    }
    activeId = id;
    if (!id) return;
    if (boxes.has(id)) boxes.get(id).classList.add("is-active");
    for (const line of lines) {
      if (line.dataset.lineId === id) line.classList.add("is-active");
    }
  }

  for (const line of lines) {
    const id = line.dataset.lineId;
    line.addEventListener("mouseenter", () => {
      if (!pinnedId) setActive(id);
    });
    line.addEventListener("mouseleave", () => {
      if (!pinnedId) setActive(null);
    });
    line.addEventListener("focus", () => {
      if (!pinnedId) setActive(id);
    });
    line.addEventListener("blur", () => {
      if (!pinnedId) setActive(null);
    });
    line.addEventListener("click", (event) => {
      event.stopPropagation();
      if (pinnedId === id) {
        pinnedId = null;
        setActive(null);
      } else {
        pinnedId = id;
        setActive(id);
      }
    });
  }

  document.addEventListener("click", (event) => {
    if (event.target.closest(".line")) return;
    pinnedId = null;
    setActive(null);
  });

  // ------------------------------------------------------------ navigation

  const nextUrl = reader.dataset.next;
  const prevUrl = reader.dataset.prev;

  // ------------------------------------------------------------ view mode

  const viewButton = document.querySelector('[data-action="toggle-view"]');

  function isHorizontal() {
    return document.documentElement.classList.contains("is-horizontal");
  }

  function updateViewButton() {
    if (viewButton) viewButton.textContent = isHorizontal() ? "縦書き" : "横書き";
  }

  function setView(horizontal) {
    document.documentElement.classList.toggle("is-horizontal", horizontal);
    updateViewButton();
    const url = new URL(location.href);
    url.searchParams.set("view", horizontal ? "horizontal" : "vertical");
    history.replaceState(null, "", url);
  }

  updateViewButton();

  // ------------------------------------------------------------ zoom

  const zoomLayer = document.querySelector(".zoom-layer");
  const zoomLabel = document.querySelector("[data-zoom-label]");
  let zoom = 1;

  function setZoom(value) {
    zoom = Math.min(3, Math.max(1, value));
    if (zoomLayer) zoomLayer.style.setProperty("--zoom", zoom);
    if (zoomLabel) zoomLabel.textContent = `${Math.round(zoom * 100)}%`;
  }

  // ------------------------------------------------------------ fullscreen

  const viewport = document.querySelector(".facsimile-viewport");

  async function toggleFullscreen() {
    if (!viewport) return;
    try {
      if (!document.fullscreenElement) {
        await viewport.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (error) {
      console.warn("fullscreen unavailable", error);
    }
  }

  // ------------------------------------------------------------ toolbar

  document.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => {
      switch (button.dataset.action) {
        case "zoom-in":
          setZoom(zoom + 0.15);
          break;
        case "zoom-out":
          setZoom(zoom - 0.15);
          break;
        case "zoom-reset":
          setZoom(1);
          break;
        case "fullscreen":
          toggleFullscreen();
          break;
        case "toggle-view":
          setView(!isHorizontal());
          break;
        default:
          break;
      }
      button.blur();
    });
  });

  // ------------------------------------------------------------ keyboard

  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.target.closest("input, textarea, select")) return;

    switch (event.key) {
      case "ArrowLeft":
        if (nextUrl) location.href = nextUrl;
        break;
      case "ArrowRight":
        if (prevUrl) location.href = prevUrl;
        break;
      case "v":
      case "V":
        setView(!isHorizontal());
        break;
      case "f":
      case "F":
        toggleFullscreen();
        break;
      case "Escape":
        pinnedId = null;
        setActive(null);
        break;
      default:
        break;
    }
  });

  setZoom(1);
})();
