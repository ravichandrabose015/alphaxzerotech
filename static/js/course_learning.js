document.addEventListener("DOMContentLoaded", () => {
  const shell = document.querySelector(".course-shell");
  const lessonPage = document.querySelector(".lesson-page");
  const root = shell || lessonPage;
  if (!root) return;
  const course = root.dataset.course;
  const storageKey = `alphax-course-progress:${course}`;
  const completed = new Set(JSON.parse(localStorage.getItem(storageKey) || "[]"));
  const chapterNodes = [...document.querySelectorAll("[data-lesson-key], [data-outline-lesson]")];

  const updateProgress = () => {
    chapterNodes.forEach((node) => node.classList.toggle("complete", completed.has(node.dataset.lessonKey)));
    const uniqueKeys = new Set(chapterNodes.map((node) => node.dataset.lessonKey || node.dataset.outlineLesson));
    const total = uniqueKeys.size || 1;
    const percent = Math.round((completed.size / total) * 100);
    const ring = document.querySelector(".progress-ring");
    if (ring) {
      ring.style.setProperty("--progress", percent);
      ring.querySelector("strong").textContent = `${percent}%`;
    }
    const count = document.querySelector(".completed-count");
    if (count) count.textContent = completed.size;
    const lessonPercent = document.querySelector(".lesson-progress-percent");
    if (lessonPercent) lessonPercent.textContent = `${percent}%`;
    const lessonLine = document.querySelector(".lesson-progress-line i");
    if (lessonLine) lessonLine.style.width = `${percent}%`;
    chapterNodes.forEach((node) => {
      const key = node.dataset.lessonKey || node.dataset.outlineLesson;
      node.classList.toggle("complete", completed.has(key));
    });
  };

  document.querySelectorAll("[data-course-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll("[data-course-tab]").forEach((tab) => tab.classList.toggle("active", tab === button));
      document.querySelectorAll("[data-course-view]").forEach((view) => view.classList.toggle("active", view.dataset.courseView === button.dataset.courseTab));
      history.replaceState(null, "", `#${button.dataset.courseTab}`);
    });
  });

  const initialTab = location.hash.replace("#", "");
  const initialButton = document.querySelector(`[data-course-tab="${initialTab}"]`);
  if (initialButton) initialButton.click();

  document.querySelector(".continue-course")?.addEventListener("click", () => {
    const next = chapterNodes.find((node) => !completed.has(node.dataset.lessonKey));
    next?.closest("a")?.click();
  });
  const completeButtons = [...document.querySelectorAll(".mark-lesson-complete")];
  if (completeButtons.length && lessonPage) {
    const current = lessonPage.dataset.currentLesson;
    const refreshButton = () => {
      const done = completed.has(current);
      completeButtons.forEach((button) => {
        button.classList.toggle("complete", done);
        button.textContent = button.classList.contains("lesson-header-complete")
          ? (done ? "✓" : "○")
          : (done ? "Lesson completed ✓" : "Mark lesson complete ✓");
      });
    };
    completeButtons.forEach((button) => {
      button.addEventListener("click", () => {
        if (completed.has(current)) completed.delete(current); else completed.add(current);
        localStorage.setItem(storageKey, JSON.stringify([...completed]));
        refreshButton();
        updateProgress();
      });
    });
    refreshButton();
  }
  document.querySelectorAll(".copy-lesson-code").forEach((button) => {
    button.addEventListener("click", async () => {
      const code = button.closest(".lesson-code")?.querySelector("code")?.textContent || "";
      if (!code) return;
      try {
        await navigator.clipboard.writeText(code);
        button.textContent = "Copied ✓";
        window.setTimeout(() => { button.textContent = "Copy"; }, 1600);
      } catch {
        button.textContent = "Select code";
      }
    });
  });
  updateProgress();
});
