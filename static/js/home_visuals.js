(() => {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  for (const group of document.querySelectorAll("[data-home-motion]")) {
    const control = group.querySelector("[data-home-motion-button]");
    let pausedByVisitor = false;
    const render = () => {
      const paused = pausedByVisitor || reducedMotion.matches;
      group.dataset.motion = paused ? "paused" : "playing";
      control.textContent = paused ? control.dataset.play : control.dataset.pause;
    };
    control.hidden = false;
    control.addEventListener("click", () => {
      pausedByVisitor = !pausedByVisitor;
      render();
    });
    reducedMotion.addEventListener("change", render);
    render();
  }

  for (const logo of document.querySelectorAll(".home-tech .partner-logo img")) {
    const update = () => {
      const available = logo.naturalWidth > 0;
      logo.hidden = !available;
      logo.nextElementSibling.hidden = available && !logo.hasAttribute("data-icon-only");
    };
    logo.addEventListener("load", update);
    logo.addEventListener("error", update);
    if (logo.complete) update();
  }
})();
