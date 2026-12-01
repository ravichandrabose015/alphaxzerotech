document.querySelectorAll("[data-copy-link]").forEach((button) => {
  button.addEventListener("click", async () => {
    const message = button.parentElement.querySelector("[role=status]");
    try {
      await navigator.clipboard.writeText(button.dataset.copyLink);
      message.textContent = "Link copied.";
    } catch {
      message.textContent = button.dataset.copyLink;
    }
  });
});

const reading = document.querySelector("[data-editorial-reading]");
const progress = document.querySelector(".insights-progress");
if (reading && progress) {
  progress.hidden = false;
  const updateProgress = () => {
    const bounds = reading.getBoundingClientRect();
    const travel = Math.max(bounds.height - innerHeight, 1);
    progress.value = Math.max(0, Math.min(100, -bounds.top / travel * 100));
  };
  window.addEventListener("scroll", updateProgress, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();
}

for (const block of document.querySelectorAll(".editorial-rich pre code")) {
  const keywords = /\b(?:let|const|function|return|async|await|class|def|import|from|for|if|else|try|except|SELECT|WHERE|FROM|JOIN)\b/g;
  const original = block.textContent;
  let offset = 0;
  const nodes = [];
  for (const match of original.matchAll(keywords)) {
    const keyword = document.createElement("span");
    keyword.className = "insights-code-keyword";
    keyword.textContent = match[0];
    nodes.push(document.createTextNode(original.slice(offset, match.index)), keyword);
    offset = match.index + match[0].length;
  }
  nodes.push(document.createTextNode(original.slice(offset)));
  block.replaceChildren(...nodes);
}
