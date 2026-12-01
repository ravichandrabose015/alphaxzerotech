const add = document.querySelector("[data-add-social]");
const list = document.querySelector("[data-extra-social-list]");
const template = document.querySelector("[data-extra-social-template]");

add?.addEventListener("click", () => {
  if (list.children.length >= 12) return;
  const entry = template.content.cloneNode(true);
  const name = entry.querySelector("input");
  list.append(entry);
  name.focus();
});

list?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-social]");
  if (!button) return;
  button.closest("[data-extra-social]").remove();
  add.focus();
});
