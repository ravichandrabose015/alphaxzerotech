document.querySelectorAll("[data-about-cards]").forEach((group) => {
  const list = group.querySelector("[data-about-list]");
  const template = group.querySelector("template");
  group.addEventListener("click", (event) => {
    const control = event.target.closest("[data-card-action]");
    if (!control) return;
    const card = control.closest("[data-about-card]");
    switch (control.dataset.cardAction) {
      case "add": {
        if (list.children.length >= 30) return;
        const entry = template.content.cloneNode(true);
        const title = entry.querySelector("input");
        list.append(entry);
        title.focus();
        break;
      }
      case "remove":
        if (window.confirm("Remove this card when you publish?")) {
          card.remove();
          group.querySelector('[data-card-action="add"]').focus();
        }
        break;
      case "up":
        card.previousElementSibling?.before(card);
        control.focus();
        break;
      case "down":
        card.nextElementSibling?.after(card);
        control.focus();
        break;
    }
  });
});

const portraitAction = document.querySelector("[name=portrait_action]");
const portraitFile = document.querySelector("[name=portrait_upload]");
const libraryImage = document.querySelector("[name=portrait_asset]");
portraitFile?.addEventListener("change", () => {
  if (portraitFile.files.length) portraitAction.value = "upload";
});
libraryImage?.addEventListener("change", () => {
  if (libraryImage.value) portraitAction.value = "select";
});

document.querySelectorAll("[data-about-clear]").forEach((button) => {
  button.addEventListener("click", () => {
    if (!window.confirm("Clear this section when you publish?")) return;
    const section = button.closest("[data-about-section]");
    for (const input of section.querySelectorAll("input, textarea")) {
      if (input.type === "checkbox") input.checked = false;
      else input.value = "";
    }
    section.querySelector("[data-about-list]")?.replaceChildren();
  });
});
