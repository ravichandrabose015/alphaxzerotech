(() => {
  const form = document.querySelector("[data-media-editor]");
  const preview = document.querySelector("[data-media-preview]");
  if (!form || !preview) return;
  const status = form.querySelector("[data-preview-status]");
  const picker = form.querySelector("[data-icon-color]");
  let request;
  let objectUrl;
  let timer;

  async function render() {
    request?.abort();
    request = new AbortController();
    const data = new FormData(form);
    data.set("operation", "preview");
    status.textContent = "Updating preview…";
    try {
      const response = await fetch(form.action, { method: "POST", body: data, signal: request.signal });
      if (!response.ok) throw new Error("The preview could not be updated. Check the values and file format.");
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = URL.createObjectURL(await response.blob());
      preview.src = objectUrl;
      preview.style.objectFit = form.elements.fit.value === "original" ? "none" : form.elements.fit.value;
      preview.style.objectPosition = `${form.elements.x.value}% ${form.elements.y.value}%`;
      if (preview instanceof HTMLVideoElement) {
        preview.playbackRate = Number(form.elements.speed.value) || 1;
        preview.loop = form.elements.loop.value === "1";
      }
      status.textContent = "Preview updated";
    } catch (error) {
      if (error.name !== "AbortError") status.textContent = error.message;
    }
  }

  function schedule() {
    window.clearTimeout(timer);
    request?.abort();
    timer = window.setTimeout(render, 400);
  }

  form.addEventListener("change", event => {
    if (event.target === picker) form.elements.color.value = picker.value;
    if (["file","width","height","quality","rotation","ratio","crop_x","crop_y","crop_w","crop_h",
         "fit","x","y","color","speed","loop"].includes(event.target.name) || event.target === picker) schedule();
  });
  form.addEventListener("reset", schedule);
})();
