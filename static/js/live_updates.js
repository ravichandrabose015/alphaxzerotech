document.querySelectorAll("[data-live-ticker]").forEach((ticker) => {
  const track = ticker.querySelector("[data-live-track]");
  const group = ticker.querySelector("[data-live-group]");
  const viewport = ticker.querySelector("[data-live-window]");
  const label = ticker.querySelector("[data-live-label]");
  const toggle = ticker.querySelector("[data-live-toggle]");
  const feed = ticker.dataset.liveFeed;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  let settings = JSON.parse(ticker.querySelector("[data-live-settings]").textContent);
  let paused = reduced.matches;
  let fingerprint = "";

  function motion() {
    ticker.classList.toggle("live-static", paused);
    toggle.textContent = paused ? "Resume" : "Pause";
    toggle.setAttribute("aria-pressed", String(paused));
    toggle.setAttribute("aria-label", paused ? "Resume scrolling announcements" : "Pause scrolling announcements");
  }

  function layout() {
    const width = group.offsetWidth;
    if (!width || !viewport.clientWidth) return;
    const copies = Math.ceil(viewport.clientWidth / width) + 1;
    if (track.children.length === copies + 1 && ticker.style.getPropertyValue("--live-span") === width + "px") return;
    track.querySelectorAll("[data-live-copy]").forEach((copy) => copy.remove());
    for (let index = 0; index < copies; index += 1) {
      const copy = group.cloneNode(true);
      copy.removeAttribute("data-live-group");
      copy.setAttribute("data-live-copy", "");
      copy.setAttribute("aria-hidden", "true");
      copy.querySelectorAll("a").forEach((link) => { link.tabIndex = -1; });
      track.append(copy);
    }
    ticker.style.setProperty("--live-span", width + "px");
    ticker.classList.add("live-ready");
  }

  function appearance() {
    ticker.hidden = Boolean(feed && !settings.visible);
    label.textContent = settings.label;
    ticker.dataset.hover = String(Boolean(settings.hover));
    ticker.style.setProperty("--live-bg", settings.background);
    ticker.style.setProperty("--live-ink", settings.text);
    ticker.style.setProperty("--live-dot", settings.indicator);
    ticker.style.setProperty("--live-duration", settings.seconds + "s");
    ticker.style.setProperty("--live-font", settings.font + "px");
    ticker.style.setProperty("--live-direction", ["rtl", "left"].includes(settings.direction) ? "normal" : "reverse");
    toggle.hidden = false;
    motion();
    layout();
  }

  function render(items) {
    track.querySelectorAll("[data-live-copy]").forEach((copy) => copy.remove());
    group.replaceChildren();
    items.forEach((item) => {
      const link = document.createElement("a");
      link.href = item.href;
      if (settings.icons && item.image) {
        const icon = document.createElement("img");
        icon.src = item.image;
        icon.alt = "";
        link.append(icon);
      } else if (settings.icons && item.icon) {
        const icon = document.createElement("span");
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = item.icon;
        link.append(icon);
      }
      link.append(document.createTextNode(item.title));
      const separator = document.createElement("span");
      separator.className = "live-separator";
      separator.setAttribute("aria-hidden", "true");
      separator.textContent = settings.separator;
      group.append(link, separator);
    });
  }

  async function refresh() {
    if (document.hidden || group.contains(document.activeElement)) return;
    try {
      const response = await fetch(feed, { cache: "no-store" });
      if (!response.ok) return;
      const next = await response.json();
      const value = JSON.stringify(next);
      if (value === fingerprint || group.contains(document.activeElement)) return;
      fingerprint = value;
      settings = next.settings;
      render(next.items);
      appearance();
    } catch {
      // Keep the last successful rendering when refresh is unavailable.
    }
  }

  toggle.addEventListener("click", () => {
    paused = !paused;
    motion();
  });
  reduced.addEventListener("change", (event) => {
    paused = event.matches;
    motion();
  });
  new ResizeObserver(layout).observe(viewport);
  appearance();
  if (feed) {
    window.setInterval(refresh, 20000);
    document.addEventListener("visibilitychange", refresh);
  }
});

