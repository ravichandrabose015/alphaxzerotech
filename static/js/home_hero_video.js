(() => {
  const video = document.querySelector("[data-hero-video]");
  const button = document.querySelector("[data-hero-toggle]");
  if (!video || !button) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  function syncButton() {
    button.textContent = video.paused ? "Play background video" : "Pause background video";
  }

  function playVideo() {
    if (!video.hasAttribute("src")) video.src = video.dataset.src;
    video.play().catch(syncButton);
  }

  function updateFraming() {
    // Clip 04 runs from 5 to 7.5 seconds in the highlight loop.
    video.dataset.focus = video.currentTime >= 5 && video.currentTime < 7.5 ? "top" : "";
  }

  if ("requestVideoFrameCallback" in video) {
    const trackFraming = () => {
      updateFraming();
      video.requestVideoFrameCallback(trackFraming);
    };
    video.requestVideoFrameCallback(trackFraming);
  } else {
    video.addEventListener("timeupdate", updateFraming);
  }
  video.addEventListener("seeked", updateFraming);

  button.hidden = false;
  button.addEventListener("click", () => {
    if (video.paused) playVideo();
    else video.pause();
  });
  video.addEventListener("play", syncButton);
  video.addEventListener("pause", syncButton);
  video.addEventListener("error", () => {
    video.removeAttribute("src");
    video.load();
    syncButton();
  });
  reducedMotion.addEventListener("change", ({ matches }) => {
    if (matches) video.pause();
  });

  if (!reducedMotion.matches) playVideo();
})();
