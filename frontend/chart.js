import { $, clock, esc, fmt } from "./ui.js";

export function drawCurve({ series: s, plan: p, bounds: win, rule, focus, unit, select }) {
  const [lo, hi] = win,
    n = hi - lo,
    W = $("plot").clientWidth,
    H = $("plot").clientHeight;
  if (W < 120 || H < 100) return;
  const small = W < 530,
    left = small ? 40 : 49,
    top = 21,
    right = W - (small ? 20 : 26),
    bot = H - 27;
  const r = p.rules[rule],
    vals = s.original.slice(lo, hi + 1).concat(s.restored.slice(lo, hi + 1));
  const min = Math.min(...vals),
    max = Math.max(...vals),
    raw = Math.max(1, (max - min) / 4.45);
  const base = 10 ** Math.floor(Math.log10(raw)),
    tick = base * [1, 2, 2.5, 4, 5, 8, 10].find((v) => v * base >= raw);
  let ymin = Math.floor(min / tick) * tick,
    ymax = Math.ceil(max / tick) * tick;
  if (ymax === ymin) {
    ymax += tick;
    ymin -= tick;
  }
  const X = (i) => left + ((right - left) * (i - lo)) / n,
    Y = (v) => bot - ((bot - top) * (v - ymin)) / (ymax - ymin);
  const line = (x, y, z, w, stroke, extra = "") =>
    `<line x1="${x}" x2="${z}" y1="${y}" y2="${w}" stroke="${stroke}" ${extra}/>`;
  const txt = (x, y, t, anchor = "middle", color = "#718294") =>
    `<text x="${x}" y="${y}" fill="${color}" text-anchor="${anchor}">${esc(t)}</text>`;
  const coords = (a) =>
    a
      .slice(lo, hi + 1)
      .map((v, j) => `${X(j + lo).toFixed(2)},${Y(v).toFixed(2)}`)
      .join(" ");
  let body = `<defs><linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#15a592" stop-opacity=".17"/><stop offset="100%" stop-color="#15a592" stop-opacity=".014"/></linearGradient></defs>`;
  for (let v = ymin; v <= ymax + 1e-6; v += tick) {
    body += line(left, Y(v), right, Y(v), "#e7edef") + txt(left - 10, Y(v) + 4, fmt(v), "end");
  }
  const count = small ? 3 : 6;
  for (let j = 0; j <= count; j++) {
    const ix = lo + Math.round((n * j) / count);
    body += txt(X(ix), bot + 21, clock(ix, p.step));
  }
  body += `<polygon points="${left},${bot} ${coords(s.original)} ${right},${bot}" fill="url(#shade)"/>`;
  if (r.limit >= ymin && r.limit <= ymax)
    body += line(
      left,
      Y(r.limit),
      right,
      Y(r.limit),
      "#d68c36",
      'stroke-dasharray="5 5" stroke-width="1.35"',
    );
  body += `<polyline points="${coords(s.original)}" fill="none" stroke="#0e9181" stroke-width="2.5" stroke-linejoin="round"/><polyline points="${coords(s.restored)}" fill="none" stroke="#476ccb" stroke-width="1.7" stroke-dasharray="5 4" stroke-linejoin="round"/>`;
  if (n <= 40)
    for (let i = lo; i <= hi; i++)
      body += `<circle cx="${X(i)}" cy="${Y(s.original[i])}" r="2.8" fill="#fff" stroke="#0e9181" stroke-width="1.7"/>`;
  const f = X(focus),
    label = Math.max(left + 25, Math.min(right - 25, f));
  body +=
    line(f, top, f, bot, "#789993", 'stroke-dasharray="3 4"') +
    `<circle cx="${f}" cy="${Y(s.original[focus])}" r="6.5" fill="#098575" stroke="#fff" stroke-width="2.5"/><rect x="${label - 24}" y="0" width="48" height="21" rx="5" fill="#18544e"/>` +
    txt(label, 14, clock(focus, p.step), "middle", "#fff");
  $("plot").innerHTML =
    `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="原始数据及归档还原读数曲线">${body}</svg>`;
  $("scope").textContent = `${clock(lo, p.step)} – ${clock(hi, p.step)}${unit ? "　" + unit : ""}`;
  const choose = (i) => select(Math.max(lo, Math.min(hi, i)));
  $("plot").onclick = (e) =>
    choose(
      lo +
        Math.round(
          ((e.clientX - $("plot").getBoundingClientRect().left - left) / (right - left)) * n,
        ),
    );
  $("plot").onkeydown = (e) => {
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      choose(focus + (e.key === "ArrowLeft" ? -1 : 1));
    }
  };
}
