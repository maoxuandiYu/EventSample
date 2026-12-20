const $ = (id) => document.getElementById(id),
  all = (s, root = document) => [...root.querySelectorAll(s)];
const esc = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const paths = {
  calendar: "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5m0 3h.01",
  file: "M5 3h10l5 5v13H5ZM14 3v6h6M8 13h8M8 17h6",
  sheet: "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2M3 9h18M3 15h18M10 9v12",
  database:
    "M3 6a9 3.5 0 1 1 18 0 9 3.5 0 1 1-18 0M3 6v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0",
  wave: "M2 12h5l3-8 4 16 3-8h5",
  box: "M3 7l9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5M12 12v10M7 4.7l9 5",
  shield: "M12 2L3.5 5v7c0 5 5.5 8.5 8.5 10 3-1.5 8.5-5 8.5-10V5ZM8 12l3 3 5-6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
  upload: "M12 16V3M7 8l5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
  down: "M6 9l6 6 6-6",
  x: "M5 5l14 14M5 19 19 5",
  code: "M7 6l-6 6 6 6m10-12 6 6-6 6M14 3l-4 18",
  play: "M6 4q0-2 2-1l13 8q1 1 0 2L8 21q-2 1-2-1Z",
  check: "M4 13l5 5L20 6",
  sliders:
    "M3 6h3m4 0h11M8 4a2 2 0 1 0 .001 4A2 2 0 1 0 8 4M3 17h11m4 0h3m-5-2a2 2 0 1 0 .001 4A2 2 0 1 0 16 15",
  tag: "M3 3h9l9 9-9 9-9-9ZM8 7a1 1 0 1 0 .001 2A1 1 0 1 0 8 7",
  plus: "M12 4v16M4 12h16",
  right: "M5 12h14m-6-6 6 6-6 6",
};
function icon(name, n = 17) {
  return `<svg width="${n}" height="${n}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
const viaText = { auto: "自动", curve: "曲线", tag: "标签", both: "两者" },
  routeText = { curve: "曲线复算", tag: "独立标签", patch: "纠正位" };
const fmt = (n, k = 2) =>
  Number(n.toFixed(k)).toLocaleString("zh-CN", { maximumFractionDigits: k });
const pad = (n) => String(n).padStart(2, "0"),
  clock = (i, step) => `${pad(Math.floor((i * step) / 60))}:${pad((i * step) % 60)}`;
const option = (v, label, chosen) =>
  `<option value="${esc(v)}" ${String(chosen) === String(v) ? "selected" : ""}>${esc(label)}</option>`;
const viaOptions = (v) =>
  Object.entries(viaText)
    .map(([x, l]) => option(x, l, v))
    .join("");
const pill = (v, c = "") => `<span class="tag ${c}">${esc(v)}</span>`;
function table(head, rows) {
  return `<div class="scroll"><table><thead><tr>${head.map((v) => `<th>${esc(v)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr ${row.cls ? 'class="picked"' : ""}>${row.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

export { $, all, esc, icon, routeText, fmt, clock, option, viaOptions, pill, table };
