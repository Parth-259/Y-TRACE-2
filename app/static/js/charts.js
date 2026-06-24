/* ECharts initialisers for Y-TRACE. All charts are dark, teal-accented, mono axes. */
const MONO = "JetBrains Mono, monospace";
const TEAL = "#00C9A7";
const AMBER = "#F5A623";
const CRIMSON = "#FF4560";
const GRID = "#1E2D45";

function baseAxis(name) {
  return {
    name, nameTextStyle: { fontFamily: MONO, color: "#7A8BA8" },
    axisLine: { lineStyle: { color: GRID } },
    axisLabel: { fontFamily: MONO, color: "#7A8BA8", fontSize: 10 },
    splitLine: { lineStyle: { color: GRID, opacity: 0.4 } },
  };
}

/* Electropherogram: RFU vs base pairs, teal trace, amber markers at called alleles. */
function initElectropherogram(containerId, trace, alleleMarkers) {
  const el = document.getElementById(containerId);
  if (!el || typeof echarts === "undefined") return;
  const chart = echarts.init(el, null, { renderer: "canvas" });
  chart.setOption({
    backgroundColor: "transparent",
    grid: { left: 60, right: 20, top: 24, bottom: 44 },
    tooltip: { trigger: "axis" },
    xAxis: { type: "value", ...baseAxis("Base Pairs") },
    yAxis: { type: "value", ...baseAxis("RFU") },
    series: [{
      type: "line", data: trace, showSymbol: false, smooth: false,
      lineStyle: { color: TEAL, width: 1.6 },
      areaStyle: { color: "rgba(0,201,167,0.10)" },
      markPoint: alleleMarkers && alleleMarkers.length ? {
        symbol: "pin", symbolSize: 36,
        itemStyle: { color: AMBER },
        label: { fontFamily: MONO, fontSize: 9, color: "#080C14" },
        data: alleleMarkers,
      } : undefined,
    }],
  });
  window.addEventListener("resize", () => chart.resize());
}

/* NOC posterior bars: highest bar glows teal, others muted. */
function initNOC(containerId, posterior) {
  const el = document.getElementById(containerId);
  if (!el || typeof echarts === "undefined") return;
  const chart = echarts.init(el);
  const maxIdx = posterior.indexOf(Math.max(...posterior));
  chart.setOption({
    backgroundColor: "transparent",
    grid: { left: 60, right: 20, top: 24, bottom: 40 },
    xAxis: { type: "category", data: posterior.map((_, i) => i + 1), ...baseAxis("Contributors") },
    yAxis: { type: "value", ...baseAxis("Posterior P") },
    series: [{
      type: "bar", data: posterior.map((p, i) => ({
        value: p,
        itemStyle: { color: i === maxIdx ? TEAL : "#26344d",
          shadowBlur: i === maxIdx ? 18 : 0, shadowColor: "rgba(0,201,167,.6)" },
      })),
    }],
  });
  window.addEventListener("resize", () => chart.resize());
}

/* SHAP-style horizontal bars: per-locus contribution to the LR. */
function initSHAP(containerId, shap) {
  const el = document.getElementById(containerId);
  if (!el || typeof echarts === "undefined") return;
  const entries = Object.entries(shap).sort((a, b) => a[1] - b[1]);
  const chart = echarts.init(el);
  chart.setOption({
    backgroundColor: "transparent",
    grid: { left: 90, right: 30, top: 10, bottom: 30 },
    xAxis: { type: "value", ...baseAxis("Δ LR") },
    yAxis: { type: "category", data: entries.map((e) => e[0]),
      axisLabel: { fontFamily: MONO, color: "#7A8BA8", fontSize: 10 },
      axisLine: { lineStyle: { color: GRID } } },
    series: [{
      type: "bar", data: entries.map((e) => e[1]),
      itemStyle: { color: { type: "linear", x: 0, y: 0, x2: 1, y2: 0,
        colorStops: [{ offset: 0, color: "#0066FF" }, { offset: 1, color: TEAL }] } },
    }],
  });
  window.addEventListener("resize", () => chart.resize());
}
