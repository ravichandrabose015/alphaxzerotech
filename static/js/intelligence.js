(() => {
  const map = document.querySelector("[data-cross-border-map]");
  if (map) {
    const layer = map.querySelector("[data-map-layer]");
    function showMapLayer() {
      const external = layer.value === "csis";
      map.querySelectorAll("[data-csis-layer]").forEach((part) => part.toggleAttribute("hidden", !external));
      map.querySelectorAll("[data-archive-layer]").forEach((part) => part.toggleAttribute("hidden", external));
    }
    layer.addEventListener("change", showMapLayer);
    showMapLayer();
    map.querySelectorAll("[data-incident-pin]").forEach((pin) => {
      pin.addEventListener("click", () => {
        const details = document.getElementById(pin.getAttribute("href").slice(1));
        details.open = true;
        details.querySelector("summary").focus({ preventScroll: true });
      });
    });
    const picker = map.querySelector("[data-map-picker]");
    const evidence = map.querySelector("[data-map-evidence]");
    picker.addEventListener("change", () => {
      const selection = picker.value;
      map.querySelectorAll("[data-map-route]").forEach(route => {
        route.toggleAttribute("hidden", selection !== "all" && route.dataset.mapRoute !== selection);
      });
      if (selection !== "all") evidence.open = selection !== "none";
    });

    const entries = JSON.parse(map.querySelector("[data-csis-map-entries]").textContent);
    const browser = map.querySelector("[data-csis-browser]");
    const country = map.querySelector("[data-map-country]");
    const previous = browser.querySelector("[data-map-previous]");
    const next = browser.querySelector("[data-map-next]");
    const pageSize = 20;
    let page = 0;

    function renderEntries() {
      const selected = country.value;
      const matching = entries.map((entry, index) => [index + 1, ...entry])
        .filter(([, , , locations]) => !selected || (selected === "unlocated" ? !locations.length : locations.includes(selected)));
      const pages = Math.max(1, Math.ceil(matching.length / pageSize));
      page = Math.min(page, pages - 1);
      const list = browser.querySelector("[data-map-entries]");
      list.replaceChildren(...matching.slice(page * pageSize, (page + 1) * pageSize).map(([index, month, pdfPage, locations]) => {
        const item = document.createElement("li");
        const link = document.createElement("a");
        const url = new URL(browser.dataset.pdf);
        url.hash = `page=${pdfPage}`;
        link.href = url.href;
        link.rel = "noopener noreferrer";
        link.textContent = `Entry ${index} · ${month} · PDF page ${pdfPage}`;
        item.append(link, document.createTextNode(` · ${locations.join(", ") || "Location unspecified"}`));
        return item;
      }));
      browser.querySelector("[data-map-total]").textContent = `Browse ${matching.length.toLocaleString("en-US")} CSIS entries`;
      browser.querySelector("[data-map-page]").textContent = `Page ${page + 1} of ${pages}`;
      previous.disabled = page === 0;
      next.disabled = page + 1 >= pages;
      map.querySelectorAll("[data-map-cluster]").forEach(pin => pin.classList.toggle("is-selected", pin.dataset.mapCluster === selected));
    }

    country.addEventListener("change", () => { page = 0; browser.open = true; renderEntries(); });
    previous.addEventListener("click", () => { page--; renderEntries(); });
    next.addEventListener("click", () => { page++; renderEntries(); });
    map.querySelectorAll("[data-map-cluster]").forEach(pin => pin.addEventListener("click", () => {
      country.value = pin.dataset.mapCluster;
      country.dispatchEvent(new Event("change"));
    }));
    renderEntries();
  }
  const chart = document.querySelector("[data-intel-chart]");
  if (!chart) return;
  const archive = JSON.parse(chart.querySelector("[data-points]").textContent);
  const snapshot = chart.querySelector("[data-csis]");
  const csis = snapshot ? JSON.parse(snapshot.textContent) : null;
  const source = chart.querySelector("[data-chart-source]");
  let datasets = archive;
  let external = false;
  const mode = chart.querySelector("[data-view]");
  const plot = chart.querySelector("[data-plot]");
  const fullscreen = chart.querySelector("[data-fullscreen]");
  const labels = new Map([
    ["year-donut", ["year", "Year"]],
    ["bar", ["year", "Year"]], ["line", ["year", "Year"]], ["area", ["year", "Year"]],
    ["category", ["category", "Category"]], ["severity", ["severity", "Severity"]],
    ["heatmap", ["month", "Month"]], ["geography", ["region", "Region"]], ["timeline", ["year", "Year"]],
  ]);
  const categoryLabels = new Map([...document.querySelectorAll("select[name='category'] option")]
    .map(option => [option.value, option.textContent]));
  const palette = ["#1a593c", "#40815c", "#8fc89c", "#c7ebba", "#5b967b", "#98bda8"];

  function element(tag, label, attributes = {}) {
    const node = document.createElement(tag);
    if (label !== undefined) node.textContent = label;
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  }

  function svgElement(tag, attributes) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  }

  function addColumns() {
    const yearly = new Map(datasets.year.map(([year, count]) => [Number(year), count]));
    const selected = external ? 0 : Number(chart.dataset.filterYear);
    const from = external ? csis.start_year : selected || Number(chart.dataset.startYear);
    const to = external ? csis.end_year : selected || Number(chart.dataset.currentYear);
    if (from > to) return;
    const years = Array.from({length: to - from + 1}, (_, index) => from + index);
    const width = Math.max(480, 48 + years.length * 29);
    const cell = (width - 48) / years.length;
    const peak = Math.max(...yearly.values());
    const step = Math.max(1, Math.ceil(peak / 4));
    const maximum = step * Math.ceil(peak / step);
    const svg = svgElement("svg", {viewBox: `0 0 ${width} 224`, class: "intel-column-chart"});
    for (let count = 0; count <= maximum; count += step) {
      const y = 183 - count / maximum * 157;
      svg.append(svgElement("line", {x1: 35, x2: width - 6, y1: y, y2: y, stroke: "#d4ded8"}));
      const tick = svgElement("text", {x: 29, y: y + 3, "text-anchor": "end", fill: "#527064", "font-size": 10});
      tick.textContent = count;
      svg.append(tick);
    }
    years.forEach((year, index) => {
      const x = 37 + index * cell + cell / 2;
      const count = yearly.get(year);
      if (count) {
        const height = count / maximum * 157;
        const barWidth = Math.min(cell * .7, 42);
        const bar = svgElement("rect", {x: x - barWidth / 2, y: 183 - height, width: barWidth,
          height, rx: 3, class: "intel-year-bar", "data-bar-year": year});
        const tooltip = svgElement("title", {});
        tooltip.textContent = `${year}: ${count} ${external ? "CSIS timeline entries" : "published records"}`;
        bar.append(tooltip);
        svg.append(bar);
        const value = svgElement("text", {x, y: 177 - height, "text-anchor": "middle", fill: "#235740", "font-size": 11});
        value.textContent = count;
        svg.append(value);
      }
      const label = svgElement("text", {x, y: 203, "text-anchor": "middle", fill: "#38594c", "font-size": 10});
      label.textContent = year;
      svg.append(label);
    });
    const scroll = element("div", undefined, {class: "intel-chart-scroll"});
    scroll.append(svg);
    plot.append(scroll);
  }

  const breakdown = chart.querySelector("[data-year-detail]");
  const yearPicker = chart.querySelector("[data-year]");
  function yearLabel(year) {
    if (external) return Number(year) === csis.end_year ? `${year} (partial)` : year;
    return year === chart.dataset.currentYear ? `${year} (YTD)` : year;
  }

  function showYear() {
    const year = yearPicker.value;
    const point = datasets.year.find(item => item[0] === year);
    if (!point) return;
    const total = point[1];
    const unit = external ? (total === 1 ? "CSIS timeline entry" : "CSIS timeline entries") : (total === 1 ? "published record" : "published records");
    breakdown.querySelector("[data-year-heading]").textContent = `${yearPicker.selectedOptions[0].textContent} · ${total} ${unit}`;
    breakdown.querySelector("[data-year-categories]").replaceChildren(...(datasets.yearCategories?.[year] || []).map(([category, count]) => {
      const row = element("li");
      row.append(element("span", categoryLabels.get(category) || category),
        element("meter", undefined, {min: 0, max: total, value: count, "aria-label": categoryLabels.get(category) || category}),
        element("strong", count));
      return row;
    }));
    plot.querySelectorAll("[data-bar-year]").forEach(bar => bar.classList.toggle("is-selected", bar.dataset.barYear === year));
    plot.querySelectorAll("[data-donut-year]").forEach(button => button.setAttribute("aria-pressed", button.dataset.donutYear === year));
    const link = breakdown.querySelector("[data-year-link]");
    if (external) {
      link.href = csis.pdf;
      link.textContent = "Open the CSIS source timeline";
    } else {
      const url = new URL(window.location.href);
      url.searchParams.set("year", year);
      url.searchParams.delete("page");
      url.hash = "analytics";
      link.href = url.href;
      link.textContent = "View matching records for this year";
    }
  }

  function addTrend(points, area, maximum) {
    const years = points.map(point => Number.parseInt(point[0], 10));
    const yearSpan = Math.max(1, years.at(-1) - years[0]);
    const line = points.map(([label, count], index) => [
      points.length === 1 ? 210 : 14 + (years[index] - years[0]) / yearSpan * 392,
      145 - count / maximum * 121,
      `${label}: ${count}`,
    ]);
    const svg = svgElement("svg", {viewBox: "0 0 420 153"});
    svg.append(svgElement("line", {x1: 10, x2: 410, y1: 145, y2: 145, stroke: "#a8b9ad"}));
    if (line.length > 1) {
      const coordinates = line.map(([x, y]) => `${x},${y}`).join(" ");
      if (area) {
        const polygon = `${line[0][0]},145 ${coordinates} ${line.at(-1)[0]},145`;
        svg.append(svgElement("polygon", {points: polygon, fill: "#c7ebba", opacity: .7}));
      }
      svg.append(svgElement("polyline", {points: coordinates, fill: "none", stroke: "#27724b", "stroke-width": 2, "stroke-dasharray": "5 2"}));
    }
    for (const [x, y, value] of line) {
      const marker = svgElement("circle", {cx: x, cy: y, r: 4, fill: "#195633"});
      const title = svgElement("title", {});
      title.textContent = value;
      marker.append(title);
      svg.append(marker);
    }
    plot.append(svg);
  }

  function addDonut(points, yearly) {
    const total = points.reduce((sum, [,count]) => sum + count, 0);
    let complete = 0;
    const legend = element("ul");
    const segments = points.map(([label, count], index) => {
      const color = yearly ? `hsl(${(index * 137.508 + 126) % 360} 40% 43%)` : palette[index % palette.length];
      const start = complete;
      complete += count / total * 100;
      const swatch = element("span", undefined, {style: `background:${color}`});
      const item = element("li");
      const value = `${label} · ${count}`;
      if (yearly) {
        const button = element("button", undefined, {type: "button", "data-donut-year": datasets.year[index][0]});
        button.append(swatch, value);
        button.addEventListener("click", () => { yearPicker.value = button.dataset.donutYear; showYear(); });
        item.append(button);
      } else item.append(swatch, value);
      legend.append(item);
      return `${color} ${start}% ${complete}%`;
    });
    const donut = element("div", undefined, {class: "intel-donut"});
    const ring = element("div", undefined, {class: "intel-donut-ring", "aria-hidden": true});
    ring.append(element("div", undefined, {class: "intel-donut-slices", style: `background:conic-gradient(${segments.join(",")})`}),
      element("strong", total.toLocaleString("en-US")));
    donut.append(ring, legend);
    plot.append(donut);
  }

  function draw() {
    const [dataset] = labels.get(mode.value);
    const points = datasets[dataset].map(([label, count]) => [
      dataset === "year" ? yearLabel(label)
        : dataset === "category" ? categoryLabels.get(label) || label : label, count,
    ]);
    plot.replaceChildren();
    if (!points.length) {
      plot.append(element("p", "No documented values for this view."));
      return;
    }
    const maximum = Math.max(...points.map(([, value]) => value));
    if (mode.value === "bar") {
      addColumns();
    } else if (mode.value === "line" || mode.value === "area") {
      addTrend(points, mode.value === "area", maximum);
    } else if (mode.value === "category" || mode.value === "year-donut") {
      addDonut(points, mode.value === "year-donut");
    } else if (mode.value === "heatmap" || mode.value === "timeline") {
      const grid = element("div", undefined, {class: mode.value === "timeline" ? "intel-timeline" : "intel-heatmap"});
      grid.append(...points.map(([label, value]) => element("span", `${label} · ${value}`, {
        title: `${label}: ${value} published records`,
        style: `--density:${Math.round(value / maximum * 65)}%`,
      })));
      plot.append(grid);
    } else {
      const bars = element("div", undefined, {class: "intel-bars"});
      for (const [label, value] of points) {
        bars.append(element("span", label), element("meter", undefined, {min: 0, max: maximum, value, title: `${label}: ${value}`}), element("strong", value));
      }
      plot.append(bars);
    }
  }

  function showSource() {
    external = source?.value === "csis";
    datasets = external ? {year: csis.year} : archive;
    for (const option of mode.options) {
      option.disabled = external && labels.get(option.value)[0] !== "year";
      option.hidden = option.disabled;
    }
    if (mode.selectedOptions[0]?.disabled || mode.selectedIndex < 0) {
      mode.value = [...mode.options].find(option => !option.disabled).value;
    }
    if (source) {
      chart.querySelector("[data-csis-context]").hidden = !external;
      chart.querySelector("[data-archive-context]").hidden = external;
    }
    const years = [...datasets.year].reverse();
    yearPicker.replaceChildren(...years.map(([year]) => element("option", yearLabel(year), {value: year})));
    breakdown.hidden = !years.length;
    draw();
    showYear();
  }

  yearPicker.addEventListener("change", showYear);
  source?.addEventListener("change", showSource);
  mode.addEventListener("change", () => { draw(); showYear(); });
  showSource();
  if (document.fullscreenEnabled) {
    fullscreen.hidden = false;
    fullscreen.addEventListener("click", async () => {
      try {
        if (document.fullscreenElement === chart) await document.exitFullscreen();
        else await chart.requestFullscreen();
      } catch {
        fullscreen.hidden = true;
      }
    });
    document.addEventListener("fullscreenchange", () => {
      fullscreen.textContent = document.fullscreenElement === chart ? "Exit fullscreen" : "Fullscreen";
    });
  }
})();
