document.querySelectorAll("[data-block-editor]").forEach((editor) => {
  const list = editor.querySelector("[data-block-list]");
  const template = editor.querySelector("template");
  const marks = {bold: ["**", "**"], italic: ["*", "*"], code: ["`", "`"], heading: ["\n\n## ", "\n\n"], list: ["\n- ", ""]};
  editor.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const block = button.closest("[data-block]");
    switch (button.dataset.blockAction) {
      case "add": {
        list.append(template.content.cloneNode(true));
        list.lastElementChild.querySelector("select").focus();
        break;
      }
      case "remove":
        if (window.confirm("Remove this section from the draft?")) block.remove();
        break;
      case "duplicate": {
        const copy = block.cloneNode(true);
        const original = block.querySelectorAll("input,select,textarea");
        copy.querySelectorAll("input,select,textarea").forEach((input, index) => { input.value = original[index].value; });
        block.after(copy);
        copy.querySelector("select").focus();
        updateMedia(copy);
        break;
      }
      case "up":
        block.previousElementSibling?.before(block);
        button.focus();
        break;
      case "down":
        block.nextElementSibling?.after(block);
        button.focus();
        break;
    }
    if (button.dataset.mark) {
      const body = block.querySelector("textarea");
      const [before, after] = marks[button.dataset.mark];
      const selected = body.value.slice(body.selectionStart, body.selectionEnd);
      body.setRangeText(before + selected + after, body.selectionStart, body.selectionEnd, "select");
      body.focus();
    }
  });
  editor.addEventListener("input", (event) => {
    if (!["block_heading", "block_kind"].includes(event.target.name)) return;
    const block = event.target.closest("[data-block]");
    block.querySelector("[data-block-title]").textContent = block.querySelector("[name=block_heading]").value ||
      block.querySelector("[name=block_kind]").value;
  });
});

function updateMedia(root) {
  root.querySelectorAll("[data-media-field]").forEach((select) => {
    const preview = select.parentElement.querySelector("[data-media-preview]");
    preview.hidden = !Number(select.value);
    if (!preview.hidden) preview.href = select.dataset.previewBase.replace("/0/preview", "/" + select.value + "/preview");
  });
}

document.addEventListener("change", (event) => {
  if (event.target.matches("[data-media-field]")) updateMedia(event.target.parentElement);
});
updateMedia(document);
