(() => {
    "use strict";

    const studio = document.getElementById("training-studio");
    if (!studio) return;
    const form = studio.closest("form");
    const initial = JSON.parse(document.getElementById("training-studio-data").textContent);
    const moduleList = studio.querySelector("#studio-modules");
    const payload = studio.querySelector("[name=training_studio]");
    const types = {
        heading: "Heading", text: "Text", list: "List", code: "Code",
        output: "Program output", image: "Image / diagram", video: "Demo video", link: "Link",
    };
    const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)),
        (byte) => byte.toString(16).padStart(2, "0")).join("");

    function element(tag, attributes = {}, ...children) {
        const node = document.createElement(tag);
        for (const [name, value] of Object.entries(attributes)) node[name] = value;
        node.append(...children);
        return node;
    }

    function button(text, action, label = text) {
        const node = element("button", { type: "button", textContent: text, title: label });
        node.setAttribute("aria-label", label);
        node.addEventListener("click", action);
        return node;
    }

    function field(label, key, value, options = {}) {
        const input = element(options.multiline ? "textarea" : "input", {
            value: typeof value === "string" ? value : "",
            maxLength: options.maxLength || 220,
            required: Boolean(options.required),
        });
        input.dataset.field = key;
        if (options.multiline) input.rows = options.rows || 4;
        if (options.url) input.type = "url";
        if (options.code) input.className = "studio-code-field";
        return element("label", {}, label, input);
    }

    function controls(item, type) {
        const actions = element("div", { className: "studio-actions" });
        actions.append(
            button("↑", () => {
                item.previousElementSibling?.before(item);
            }, "Move " + type + " up"),
            button("↓", () => {
                item.nextElementSibling?.after(item);
            }, "Move " + type + " down"),
            button("Delete", () => {
                if (confirm("Delete this " + type + "? Save the course to apply the change.")) {
                    item.remove();
                }
            }, "Delete " + type)
        );
        return actions;
    }

    function addItem(list, create, data) {
        const item = create(data);
        list.append(item);
        if (item instanceof HTMLDetailsElement) item.open = true;
        item.querySelector("input, textarea, select")?.focus();
    }

    function panel(type, title, identifier = "") {
        const row = element("details", { className: "studio-panel studio-" + type });
        row.dataset.node = type;
        if (identifier) row.dataset.id = identifier;
        const summary = element("summary", {}, element("span", { textContent: type }), title || "New " + type);
        const body = element("div", { className: "studio-panel-body" });
        row.append(summary, body);
        return { row, summary, body };
    }

    function titleFields(summary, record, duration) {
        const title = field("Title", "title", record.title, { required: true });
        title.lastElementChild.addEventListener("input", (event) => {
            summary.lastChild.textContent = event.target.value || "Untitled";
        });
        const fields = element("div", { className: "studio-fields" }, title);
        if (duration) fields.append(field("Duration", "duration", record.duration, { maxLength: 80 }));
        return fields;
    }

    function block(record) {
        const type = Object.hasOwn(types, record.type) ? record.type : "text";
        const row = element("section", { className: "studio-block" });
        row.dataset.node = "block";
        row.dataset.id = record.id || newId();
        row.dataset.type = type;
        row.append(element("div", { className: "studio-row" },
            element("strong", { textContent: types[type] }), controls(row, "block")));
        if (type === "image" || type === "video") {
            const chosen = initial.media[row.dataset.id];
            const upload = element("input", {
                type: "file",
                name: "studio_media_" + row.dataset.id,
                accept: type === "image" ? ".png,.jpg,.jpeg,.webp,.gif" : ".mp4,.webm,.mov,.m4v",
                required: !chosen,
            });
            row.append(element("label", {}, chosen ? "Replace file" : "Upload file", upload));
            if (chosen) row.append(element("small", { textContent: "Current file: " + chosen }));
            row.append(field("Caption", "caption", record.caption, { maxLength: 420 }));
            return row;
        }
        if (type === "code") row.append(field("Language", "language", record.language || "C", { maxLength: 40 }));
        if (type === "link") row.append(field("Link text", "caption", record.caption, { maxLength: 420 }));
        const label = { code: "Source code", output: "Expected output", list: "One item per line", link: "URL" };
        row.append(field(label[type] || types[type], "content", record.content, {
            multiline: type !== "heading" && type !== "link",
            required: true,
            code: type === "code" || type === "output",
            url: type === "link",
            maxLength: type === "heading" ? 220 : 50000,
            rows: type === "code" ? 7 : 4,
        }));
        return row;
    }

    function childrenOf(record, key) {
        return Array.isArray(record[key]) ? record[key].filter((item) => item && typeof item === "object") : [];
    }

    function lesson(record) {
        const { row, summary, body } = panel("lesson", record.title, record.slug || newId());
        const blocks = element("div", { className: "studio-stack" }, ...childrenOf(record, "blocks").map(block));
        const select = element("select");
        select.setAttribute("aria-label", "New block type");
        for (const [value, textContent] of Object.entries(types)) {
            select.append(element("option", { value, textContent }));
        }
        body.append(titleFields(summary, record, true), controls(row, "lesson"), blocks,
            element("div", { className: "studio-row studio-add" }, select,
                button("Add block", () => addItem(blocks, block, { type: select.value }))));
        return row;
    }

    function chapter(record) {
        const { row, summary, body } = panel("chapter", record.title);
        const lessons = element("div", { className: "studio-stack" }, ...childrenOf(record, "lessons").map(lesson));
        body.append(titleFields(summary, record, false), controls(row, "chapter"), lessons,
            element("div", { className: "studio-add" }, button("Add lesson", () => addItem(lessons, lesson, {}))));
        return row;
    }

    function modulePanel(record) {
        const { row, summary, body } = panel("module", record.title, record.slug || newId());
        const chapters = element("div", { className: "studio-stack" }, ...childrenOf(record, "chapters").map(chapter));
        body.append(titleFields(summary, record, true), controls(row, "module"), chapters,
            element("div", { className: "studio-add" }, button("Add chapter", () => addItem(chapters, chapter, {}))));
        return row;
    }

    function valuesOf(item) {
        const values = {};
        for (const input of item.querySelectorAll("[data-field]")) {
            if (input.closest("[data-node]") === item) values[input.dataset.field] = input.value;
        }
        return values;
    }

    function nested(item, selector, convert) {
        return Array.from(item.querySelectorAll(selector), convert);
    }

    let modules = initial.modules;
    if (initial.invalid_draft) {
        const draft = JSON.parse(initial.invalid_draft);
        modules = draft.filter((record) => record && typeof record === "object");
    }
    moduleList.append(...modules.map(modulePanel));
    for (const type of ["module", "chapter", "lesson"]) {
        studio.querySelector('details[data-node="' + type + '"]')?.setAttribute("open", "");
    }
    studio.querySelector("#studio-add-module").addEventListener("click", () => addItem(moduleList, modulePanel, {}));
    form.addEventListener("invalid", (event) => {
        let details = event.target.closest("details");
        while (details && studio.contains(details)) {
            details.open = true;
            details = details.parentElement.closest("details");
        }
    }, true);
    form.addEventListener("submit", () => {
        payload.value = JSON.stringify(nested(moduleList, "[data-node=module]", (module) => ({
            ...valuesOf(module),
            slug: module.dataset.id,
            chapters: nested(module, "[data-node=chapter]", (chapter) => ({
                ...valuesOf(chapter),
                lessons: nested(chapter, "[data-node=lesson]", (lesson) => ({
                    ...valuesOf(lesson),
                    slug: lesson.dataset.id,
                    blocks: nested(lesson, "[data-node=block]", (block) => ({
                        ...valuesOf(block), id: block.dataset.id, type: block.dataset.type,
                    })),
                })),
            })),
        })));
        payload.disabled = false;
    });
    studio.hidden = false;
    document.querySelector("[data-legacy-curriculum]")?.setAttribute("hidden", "");
})();
