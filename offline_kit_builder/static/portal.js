(() => {
  const input = document.querySelector("[data-filter-input]");
  const clearButton = document.querySelector("[data-filter-clear]");
  const statusEl = document.querySelector("[data-filter-status]");
  const emptyStateEl = document.querySelector("[data-empty-state]");
  const grid = document.querySelector("[data-card-grid]");
  const cards = Array.from(document.querySelectorAll("[data-card]"));

  if (!input || !grid || cards.length === 0) {
    return;
  }

  const escapeRegex = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  const scoreCard = (card, patterns) => {
    const title = card.dataset.title || "";
    const keywords = card.dataset.keywords || "";
    const body = card.dataset.body || "";
    let score = 0;

    for (const pattern of patterns) {
      if (pattern.test(title)) {
        score += 10;
      } else if (pattern.test(keywords)) {
        score += 5;
      } else if (pattern.test(body)) {
        score += 1;
      } else {
        return 0;
      }
    }
    return score;
  };

  const applyFilter = () => {
    const rawQuery = input.value.trim().toLowerCase();
    const tokens = rawQuery ? rawQuery.split(/\s+/) : [];
    const patterns = tokens.map((token) => new RegExp(`(?:^|[^a-z0-9])${escapeRegex(token)}`));
    const scored = [];

    for (const card of cards) {
      const baseIndex = Number(card.dataset.index || 0);
      if (patterns.length === 0) {
        card.hidden = false;
        scored.push({ card, score: 0, baseIndex });
        continue;
      }
      const score = scoreCard(card, patterns);
      card.hidden = score === 0;
      scored.push({ card, score, baseIndex });
    }

    scored.sort((a, b) => b.score - a.score || a.baseIndex - b.baseIndex);
    for (const entry of scored) {
      grid.appendChild(entry.card);
    }

    const visibleCount = scored.filter((entry) => !entry.card.hidden).length;
    if (clearButton) {
      clearButton.hidden = rawQuery.length === 0;
    }
    if (statusEl) {
      statusEl.hidden = rawQuery.length === 0;
      statusEl.textContent = rawQuery.length === 0 ? "" : `Showing ${visibleCount} of ${cards.length}`;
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
