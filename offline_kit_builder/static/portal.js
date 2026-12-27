(() => {
  const input = document.querySelector("[data-filter-input]");
  const clearButton = document.querySelector("[data-filter-clear]");
  const statusEl = document.querySelector("[data-filter-status]");
  const emptyStateEl = document.querySelector("[data-empty-state]");
  const cards = Array.from(document.querySelectorAll("[data-card]"));

  if (!input || cards.length === 0) {
    return;
  }

  const applyFilter = () => {
    const rawQuery = input.value.trim().toLowerCase();
    const tokens = rawQuery ? rawQuery.split(/\s+/) : [];
    let visibleCount = 0;

    for (const card of cards) {
      const haystack = card.dataset.search || "";
      const isVisible = tokens.every((token) => haystack.includes(token));
      card.hidden = !isVisible;
      if (isVisible) {
        visibleCount += 1;
      }
    }

    if (clearButton) {
      clearButton.hidden = rawQuery.length === 0;
    }
    if (statusEl) {
      statusEl.textContent = `Showing ${visibleCount} of ${cards.length} cards`;
    }
    if (emptyStateEl) {
      emptyStateEl.hidden = visibleCount > 0;
    }
  };

  input.addEventListener("input", applyFilter);

  if (clearButton) {
    clearButton.addEventListener("click", () => {
      input.value = "";
      applyFilter();
      input.focus();
    });
  }
})();
