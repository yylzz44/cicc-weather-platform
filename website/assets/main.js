// 前端增强：所有模块都基于静态HTML和REPORT_DATA_JSON渐进增强，单个模块失败不影响其他内容。
document.addEventListener("DOMContentLoaded", () => {
  document.body.dataset.ready = "true";
  const reportData = readReportData();
  const reduceMotion = prefersReducedMotion();

  safeInit("页面进入", () => initPageMotion(reduceMotion));
  safeInit("Header滚动状态", initHeaderScrollState);
  safeInit("模块滚动显现", () => initSectionReveal(reduceMotion));
  safeInit("核心数字动画", () => initCountUp(reduceMotion));
  safeInit("移动导航", initNavigation);
  safeInitAsync("地图风险标记", () => initRiskMap(reportData)).then(() => {
    safeInit("地图筛选", initMapFilters);
    safeInit("地图标记动效", () => initEnhancedMapMotion(reduceMotion));
  });
  safeInit("未来10天趋势图", () => {
    initForecastTrend(reportData);
    initForecastAnimation(reduceMotion);
  });
  safeInit("区县筛选", () => initDistrictFilters(reportData));
  safeInit("防灾指引切换", initGuidanceTabs);
});

function safeInit(moduleName, initializer) {
  try {
    initializer();
  } catch (error) {
    console.error(`${moduleName}初始化失败：`, error);
  }
}

async function safeInitAsync(moduleName, initializer) {
  try {
    await initializer();
  } catch (error) {
    console.error(`${moduleName}初始化失败：`, error);
  }
}

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function initPageMotion(reduceMotion) {
  if (reduceMotion) {
    document.body.dataset.motion = "reduced";
    return;
  }
  window.requestAnimationFrame(() => {
    document.body.classList.add("motion-ready");
  });
}

function initHeaderScrollState() {
  const header = document.querySelector(".site-shell-header, .report-site-nav-shell");
  if (!header || header.dataset.scrollMotionBound === "true") return;

  header.dataset.scrollMotionBound = "true";
  let framePending = false;

  const update = () => {
    header.dataset.scrolled = String(window.scrollY > 24);
    framePending = false;
  };
  const requestUpdate = () => {
    if (framePending) return;
    framePending = true;
    window.requestAnimationFrame(update);
  };

  update();
  window.addEventListener("scroll", requestUpdate, { passive: true });
}

function initSectionReveal(reduceMotion) {
  const sections = Array.from(
    document.querySelectorAll(
      "main > section:not(.report-hero), main > .main-modules > section, main > .archive-list",
    ),
  );
  if (!sections.length) return;

  if (reduceMotion || !("IntersectionObserver" in window)) {
    sections.forEach((section) => {
      section.dataset.revealState = "complete";
    });
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-revealed");
        entry.target.dataset.revealState = "complete";
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -8%", threshold: 0.08 },
  );

  sections.forEach((section) => {
    if (section.dataset.revealState) return;
    section.classList.add("motion-reveal");
    section.dataset.revealState = "pending";
    observer.observe(section);
  });
}

function initCountUp(reduceMotion) {
  const candidates = Array.from(
    document.querySelectorAll(".metric-value, .district-overview strong"),
  ).filter((element) => /^-?\d+(?:\.\d+)?$/.test(element.textContent.trim()));
  if (!candidates.length || reduceMotion) return;

  const run = (element) => {
    if (element.dataset.countComplete === "true") return;
    const finalText = element.textContent.trim();
    const target = Number(finalText);
    if (!Number.isFinite(target)) return;
    if (prefersReducedMotion()) {
      element.textContent = finalText;
      return;
    }
    const decimals = finalText.includes(".") ? finalText.split(".")[1].length : 0;
    const start = target >= 20 ? target * 0.72 : 0;
    const duration = 760;
    const startedAt = performance.now();

    element.setAttribute("aria-label", finalText);
    element.dataset.countComplete = "true";

    const draw = (now) => {
      if (prefersReducedMotion()) {
        element.textContent = finalText;
        return;
      }
      const progress = Math.min((now - startedAt) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = (start + (target - start) * eased).toFixed(decimals);
      if (progress < 1) {
        window.requestAnimationFrame(draw);
      } else {
        element.textContent = finalText;
      }
    };
    window.requestAnimationFrame(draw);
  };

  if (!("IntersectionObserver" in window)) {
    candidates.forEach(run);
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        run(entry.target);
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -10%", threshold: 0.35 },
  );
  candidates.forEach((element) => observer.observe(element));
}

function initEnhancedMapMotion(reduceMotion) {
  const stage = document.querySelector("#chongqing-risk-map");
  if (!stage || stage.dataset.mapMotionBound === "true") return;

  const markers = Array.from(stage.querySelectorAll(".district-risk-marker"));
  if (!markers.length) return;
  stage.dataset.mapMotionBound = "true";

  const riskOrder = { very_high: 0, high: 1, moderate: 2, low: 3 };
  markers
    .slice()
    .sort((left, right) =>
      (riskOrder[left.dataset.riskLevel] ?? 4) - (riskOrder[right.dataset.riskLevel] ?? 4),
    )
    .forEach((marker, index) => {
      marker.style.setProperty("--marker-delay", `${Math.min(index * 18, 180)}ms`);
    });

  if (reduceMotion || !("IntersectionObserver" in window)) {
    stage.classList.add("map-motion-active");
    stage.dataset.mapMotionState = "complete";
    return;
  }

  stage.classList.add("map-motion-pending");
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      stage.classList.add("map-motion-active");
      stage.dataset.mapMotionState = "complete";
      observer.disconnect();
    },
    { rootMargin: "0px 0px -8%", threshold: 0.18 },
  );
  observer.observe(stage);
}

function initForecastAnimation(reduceMotion) {
  const shell = document.querySelector("#forecast-trend-chart");
  if (!shell || shell.dataset.chartStatus !== "ready" || shell.dataset.chartMotionBound === "true") {
    return;
  }

  const lines = Array.from(shell.querySelectorAll(".chart-temperature-line"));
  if (!lines.length) return;
  shell.dataset.chartMotionBound = "true";
  lines.forEach((line) => {
    const length = Math.ceil(line.getTotalLength());
    line.style.setProperty("--chart-line-length", String(length));
  });
  shell.querySelectorAll(".chart-precipitation-bar").forEach((bar, index) => {
    bar.style.setProperty("--chart-bar-delay", `${80 + Math.min(index * 34, 300)}ms`);
  });
  shell.querySelectorAll(".chart-temperature-point").forEach((point, index) => {
    point.style.setProperty("--chart-point-delay", `${250 + Math.min(index * 18, 360)}ms`);
  });
  shell.querySelectorAll(".chart-risk-band").forEach((band, index) => {
    band.style.setProperty("--chart-band-delay", `${120 + Math.min(index * 42, 180)}ms`);
  });

  if (reduceMotion || !("IntersectionObserver" in window)) {
    shell.classList.add("chart-motion-active");
    shell.dataset.chartMotionState = "complete";
    return;
  }

  shell.classList.add("chart-motion-pending");
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      shell.classList.add("chart-motion-active");
      shell.dataset.chartMotionState = "complete";
      observer.disconnect();
    },
    { rootMargin: "0px 0px -8%", threshold: 0.2 },
  );
  observer.observe(shell);
}

function initNavigation() {
  const toggle = document.querySelector(".site-nav-toggle");
  const navigation = document.querySelector("#site-navigation");
  if (!toggle || !navigation) return;

  const label =
    toggle.querySelector("[data-nav-toggle-label]") || toggle.querySelector("span:last-child");
  const header = toggle.closest(".site-shell-header, .report-site-nav-shell");
  const desktopQuery = window.matchMedia("(min-width: 768px)");

  const setOpen = (open) => {
    toggle.setAttribute("aria-expanded", String(open));
    navigation.dataset.open = String(open);
    toggle.setAttribute("aria-label", open ? "关闭主要导航" : "打开主要导航");
    if (label) label.textContent = open ? "关闭" : "菜单";
  };

  setOpen(false);
  toggle.addEventListener("click", () => {
    setOpen(toggle.getAttribute("aria-expanded") !== "true");
  });
  navigation.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => setOpen(false));
  });
  document.addEventListener("pointerdown", (event) => {
    if (toggle.getAttribute("aria-expanded") !== "true") return;
    if (header?.contains(event.target)) return;
    setOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
      setOpen(false);
      toggle.focus();
    }
  });
  desktopQuery.addEventListener("change", (event) => {
    if (event.matches) setOpen(false);
  });
}

async function initRiskMap(reportData) {
  const stage = document.querySelector("#chongqing-risk-map");
  if (!stage) return;

  if (!reportData || !Array.isArray(reportData.districts)) {
    console.warn("未找到可用的REPORT_DATA_JSON，跳过地图标记增强。");
    return;
  }

  const image = stage.querySelector(".official-map-image");
  const imageError = stage.querySelector(".map-load-error");
  setupMapImageState(stage, image, imageError);

  const markersLayer = stage.querySelector(".risk-map-markers");
  const tooltip = stage.querySelector(".risk-map-tooltip");
  const markerError = stage.closest(".district-map-section")?.querySelector(".marker-load-error");
  const positionsUrl = stage.dataset.markerPositionsUrl;
  if (!markersLayer || !tooltip || !positionsUrl) return;

  let positionsData;
  try {
    positionsData = await fetchJson(positionsUrl);
  } catch (error) {
    console.error("地图标记位置文件加载失败：", error);
    showMarkerError(markerError);
    return;
  }

  const positions = positionsData.positions;
  if (!positions || typeof positions !== "object") {
    console.warn("地图标记位置文件缺少positions对象。");
    showMarkerError(markerError);
    return;
  }
  hideMarkerError(markerError);

  const districtsByCode = new Map(
    reportData.districts.map((district) => [String(district.code), district]),
  );
  const focusCodes = new Set(
    (reportData.focus_districts || []).map((district) => String(district.code)),
  );
  const renderedCodes = new Set();
  const interactions = createMapInteractionController(stage, tooltip, reportData);

  Object.entries(positions).forEach(([code, position]) => {
    if (!focusCodes.has(String(code))) {
      return;
    }

    if (!isValidPosition(position)) {
      console.warn(`区县 ${code} 的地图标记坐标无效，已跳过。`);
      return;
    }

    const district = districtsByCode.get(String(code));
    if (!district) {
      console.warn(`地图标记 ${code} 未匹配到日报区县数据，已跳过。`);
      return;
    }

    const marker = document.createElement("button");
    marker.type = "button";
    marker.className = "district-risk-marker";
    marker.dataset.districtCode = String(code);
    marker.dataset.riskLevel = String(district.risk_level || "low");
    marker.dataset.region = String(district.region_group || "");
    marker.dataset.isFocus = String(focusCodes.has(String(code)));
    marker.style.left = `${position.x}%`;
    marker.style.top = `${position.y}%`;
    marker.title = buildMarkerLabel(district, reportData);
    marker.setAttribute("aria-label", buildMarkerLabel(district, reportData));
    marker.setAttribute("aria-controls", tooltip.id);
    marker.setAttribute("aria-expanded", "false");
    marker.setAttribute("aria-pressed", "false");

    interactions.bindMarker(marker, district);

    markersLayer.appendChild(marker);
    renderedCodes.add(String(code));
  });

  reportData.districts.forEach((district) => {
    if (district.is_focus && !renderedCodes.has(String(district.code))) {
      console.warn(`重点区县 ${district.code} ${district.name} 暂无地图标记位置。`);
    }
  });

  interactions.bindFocusList(districtsByCode);
}

function setupMapImageState(stage, image, imageError) {
  if (!image || !imageError) return;

  // 图片加载状态只反映官方地图JPG本身，不和风险标记JSON状态混用。
  const setLoaded = () => {
    stage.dataset.imageStatus = "loaded";
    imageError.hidden = true;
  };
  const setError = () => {
    stage.dataset.imageStatus = "error";
    imageError.hidden = false;
  };

  stage.dataset.imageStatus = "loading";
  imageError.hidden = true;
  image.addEventListener("load", setLoaded);
  image.addEventListener("error", setError);

  // 浏览器缓存命中时，JS执行前图片可能已经完成加载，需要用naturalWidth补判。
  if (image.complete) {
    if (image.naturalWidth > 0) {
      setLoaded();
    } else {
      setError();
    }
  }
}

function showMarkerError(markerError) {
  if (markerError) markerError.hidden = false;
}

function hideMarkerError(markerError) {
  if (markerError) markerError.hidden = true;
}

function initMapFilters() {
  const form = document.querySelector("[data-map-filters]");
  if (!form) return;

  const applyFilters = () => {
    const region = form.elements.region?.value || "all";
    const risk = form.elements.risk?.value || "all";
    let visibleCount = 0;

    document.querySelectorAll(".district-focus-item[data-district-code]").forEach((item) => {
      const visible =
        (region === "all" || item.dataset.region === region) &&
        (risk === "all" || item.dataset.riskLevel === risk);
      item.hidden = !visible;
      if (visible) visibleCount += 1;
    });

    document.querySelectorAll(".district-risk-marker").forEach((marker) => {
      const visible =
        (region === "all" || marker.dataset.region === region) &&
        (risk === "all" || marker.dataset.riskLevel === risk);
      marker.hidden = !visible;
    });

    document.querySelector("#chongqing-risk-map")?.dispatchEvent(
      new CustomEvent("riskmapfilterchange"),
    );

    const result = form.querySelector(".filter-result");
    if (result) result.textContent = `显示 ${visibleCount} 个重点区县`;
  };

  form.addEventListener("change", applyFilters);
  applyFilters();
}

function initForecastTrend(reportData) {
  const shell = document.querySelector("#forecast-trend-chart");
  if (!shell) return;

  const errorNode = shell.querySelector(".chart-error");
  try {
    if (!reportData) {
      throw new Error("REPORT_DATA_JSON不存在或解析失败。");
    }
    if (!Array.isArray(reportData.forecast_10d)) {
      throw new Error("forecast_10d不是数组。");
    }
    if (reportData.forecast_10d.length !== 10) {
      throw new Error(`forecast_10d应为10天，当前为${reportData.forecast_10d.length}天。`);
    }

    const days = reportData.forecast_10d.map(normalizeForecastDay);
    renderForecastChart(shell, days, reportData);
  } catch (error) {
    console.error("未来10天天气趋势图生成失败：", error);
    if (errorNode) errorNode.hidden = false;
    shell.dataset.chartStatus = "error";
  }
}

function normalizeForecastDay(day) {
  const normalized = {
    date: stringValue(day.date),
    dateText: stringValue(day.date_text),
    weekday: stringValue(day.weekday),
    weatherDay: stringValue(day.weather_day),
    weatherNight: stringValue(day.weather_night),
    tempMin: toFiniteNumber(day.temp_min),
    tempMax: toFiniteNumber(day.temp_max),
    precipitation: toFiniteNumber(day.precipitation),
    precipitationProbability: toFiniteNumber(day.precipitation_probability),
    mainRisk: stringValue(day.main_risk),
    riskLevel: stringValue(day.risk_level),
    isExtreme: day.is_extreme === true,
    note: stringValue(day.note),
  };

  if (
    !Number.isFinite(normalized.tempMin) ||
    !Number.isFinite(normalized.tempMax) ||
    !Number.isFinite(normalized.precipitation) ||
    !Number.isFinite(normalized.precipitationProbability)
  ) {
    throw new Error(`forecast_10d存在非法数值：${normalized.date || normalized.dateText}`);
  }

  return normalized;
}

function renderForecastChart(shell, days, reportData) {
  const errorNode = shell.querySelector(".chart-error");
  shell.dataset.chartStatus = "ready";
  if (errorNode) errorNode.hidden = true;
  shell.replaceChildren();

  const chart = document.createElement("div");
  chart.className = "forecast-chart-scroll";

  const legend = document.createElement("div");
  legend.className = "chart-legend";
  legend.innerHTML = `
    <span data-chart-key="temp-max">最高温</span>
    <span data-chart-key="temp-min">最低温</span>
    <span data-chart-key="precipitation">降水量</span>
    <span data-chart-key="risk">极端天气日</span>
  `;

  const tooltip = document.createElement("div");
  tooltip.className = "chart-tooltip";
  tooltip.setAttribute("role", "tooltip");
  tooltip.hidden = true;

  const svg = buildForecastSvg(days, reportData, tooltip);
  chart.appendChild(svg);
  shell.append(legend, chart, tooltip);

  shell.addEventListener("click", (event) => {
    if (!event.target.closest(".chart-data-focus")) {
      closeChartTooltip(tooltip);
      clearChartActive(shell);
    }
  });

  shell.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeChartTooltip(tooltip);
      clearChartActive(shell);
    }
  });
}

function buildForecastSvg(days, reportData, tooltip) {
  const width = 900;
  const height = 390;
  const padding = { top: 34, right: 58, bottom: 66, left: 54 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const xStep = plotWidth / Math.max(days.length - 1, 1);
  const barWidth = Math.min(42, xStep * 0.48);

  const tempValues = days.flatMap((day) => [day.tempMin, day.tempMax]);
  const tempMinRaw = Math.min(...tempValues);
  const tempMaxRaw = Math.max(...tempValues);
  const tempScale = niceTemperatureScale(tempMinRaw, tempMaxRaw);
  const tempMinScale = tempScale.min;
  const tempMaxScale = tempScale.max;
  const tempRange = Math.max(tempMaxScale - tempMinScale, 1);
  const maxPrecip = Math.max(...days.map((day) => day.precipitation), 0);
  const precipScale = nicePrecipitationScale(maxPrecip);
  const precipMaxScale = precipScale.max;

  const xFor = (index) => padding.left + xStep * index;
  const yTemp = (value) => padding.top + (tempMaxScale - value) / tempRange * plotHeight;
  const yPrecip = (value) => padding.top + plotHeight - value / precipMaxScale * plotHeight * 0.42;
  const bottomY = padding.top + plotHeight;
  const tempMaxPoints = days.map((day, index) => [xFor(index), yTemp(day.tempMax)]);
  const tempMinPoints = days.map((day, index) => [xFor(index), yTemp(day.tempMin)]);

  const svg = createSvgElement("svg", {
    class: "forecast-chart-svg",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "未来10天最高温、最低温和降水量趋势图",
  });
  svg.dataset.tempMinScale = String(tempMinScale);
  svg.dataset.tempMaxScale = String(tempMaxScale);
  svg.dataset.precipMaxScale = String(precipMaxScale);
  svg.dataset.tempTicks = tempScale.ticks.join(",");
  svg.dataset.precipTicks = precipScale.ticks.join(",");

  const grid = createSvgElement("g", { class: "chart-grid" });
  const tempTicks = tempScale.ticks;
  tempTicks.forEach((tick) => {
    const y = yTemp(tick);
    grid.appendChild(createSvgElement("line", {
      class: "chart-grid-line",
      x1: padding.left,
      x2: width - padding.right,
      y1: y,
      y2: y,
    }));
    grid.appendChild(createSvgText(tickText(tick, "℃"), padding.left - 12, y + 4, "chart-axis-label chart-axis-left", "end"));
  });
  const precipAxisX = width - padding.right + 8;
  grid.appendChild(createSvgElement("line", {
    class: "chart-axis-line chart-axis-line-right",
    x1: precipAxisX,
    x2: precipAxisX,
    y1: yPrecip(precipMaxScale),
    y2: bottomY,
  }));
  grid.appendChild(createSvgText("mm", precipAxisX + 12, yPrecip(precipMaxScale) - 8, "chart-axis-label chart-axis-unit", "start"));
  precipScale.ticks.forEach((tick) => {
    const y = yPrecip(tick);
    grid.appendChild(createSvgElement("line", {
      class: "chart-axis-tick chart-axis-tick-right",
      x1: precipAxisX,
      x2: precipAxisX + 5,
      y1: y,
      y2: y,
    }));
    grid.appendChild(createSvgText(tickText(tick, ""), precipAxisX + 10, y + 4, "chart-axis-label chart-axis-right", "start"));
  });
  svg.appendChild(grid);

  const riskBands = createSvgElement("g", { class: "chart-risk-bands" });
  days.forEach((day, index) => {
    if (day.isExtreme) {
      riskBands.appendChild(createSvgElement("rect", {
        class: "chart-risk-band",
        x: xFor(index) - xStep * 0.42,
        y: padding.top,
        width: xStep * 0.84,
        height: plotHeight,
        rx: 8,
      }));
    }
  });
  svg.appendChild(riskBands);

  const bars = createSvgElement("g", { class: "chart-precipitation-bars" });
  days.forEach((day, index) => {
    const x = xFor(index) - barWidth / 2;
    const barTop = yPrecip(day.precipitation);
    bars.appendChild(createSvgElement("rect", {
      class: "chart-precipitation-bar",
      x,
      y: barTop,
      width: barWidth,
      height: Math.max(0, bottomY - barTop),
      rx: 6,
      "data-day-index": index,
    }));
  });
  svg.appendChild(bars);

  svg.appendChild(createSvgElement("polyline", {
    class: "chart-temperature-line chart-temperature-line-max",
    points: pointsAttr(tempMaxPoints),
  }));
  svg.appendChild(createSvgElement("polyline", {
    class: "chart-temperature-line chart-temperature-line-min",
    points: pointsAttr(tempMinPoints),
  }));

  const points = createSvgElement("g", { class: "chart-temperature-points" });
  days.forEach((day, index) => {
    points.appendChild(createSvgElement("circle", {
      class: "chart-temperature-point chart-temperature-point-max",
      cx: xFor(index),
      cy: yTemp(day.tempMax),
      r: 4.8,
    }));
    points.appendChild(createSvgElement("circle", {
      class: "chart-temperature-point chart-temperature-point-min",
      cx: xFor(index),
      cy: yTemp(day.tempMin),
      r: 4.8,
    }));
    points.appendChild(createSvgText(day.dateText, xFor(index), bottomY + 28, "chart-axis-label chart-date-label", "middle"));
  });
  svg.appendChild(points);

  const focusLayer = createSvgElement("g", { class: "chart-focus-layer" });
  days.forEach((day, index) => {
    const focus = createSvgElement("rect", {
      class: "chart-data-focus",
      x: xFor(index) - xStep * 0.45,
      y: padding.top,
      width: xStep * 0.9,
      height: plotHeight + 44,
      rx: 8,
      tabindex: "0",
      role: "button",
      "aria-label": `${day.dateText}${day.weekday}，最高温${day.tempMax}℃，最低温${day.tempMin}℃，降水${day.precipitation}mm`,
      "data-day-index": index,
    });
    focus.addEventListener("mouseenter", () => showChartTooltip(day, focus, tooltip, reportData));
    focus.addEventListener("focus", () => showChartTooltip(day, focus, tooltip, reportData));
    focus.addEventListener("click", (event) => {
      event.stopPropagation();
      showChartTooltip(day, focus, tooltip, reportData);
    });
    focus.addEventListener("mouseleave", () => closeChartTooltip(tooltip));
    focusLayer.appendChild(focus);
  });
  svg.appendChild(focusLayer);

  return svg;
}

function showChartTooltip(day, focusNode, tooltip, reportData) {
  const shell = document.querySelector("#forecast-trend-chart");
  clearChartActive(shell);
  focusNode.dataset.active = "true";
  tooltip.innerHTML = `
    <strong>${escapeHtml(day.dateText)} ${escapeHtml(day.weekday)}</strong>
    <span>白天：${escapeHtml(day.weatherDay)}</span>
    <span>夜间：${escapeHtml(day.weatherNight)}</span>
    <span>最低温：${escapeHtml(day.tempMin)}℃ / 最高温：${escapeHtml(day.tempMax)}℃</span>
    <span>降水量：${escapeHtml(day.precipitation)}mm / 概率${escapeHtml(day.precipitationProbability)}%</span>
    <span>主要风险：${escapeHtml(displayLabel(reportData, "risk_type", day.mainRisk))}</span>
    <span>风险等级：${escapeHtml(displayLabel(reportData, "risk_level", day.riskLevel))}</span>
    <span>极端天气：${day.isExtreme ? "是" : "否"}</span>
    <span>${escapeHtml(day.note || "暂无补充说明")}</span>
  `;
  openMotionTooltip(tooltip);
  placeTooltipWithin(tooltip, focusNode, shell);
}

function placeTooltipWithin(tooltip, anchor, container) {
  if (!container) return;
  const anchorRect = anchor.getBoundingClientRect();
  const containerRect = container.getBoundingClientRect();
  const tooltipRect = tooltip.getBoundingClientRect();
  const margin = 12;
  const anchorCenterX = anchorRect.left - containerRect.left + anchorRect.width / 2;
  const anchorCenterY = anchorRect.top - containerRect.top + anchorRect.height / 2;
  let left = anchorCenterX + 18;
  let top = anchorRect.top - containerRect.top + anchorRect.height / 2 - tooltipRect.height / 2;

  if (left + tooltipRect.width + margin > containerRect.width) {
    left = anchorCenterX - tooltipRect.width - 18;
  }
  if (left < margin) left = margin;
  if (top < margin) top = margin;
  if (top + tooltipRect.height + margin > containerRect.height) {
    top = containerRect.height - tooltipRect.height - margin;
  }
  if (Math.abs(left + tooltipRect.width / 2 - anchorCenterX) < 42) {
    top = anchorCenterY + 24;
    if (top + tooltipRect.height + margin > containerRect.height) {
      top = anchorCenterY - tooltipRect.height - 24;
    }
  }

  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
}

function clearChartActive(shell) {
  shell?.querySelectorAll(".chart-data-focus[data-active='true']").forEach((node) => {
    delete node.dataset.active;
  });
}

function closeChartTooltip(tooltip) {
  closeMotionTooltip(tooltip);
}

function openMotionTooltip(tooltip) {
  if (!tooltip) return;
  if (tooltip._motionCloseTimer) {
    window.clearTimeout(tooltip._motionCloseTimer);
    delete tooltip._motionCloseTimer;
  }
  delete tooltip.dataset.closing;
  tooltip.hidden = false;
}

function closeMotionTooltip(tooltip) {
  if (!tooltip || tooltip.hidden) return;
  if (prefersReducedMotion()) {
    tooltip.hidden = true;
    return;
  }
  tooltip.dataset.closing = "true";
  if (tooltip._motionCloseTimer) window.clearTimeout(tooltip._motionCloseTimer);
  tooltip._motionCloseTimer = window.setTimeout(() => {
    tooltip.hidden = true;
    delete tooltip.dataset.closing;
    delete tooltip._motionCloseTimer;
  }, 140);
}

function niceTemperatureScale(minValue, maxValue) {
  const rawMin = Math.floor(minValue);
  const rawMax = Math.ceil(maxValue);
  const range = Math.max(rawMax - rawMin, 1);
  const paddedMin = rawMin - Math.max(1, Math.ceil(range * 0.1));
  const paddedMax = rawMax + Math.max(1, Math.ceil(range * 0.1));
  const paddedRange = Math.max(paddedMax - paddedMin, 1);
  const step = pickNiceStep(paddedRange / 4);
  let min = Math.floor(paddedMin / step) * step;
  const max = Math.ceil(paddedMax / step) * step;
  if (min + step <= minValue - 1) {
    min += step;
  }
  return { min, max, ticks: rangeTicks(min, max, step) };
}

function nicePrecipitationScale(maxValue) {
  const safeMax = Math.max(0, maxValue);
  let max;
  if (safeMax <= 10) {
    max = 10;
  } else if (safeMax <= 20) {
    max = 20;
  } else if (safeMax <= 30) {
    max = 30;
  } else {
    max = Math.ceil(safeMax / 10) * 10;
  }
  return { max, ticks: [0, max / 2, max] };
}

function pickNiceStep(value) {
  if (value <= 1) return 1;
  if (value <= 2) return 2;
  if (value <= 5) return 5;
  return Math.ceil(value / 10) * 10;
}

function rangeTicks(min, max, step) {
  const ticks = [];
  for (let value = min; value <= max + step * 0.5; value += step) {
    ticks.push(value);
  }
  return ticks;
}

function tickText(value, unit) {
  const rounded = Math.abs(value - Math.round(value)) < 0.01 ? Math.round(value) : value.toFixed(1);
  return `${rounded}${unit}`;
}

function createSvgElement(tagName, attributes = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tagName);
  Object.entries(attributes).forEach(([key, value]) => {
    node.setAttribute(key, String(value));
  });
  return node;
}

function createSvgText(text, x, y, className, anchor) {
  const node = createSvgElement("text", {
    x,
    y,
    class: className,
    "text-anchor": anchor,
  });
  node.textContent = text;
  return node;
}

function pointsAttr(points) {
  return points.map(([x, y]) => `${roundForSvg(x)},${roundForSvg(y)}`).join(" ");
}

function roundForSvg(value) {
  return Math.round(value * 100) / 100;
}

function initDistrictFilters(reportData) {
  const form = document.querySelector("[data-district-filters]");
  const table = document.querySelector(".district-weather-table");
  if (!form || !table) return;

  const body = table.tBodies[0];
  const rows = Array.from(body?.querySelectorAll(".district-data-row") || []);
  if (!body || rows.length === 0) return;

  const originalOrder = new Map(rows.map((row, index) => [row.dataset.districtCode, index]));
  const districtMap = new Map(
    (reportData?.districts || []).map((district) => [String(district.code), district]),
  );

  const selectRow = (row) => {
    rows.forEach((item) => item.removeAttribute("aria-selected"));
    row.setAttribute("aria-selected", "true");
    const district = districtMap.get(String(row.dataset.districtCode));
    if (district) updateDistrictDetail(district, reportData);
  };

  rows.forEach((row) => {
    row.addEventListener("click", () => selectRow(row));
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectRow(row);
      }
    });
  });

  const applyFilters = () => {
    const query = stringValue(form.elements.query?.value).trim().toLocaleLowerCase("zh-CN");
    const region = form.elements.region?.value || "all";
    const risk = form.elements.risk?.value || "all";
    const sort = form.elements.sort?.value || "risk_desc";

    const sortedRows = [...rows].sort((left, right) => {
      if (sort === "original") {
        return originalOrder.get(left.dataset.districtCode) - originalOrder.get(right.dataset.districtCode);
      }
      const [field, direction] = sort.split("_");
      const dataKey = field === "risk" ? "riskScore" : field === "temp" ? "tempMax" : "precipitation";
      const leftValue = Number(left.dataset[dataKey]) || 0;
      const rightValue = Number(right.dataset[dataKey]) || 0;
      return direction === "asc" ? leftValue - rightValue : rightValue - leftValue;
    });

    let visibleCount = 0;
    sortedRows.forEach((row) => {
      const name = stringValue(row.dataset.districtName).toLocaleLowerCase("zh-CN");
      const visible =
        (!query || name.includes(query)) &&
        (region === "all" || row.dataset.region === region) &&
        (risk === "all" || row.dataset.riskLevel === risk);
      row.hidden = !visible;
      if (visible) visibleCount += 1;
      body.appendChild(row);
    });

    const result = form.querySelector(".filter-result");
    if (result) result.textContent = `显示 ${visibleCount} 个区县`;

    const selected = rows.find((row) => row.getAttribute("aria-selected") === "true" && !row.hidden);
    const firstVisible = sortedRows.find((row) => !row.hidden);
    if (!selected && firstVisible) selectRow(firstVisible);
  };

  form.addEventListener("input", applyFilters);
  form.addEventListener("change", applyFilters);
  applyFilters();
}

function updateDistrictDetail(district, reportData) {
  const panel = document.querySelector("[data-district-detail]");
  if (!panel) return;

  const setField = (name, value) => {
    const field = panel.querySelector(`[data-detail-field="${name}"]`);
    if (field) field.textContent = value;
  };

  setField("name", stringValue(district.name));
  setField("weather", stringValue(district.weather));
  setField("temp_current", `${stringValue(district.temp_current)}℃`);
  setField("temperature_range", `${stringValue(district.temp_min)}℃ / ${stringValue(district.temp_max)}℃`);
  setField("precipitation", `${stringValue(district.precipitation)}mm / ${stringValue(district.precipitation_probability)}%`);
  setField("wind", `${stringValue(district.wind_direction)} / ${stringValue(district.wind_level)}级`);
  setField("environment", `${stringValue(district.humidity)}% / ${stringValue(district.visibility)}km`);
  setField("risk", `${displayLabel(reportData, "risk_level", district.risk_level)} / ${stringValue(district.risk_score)}`);
  setField("primary_risk", displayLabel(reportData, "risk_type", district.primary_risk));
  setField("reason", stringValue(district.reason));
}

function initGuidanceTabs() {
  const browser = document.querySelector("[data-guidance-browser]");
  if (!browser) return;

  const tabs = Array.from(browser.querySelectorAll("[data-guidance-tab]"));
  const panels = Array.from(browser.querySelectorAll("[data-guidance-panel]"));
  if (tabs.length === 0 || panels.length === 0) return;

  const activate = (key, moveFocus = false) => {
    tabs.forEach((tab) => {
      const selected = tab.dataset.guidanceTab === key;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      if (selected && moveFocus) tab.focus();
    });
    panels.forEach((panel) => {
      panel.hidden = panel.dataset.guidancePanel !== key;
    });
  };

  browser.classList.add("is-enhanced");
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(tab.dataset.guidanceTab));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      event.preventDefault();
      const offset = event.key === "ArrowRight" ? 1 : -1;
      const nextIndex = (index + offset + tabs.length) % tabs.length;
      activate(tabs[nextIndex].dataset.guidanceTab, true);
    });
  });
  activate(tabs.find((tab) => tab.getAttribute("aria-selected") === "true")?.dataset.guidanceTab || tabs[0].dataset.guidanceTab);
}

function readReportData() {
  const node = document.querySelector("#report-data");
  if (!node) return null;
  try {
    return JSON.parse(node.textContent);
  } catch (error) {
    console.error("REPORT_DATA_JSON解析失败：", error);
    return null;
  }
}

async function fetchJson(url) {
  const response = await fetch(url, { cache: "no-cache" });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} ${response.statusText}`);
  }
  return response.json();
}

function isValidPosition(position) {
  return (
    position &&
    typeof position.x === "number" &&
    typeof position.y === "number" &&
    position.x >= 0 &&
    position.x <= 100 &&
    position.y >= 0 &&
    position.y <= 100
  );
}

function buildMarkerLabel(district, reportData) {
  return `${district.name}，${displayLabel(reportData, "risk_level", district.risk_level)}，风险分数${district.risk_score}`;
}

function createMapInteractionController(stage, tooltip, reportData) {
  const section = stage.closest(".district-map-section") || document;
  let hoveredMarker = null;
  let pinnedMarker = null;

  tooltip.id = tooltip.id || `${stage.id || "risk-map"}-tooltip`;
  tooltip.setAttribute("aria-live", "polite");
  tooltip.setAttribute("aria-atomic", "true");

  const getListItem = (marker) =>
    section.querySelector(
      `.district-focus-item[data-district-code="${cssEscape(marker.dataset.districtCode)}"]`,
    );

  const clearActiveVisuals = () => {
    stage.querySelectorAll(".district-risk-marker[data-active='true']").forEach((marker) => {
      delete marker.dataset.active;
    });
    section.querySelectorAll(".district-focus-item[data-active='true']").forEach((item) => {
      delete item.dataset.active;
    });
  };

  const setActiveVisuals = (marker) => {
    clearActiveVisuals();
    marker.dataset.active = "true";
    const listItem = getListItem(marker);
    if (listItem) listItem.dataset.active = "true";
  };

  const resetPinnedAccessibility = () => {
    stage.querySelectorAll(".district-risk-marker").forEach((marker) => {
      delete marker.dataset.pinned;
      marker.setAttribute("aria-expanded", "false");
      marker.setAttribute("aria-pressed", "false");
    });
    section.querySelectorAll(".district-focus-item[data-district-code]").forEach((item) => {
      delete item.dataset.pinned;
      item.setAttribute("aria-expanded", "false");
      item.setAttribute("aria-pressed", "false");
    });
  };

  const renderMarker = (marker, district, isPinned) => {
    setActiveVisuals(marker);
    showTooltip(district, marker, stage, tooltip, reportData, isPinned);
  };

  const clearTransient = (marker = hoveredMarker, trigger = null) => {
    if (pinnedMarker || !marker || hoveredMarker !== marker) return;
    if (trigger && (document.activeElement === trigger || trigger.matches(":hover"))) return;
    hoveredMarker = null;
    clearActiveVisuals();
    delete stage.dataset.tooltipPinned;
    closeTooltip(tooltip);
  };

  const showTransient = (marker, district) => {
    if (pinnedMarker) return;
    hoveredMarker = marker;
    renderMarker(marker, district, false);
  };

  const closePinned = () => {
    if (!pinnedMarker) return;
    pinnedMarker = null;
    hoveredMarker = null;
    resetPinnedAccessibility();
    clearActiveVisuals();
    delete stage.dataset.tooltipPinned;
    closeTooltip(tooltip);
  };

  const togglePinned = (marker, district) => {
    if (pinnedMarker === marker) {
      closePinned();
      return;
    }

    resetPinnedAccessibility();
    pinnedMarker = marker;
    hoveredMarker = null;
    marker.dataset.pinned = "true";
    marker.setAttribute("aria-expanded", "true");
    marker.setAttribute("aria-pressed", "true");
    const listItem = getListItem(marker);
    if (listItem) {
      listItem.dataset.pinned = "true";
      listItem.setAttribute("aria-expanded", "true");
      listItem.setAttribute("aria-pressed", "true");
    }
    renderMarker(marker, district, true);
  };

  const bindTemporaryEvents = (trigger, marker, district) => {
    trigger.addEventListener("mouseenter", () => {
      if (window.matchMedia("(min-width: 768px) and (hover: hover)").matches) {
        showTransient(marker, district);
      }
    });
    trigger.addEventListener("focus", () => {
      if (trigger.matches(":focus-visible")) showTransient(marker, district);
    });
    trigger.addEventListener("mouseleave", () => {
      if (window.matchMedia("(min-width: 768px) and (hover: hover)").matches) {
        clearTransient(marker);
      }
    });
    trigger.addEventListener("blur", () => clearTransient(marker, trigger));
  };

  const bindMarker = (marker, district) => {
    bindTemporaryEvents(marker, marker, district);
    marker.addEventListener("click", (event) => {
      event.stopPropagation();
      togglePinned(marker, district);
    });
  };

  const bindFocusList = (districtsByCode) => {
    section.querySelectorAll(".district-focus-item[data-district-code]").forEach((item) => {
      const district = districtsByCode.get(String(item.dataset.districtCode));
      const marker = stage.querySelector(
        `.district-risk-marker[data-district-code="${cssEscape(item.dataset.districtCode)}"]`,
      );
      if (!district || !marker) return;

      item.setAttribute("role", "button");
      item.setAttribute("aria-controls", tooltip.id);
      item.setAttribute("aria-expanded", "false");
      item.setAttribute("aria-pressed", "false");
      bindTemporaryEvents(item, marker, district);
      item.addEventListener("click", () => togglePinned(marker, district));
      item.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        togglePinned(marker, district);
      });
    });
  };

  tooltip.addEventListener("click", (event) => {
    event.stopPropagation();
    if (event.target.closest("[data-map-tooltip-close]")) closePinned();
  });

  stage.addEventListener("click", (event) => {
    if (event.target.closest(".district-risk-marker") || tooltip.contains(event.target)) return;
    if (pinnedMarker) {
      event.preventDefault();
      closePinned();
    } else {
      clearTransient();
    }
  });

  stage.addEventListener("riskmapfilterchange", () => {
    if (pinnedMarker?.hidden) closePinned();
    if (hoveredMarker?.hidden) clearTransient(hoveredMarker);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (pinnedMarker) closePinned();
    else clearTransient();
  });

  return { bindMarker, bindFocusList };
}

function showTooltip(district, marker, stage, tooltip, reportData, isPinned = false) {
  const closeButton = isPinned
    ? '<button class="risk-map-tooltip-close" type="button" aria-label="关闭区县详情" data-map-tooltip-close><span aria-hidden="true"></span></button>'
    : "";
  tooltip.innerHTML = `
    <div class="risk-map-tooltip-heading">
      <strong>${escapeHtml(district.name || "")}</strong>
      ${closeButton}
    </div>
    <span>天气：${escapeHtml(district.weather || "")}</span>
    <span>当前温度：${escapeHtml(district.temp_current ?? "")}℃</span>
    <span>温度范围：${escapeHtml(district.temp_min ?? "")}℃ - ${escapeHtml(district.temp_max ?? "")}℃</span>
    <span>降水：${escapeHtml(district.precipitation ?? "")}mm / 概率${escapeHtml(district.precipitation_probability ?? "")}%</span>
    <span>风力：${escapeHtml(district.wind_level ?? "")}级</span>
    <span>风险等级：${escapeHtml(displayLabel(reportData, "risk_level", district.risk_level))}</span>
    <span>风险分数：${escapeHtml(district.risk_score ?? "")}</span>
    <span>主要风险：${escapeHtml(displayLabel(reportData, "risk_type", district.primary_risk))}</span>
    <span>${escapeHtml(district.reason || "")}</span>
  `;

  tooltip.dataset.pinned = String(isPinned);
  stage.dataset.tooltipPinned = String(isPinned);
  tooltip.setAttribute("role", isPinned ? "dialog" : "tooltip");
  if (isPinned) tooltip.setAttribute("aria-label", `${district.name || "区县"}详情`);
  else tooltip.removeAttribute("aria-label");

  openMotionTooltip(tooltip);
  const markerRect = marker.getBoundingClientRect();
  const stageRect = stage.getBoundingClientRect();
  const tooltipRect = tooltip.getBoundingClientRect();
  const markerX = markerRect.left - stageRect.left + markerRect.width / 2;
  const markerY = markerRect.top - stageRect.top;
  const margin = 12;
  let left = markerX + 14;
  let top = markerY - tooltipRect.height / 2;

  if (left + tooltipRect.width + margin > stageRect.width) {
    left = markerX - tooltipRect.width - 14;
  }
  if (left < margin) left = margin;
  if (top < margin) top = margin;
  if (top + tooltipRect.height + margin > stageRect.height) {
    top = stageRect.height - tooltipRect.height - margin;
  }

  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
}

function closeTooltip(tooltip) {
  closeMotionTooltip(tooltip);
}

function displayLabel(reportData, category, value) {
  if (value === undefined || value === null || value === "") return "未标注";
  const labels = reportData?.display_labels?.[category] || {};
  const key = String(value);
  if (Object.prototype.hasOwnProperty.call(labels, key)) {
    return labels[key];
  }
  console.warn(`未识别的显示枚举：${category}.${key}`);
  return "未标注";
}

function stringValue(value) {
  if (value === undefined || value === null) return "";
  return String(value);
}

function toFiniteNumber(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return Number.NaN;
  return number;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => {
    const map = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "\"": "&quot;",
      "'": "&#39;",
    };
    return map[char];
  });
}

function cssEscape(value) {
  if (window.CSS && typeof window.CSS.escape === "function") {
    return window.CSS.escape(value);
  }
  return value.replace(/["\\]/g, "\\$&");
}
