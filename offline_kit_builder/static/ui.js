(() => {
  const backdrop = document.querySelector("[data-backdrop]");
  const drawer = document.querySelector("[data-drawer]");
  const drawerOpenBtn = document.querySelector("[data-drawer-open]");
  const sheets = new Map();

  for (const sheet of document.querySelectorAll("[data-sheet]")) {
    sheets.set(sheet.dataset.sheet, sheet);
  }

  let activeOverlay = null;
  let lastTrigger = null;

  const closeOverlays = () => {
    if (drawer) {
      drawer.hidden = true;
    }
    if (drawerOpenBtn) {
      drawerOpenBtn.setAttribute("aria-expanded", "false");
    }
    for (const sheet of sheets.values()) {
      sheet.hidden = true;
    }
    if (backdrop) {
      backdrop.hidden = true;
    }
    document.body.removeAttribute("data-overlay-open");
    activeOverlay = null;
    if (lastTrigger) {
      lastTrigger.focus();
      lastTrigger = null;
    }
  };

  const openOverlay = (element, trigger) => {
    closeOverlays();
    if (!element) {
      return;
    }
    lastTrigger = trigger || null;
    activeOverlay = element;
    element.hidden = false;
    if (backdrop) {
      backdrop.hidden = false;
    }
    document.body.setAttribute("data-overlay-open", "true");
    const closeBtn = element.querySelector("[data-overlay-close]");
    if (closeBtn) {
      closeBtn.focus();
    }
  };

  if (drawerOpenBtn && drawer) {
    drawerOpenBtn.addEventListener("click", () => {
      drawerOpenBtn.setAttribute("aria-expanded", "true");
      openOverlay(drawer, drawerOpenBtn);
    });
  }

  for (const trigger of document.querySelectorAll("[data-sheet-open]")) {
    trigger.addEventListener("click", () => {
      const target = sheets.get(trigger.dataset.sheetOpen);
      openOverlay(target, trigger);
    });
  }

  for (const closeBtn of document.querySelectorAll("[data-overlay-close]")) {
    closeBtn.addEventListener("click", closeOverlays);
  }

  if (backdrop) {
    backdrop.addEventListener("click", closeOverlays);
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && activeOverlay) {
      closeOverlays();
    }
  });

  const contextBar = document.querySelector("[data-context-bar]");
  const contextParent = document.querySelector("[data-context-parent]");
  const contextCurrent = document.querySelector("[data-context-current]");
  const articleHeader = document.querySelector("[data-article-header]");
  const articleBody = document.querySelector("[data-article-body]");

  if (contextBar && contextParent && contextCurrent && articleHeader && articleBody) {
    const articleTitle = (contextBar.dataset.articleTitle || "").trim();
    const headings = Array.from(articleBody.querySelectorAll("h2, h3"));
    const scrollTopBtn = contextBar.querySelector("[data-scroll-top]");
    if (scrollTopBtn) {
      scrollTopBtn.addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }

    const updateContextHeading = () => {
      const headerBottom = articleHeader.getBoundingClientRect().bottom;
      const showBar = headerBottom < 0;
      contextBar.hidden = !showBar;
      if (!showBar) {
        return;
      }

      const threshold = contextBar.offsetHeight + 16;
      let currentH2 = "";
      let currentH3 = "";

      for (const heading of headings) {
        if (heading.getBoundingClientRect().top <= threshold) {
          const text = heading.textContent.trim();
          if (heading.tagName === "H2") {
            currentH2 = text;
            currentH3 = "";
          } else {
            currentH3 = text;
          }
        } else {
          break;
        }
      }

      if (currentH3) {
        contextParent.textContent = currentH2 || articleTitle;
        contextParent.hidden = !contextParent.textContent;
        contextCurrent.textContent = currentH3;
      } else if (currentH2) {
        contextParent.textContent = articleTitle;
        contextParent.hidden = !articleTitle;
        contextCurrent.textContent = currentH2;
      } else {
        contextParent.textContent = "";
        contextParent.hidden = true;
        contextCurrent.textContent = articleTitle;
      }
    };

    window.addEventListener("scroll", updateContextHeading, { passive: true });
    window.addEventListener("resize", updateContextHeading, { passive: true });
    updateContextHeading();
  }
})();
