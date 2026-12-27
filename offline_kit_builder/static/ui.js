(() => {
  const backdrop = document.querySelector("[data-backdrop]");
  const drawer = document.querySelector("[data-drawer]");
  const drawerOpenBtn = document.querySelector("[data-drawer-open]");
  const sheets = new Map();

  for (const sheet of document.querySelectorAll("[data-sheet]")) {
    sheets.set(sheet.dataset.sheet, sheet);
  }

  const backgroundRegions = Array.from(
    document.querySelectorAll(
      "[data-site-header], main, footer, [data-context-bar], [data-floating-pill]"
    )
  );

  let activeOverlay = null;
  let lastTrigger = null;

  const setBackgroundInert = (isInert) => {
    for (const region of backgroundRegions) {
      region.inert = isInert;
    }
  };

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
    setBackgroundInert(false);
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
    if (element === drawer && drawerOpenBtn) {
      drawerOpenBtn.setAttribute("aria-expanded", "true");
    }
    if (backdrop) {
      backdrop.hidden = false;
    }
    setBackgroundInert(true);
    document.body.setAttribute("data-overlay-open", "true");
    const closeBtn = element.querySelector("[data-overlay-close]");
    if (closeBtn) {
      closeBtn.focus();
    }
  };

  if (drawerOpenBtn && drawer) {
    drawerOpenBtn.addEventListener("click", () => {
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

  const siteHeader = document.querySelector("[data-site-header]");
  const contextBar = document.querySelector("[data-context-bar]");
  const contextParent = document.querySelector("[data-context-parent]");
  const contextCurrent = document.querySelector("[data-context-current]");
  const articleHeader = document.querySelector("[data-article-header]");
  const articleBody = document.querySelector("[data-article-body]");

  let headerHeight = 66;
  let contextBarHeight = 64;
  let headerOffset = 0;
  let lastScrollY = Math.max(0, window.scrollY);

  const applyHeaderOffset = () => {
    const visibleHeight = Math.max(0, headerHeight - headerOffset);
    document.documentElement.style.setProperty("--header-offset", `${headerOffset}px`);
    document.documentElement.style.setProperty("--header-visible", `${visibleHeight}px`);
  };

  const syncHeaderMetrics = () => {
    if (siteHeader) {
      headerHeight = siteHeader.offsetHeight || 66;
      headerOffset = Math.min(headerHeight, Math.max(0, headerOffset));
      document.documentElement.style.setProperty("--header-height", `${headerHeight}px`);
    }
    if (contextBar && !contextBar.hidden) {
      contextBarHeight = contextBar.offsetHeight || contextBarHeight;
    }
    document.documentElement.style.setProperty(
      "--scroll-clearance",
      `${headerHeight + contextBarHeight + 16}px`
    );
    applyHeaderOffset();
  };

  const headings = articleBody
    ? Array.from(articleBody.querySelectorAll("h2, h3"))
    : [];

  if (contextBar) {
    const scrollTopBtn = contextBar.querySelector("[data-scroll-top]");
    if (scrollTopBtn) {
      scrollTopBtn.addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }
  }

  const updateContextHeading = () => {
    if (!contextBar || !contextParent || !contextCurrent || !articleHeader) {
      return;
    }
    const articleTitle = (contextBar.dataset.articleTitle || "").trim();
    const headerBottom = articleHeader.getBoundingClientRect().bottom;
    const pinnedOffset = Math.max(0, headerHeight - headerOffset);
    const showBar = headerBottom < pinnedOffset;
    contextBar.hidden = !showBar;
    if (!showBar) {
      return;
    }

    const threshold = pinnedOffset + contextBarHeight + 16;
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
      contextCurrent.dataset.level = "h3";
    } else if (currentH2) {
      contextParent.textContent = articleTitle;
      contextParent.hidden = !articleTitle;
      contextCurrent.textContent = currentH2;
      contextCurrent.dataset.level = "h2";
    } else {
      contextParent.textContent = "";
      contextParent.hidden = true;
      contextCurrent.textContent = articleTitle;
      contextCurrent.dataset.level = "h1";
    }
  };

  const onScroll = () => {
    const currentY = Math.max(0, window.scrollY);
    const delta = currentY - lastScrollY;

    if (currentY <= 0) {
      headerOffset = 0;
    } else {
      headerOffset = Math.min(headerHeight, Math.max(0, headerOffset + delta));
    }

    lastScrollY = currentY;
    applyHeaderOffset();
    updateContextHeading();
  };

  syncHeaderMetrics();
  updateContextHeading();

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener(
    "resize",
    () => {
      syncHeaderMetrics();
      updateContextHeading();
    },
    { passive: true }
  );

  for (const probedItem of document.querySelectorAll("[data-probe-url]")) {
    const probeUrl = (probedItem.dataset.probeUrl || "").trim();
    if (!probeUrl) {
      continue;
    }
    const cacheKey = `probe:${probeUrl}`;
    try {
      if (window.sessionStorage && window.sessionStorage.getItem(cacheKey) === "1") {
        probedItem.hidden = false;
      }
    } catch {
      // Ignore storage access errors in restricted browsing modes.
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 1500);
    fetch(probeUrl, { mode: "cors", cache: "no-store", signal: controller.signal })
      .then((response) => {
        if (response.ok) {
          probedItem.hidden = false;
          try {
            window.sessionStorage?.setItem(cacheKey, "1");
          } catch {
            // Ignore storage access errors.
          }
        }
      })
      .catch(() => {})
      .finally(() => window.clearTimeout(timer));
  }

  const swUrl = document.body.dataset.swUrl;
  if (swUrl && "serviceWorker" in navigator) {
    navigator.serviceWorker.register(swUrl).catch(() => {});
  }

  const installWrap = document.querySelector("[data-install-wrap]");
  const installTrigger = document.querySelector("[data-install-trigger]");
  const installHint = document.querySelector("[data-install-hint]");

  if (installWrap && installTrigger) {
    const isStandalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true;

    let deferredPrompt = null;

    if (!isStandalone) {
      const isAppleTouch =
        /iphone|ipad|ipod/i.test(window.navigator.userAgent) ||
        (window.navigator.platform === "MacIntel" && window.navigator.maxTouchPoints > 1);
      if (isAppleTouch) {
        installWrap.hidden = false;
      }

      window.addEventListener("beforeinstallprompt", (event) => {
        event.preventDefault();
        deferredPrompt = event;
        installWrap.hidden = false;
      });

      window.addEventListener("appinstalled", () => {
        installWrap.hidden = true;
        deferredPrompt = null;
      });

      installTrigger.addEventListener("click", async () => {
        if (deferredPrompt) {
          deferredPrompt.prompt();
          await deferredPrompt.userChoice;
          deferredPrompt = null;
          installWrap.hidden = true;
          return;
        }
        if (isAppleTouch && installHint) {
          installHint.hidden = !installHint.hidden;
        }
      });
    }
  }
})();
