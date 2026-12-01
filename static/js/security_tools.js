const directoryFilters = document.querySelector(".st-filters");
const directoryResults = document.querySelector(".st-results");

if (directoryFilters && directoryResults) {
  const resultCount = directoryResults.textContent;

  directoryFilters.addEventListener("submit", () => {
    directoryResults.textContent = "Loading results…";
  });

  window.addEventListener("pageshow", () => {
    directoryResults.textContent = resultCount;
  });
}
