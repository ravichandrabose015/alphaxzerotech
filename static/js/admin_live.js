document.querySelectorAll("[data-live-order]").forEach((form) => {
  const list = form.querySelector("[data-live-list]");
  let dragged = null;

  list.addEventListener("dragstart", (event) => {
    dragged = event.target.closest('li[draggable="true"]');
    if (dragged) event.dataTransfer.setData("text/plain", dragged.dataset.liveId);
  });
  list.addEventListener("dragover", (event) => {
    if (dragged && event.target.closest("li[data-live-id]")) event.preventDefault();
  });
  list.addEventListener("drop", (event) => {
    const target = event.target.closest("li[data-live-id]");
    if (!dragged || !target || target === dragged) return;
    event.preventDefault();
    if (event.clientY > target.getBoundingClientRect().top + target.offsetHeight / 2) target.after(dragged);
    else target.before(dragged);
  });
  list.addEventListener("dragend", () => { dragged = null; });
  list.addEventListener("click", (event) => {
    const button = event.target.closest("[data-move]");
    if (!button) return;
    const row = button.closest("li");
    if (button.dataset.move === "-1") row.previousElementSibling?.before(row);
    else row.nextElementSibling?.after(row);
    button.focus();
  });
  form.addEventListener("submit", () => {
    form.elements.order.value = Array.from(list.querySelectorAll("[data-live-id]"), (row) => row.dataset.liveId).join(",");
  });
});
