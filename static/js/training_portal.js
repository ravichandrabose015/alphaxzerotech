(() => {
  const item = document.getElementById(window.location.hash.slice(1));
  const details = item?.querySelector("details");
  if (details && item.id.startsWith("training-item-")) details.open = true;

  const form = document.querySelector("[data-training-enquiry]");
  if (form) {
    const category = form.elements.category;
    const update = () => form.querySelectorAll("[data-category]").forEach(group => {
      group.hidden = group.dataset.category !== category.value;
      group.disabled = group.hidden;
    });
    category.addEventListener("change", update);
    update();

    const internship = form.querySelector("[data-internship]");
    const resume = form.querySelector("[data-resume]");
    if (internship && resume) {
      const syncResume = () => {
        resume.hidden = internship.selectedOptions[0]?.dataset.open !== "1";
        resume.querySelector("input").disabled = resume.hidden;
      };
      internship.addEventListener("change", syncResume);
      syncResume();
    }
  }

  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  document.querySelectorAll(".tp-asset video").forEach(video => {
    video.playbackRate = Number(video.dataset.speed) || 1;
    const playback = () => {
      if (motion.matches || video.dataset.autoplay !== "1") video.pause();
      else video.play().catch(() => {});
    };
    motion.addEventListener("change", playback);
    playback();
  });
})();
