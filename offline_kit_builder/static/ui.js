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

  const topPill = document.querySelector("[data-top-action-pill]");
  const floatingPill = document.querySelector("[data-floating-pill]");
  if (topPill && floatingPill && "IntersectionObserver" in window) {
    const pillObserver = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        floatingPill.hidden = entry.isIntersecting;
      },
      { threshold: 0 }
    );
    pillObserver.observe(topPill);
  }

  const contextBar = document.querySelector("[data-context-bar]");
  const contextSection = document.querySelector("[data-context-section]");
  const articleHeader = document.querySelector("[data-article-header]");
  const articleBody = document.querySelector("[data-article-body]");

  if (contextBar && contextSection && articleHeader && articleBody) {
    const headings = Array.from(articleBody.querySelectorAll("h2"));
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
      if (!showBar || headings.length === 0) {
        return;
      }

      let currentHeading = headings[0].textContent.trim();
      for (const heading of headings) {
        if (heading.getBoundingClientRect().top <= 72) {
          currentHeading = heading.textContent.trim();
        } else {
          break;
        }
      }
      contextSection.textContent = currentHeading;
    };

    window.addEventListener("scroll", updateContextHeading, { passive: true });
    updateContextHeading();
  }
})();
