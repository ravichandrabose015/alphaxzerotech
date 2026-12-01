(() => {
  const cards = document.querySelectorAll(".service-card");
  const panel = document.getElementById("featuredPanel");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function selectService(slug) {
    const details = document.getElementById("details-" + slug);
    if (!details) return;
    if (panel.dataset.service !== slug) {
      panel.replaceChildren(details.content.cloneNode(true));
      panel.dataset.service = slug;
    }
    for (const card of cards) {
      const selected = card.dataset.service === slug;
      card.classList.toggle("active", selected);
      const link = card.querySelector("[data-view-service]");
      if (selected) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
  }

  if (panel) {
    const selectFromHash = () => {
      const slug = location.hash.startsWith("#service-") ? location.hash.slice(9) : panel.dataset.service;
      selectService(slug);
    };
    for (const card of cards) {
      card.querySelector("[data-view-service]").addEventListener("click", (event) => {
        event.preventDefault();
        selectService(card.dataset.service);
        panel.querySelector("#featuredTitle").focus({ preventScroll: true });
        panel.scrollIntoView({ behavior: reducedMotion.matches ? "instant" : "smooth", block: "start" });
      });
    }
    selectService(panel.dataset.service);
    selectFromHash();
    window.addEventListener("hashchange", selectFromHash);
  }

  if (reducedMotion.matches || !("IntersectionObserver" in window)) return;
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add("visible");
      observer.unobserve(entry.target);
    }
  }, { threshold: 0.08 });
  for (const element of document.querySelectorAll("main .reveal")) {
    if (element.getBoundingClientRect().top <= window.innerHeight) continue;
    element.classList.add("services-reveal-pending");
    observer.observe(element);
  }
})();
