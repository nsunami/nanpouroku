(() => {
  const button = document.querySelector('[data-action="toggle-originals"]');
  const originals = Array.from(document.querySelectorAll("details.original"));
  if (!button || originals.length === 0) return;

  function updateLabel() {
    const openCount = originals.filter((item) => item.open).length;
    button.textContent = openCount > 0 ? "原文を隠す" : "原文を表示";
  }

  button.addEventListener("click", () => {
    const shouldOpen = originals.every((item) => !item.open);
    originals.forEach((item) => {
      item.open = shouldOpen;
    });
    updateLabel();
  });

  originals.forEach((item) => item.addEventListener("toggle", updateLabel));
  updateLabel();
})();
