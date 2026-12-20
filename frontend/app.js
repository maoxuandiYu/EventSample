import { api, save } from "./api.js";
import { drawCurve } from "./chart.js";
import { dsl, ruleName, ruleTitle, summary, average } from "./policy.js";
import { $, all, esc, icon, routeText, fmt, clock, option, viaOptions, pill, table } from "./ui.js";

all("[data-i]").forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.i)));
all("[data-icon]").forEach((el) => (el.outerHTML = icon(el.dataset.icon, 16)));
let dataStore,
  draft,
  result,
  originalSet,
  originalPlan,
  busy = false,
  which = 0,
  focus = 0,
  zoom = false,
  win = [0, 287],
  pane = "details",
  filter = "all",
  rule = 0,
  page = 0,
  records = [],
  seq = 0,
  tooltipTimer,
  hitIndex = 0,
  formatSource = "",
  formSnapshot = "";
const status = (s) => {
  clearTimeout(tooltipTimer);
  $("toast").textContent = s;
  $("toast").hidden = false;
  tooltipTimer = setTimeout(() => ($("toast").hidden = true), 2800);
};
const msg = (id, s = "") => {
  $(id).textContent = s;
  $(id).hidden = !s;
};
function source() {
  return formSnapshot === dsl(draft) && formatSource ? formatSource : dsl(draft);
}
function setDraft(p, src = "") {
  draft = structuredClone(p);
  formatSource = src;
  formSnapshot = dsl(draft);
}
function current() {
  return result?.stats[which];
}
function checkedDay() {
  return $("day").value;
}
function currentUnit() {
  return result?.set.sample ? "ppm" : "";
}
function updateState() {
  const old =
    result &&
    (result.source !== source() || result.day !== checkedDay() || result.set !== dataStore);
  msg(
    "notice",
    busy
      ? "正在选择编码方案并回读数据库，请稍候…"
      : old
        ? "数据或策略已修改。下方图表仍是上次归档结果，运行后将更新并显示变更对比。"
        : "",
  );
  for (const key of [
    "exports",
    "run",
    "day",
    "target",
    "amount",
    "edit",
    "ruleEdit",
    "manage",
    "import",
    "runs",
  ])
    $(key).disabled = busy || (key === "exports" && (!result || old));
  all("#rulelist select").forEach((el) => (el.disabled = busy));
  $("run").innerHTML = busy ? "正在归档…" : icon("play", 16) + "运行归档";
}
function meta() {
  $("filename").innerHTML =
    icon("file", 16) + (dataStore.sample ? "教室 CO₂ · " : "") + esc(dataStore.name);
  $("sample").hidden = !dataStore.sample;
  $("datasetInfo").textContent =
    `${Object.keys(dataStore.data[checkedDay()]).length} 个测点　·　每 ${dataStore.step} 分钟`;
}
function useFile(set, day) {
  dataStore = set;
  $("day").innerHTML = Object.keys(set.data)
    .sort()
    .reverse()
    .map((d) => option(d, d, day))
    .join("");
  meta();
}
function renderSettings() {
  const q = draft.tolerance != null;
  $("target").value = q ? "quality" : draft.shared ? "shared" : "single";
  $("caplabel").textContent = q
    ? "每测点均方根误差上限"
    : draft.shared
      ? "每日共享预算"
      : "每测点每日预算";
  $("amount").value = q ? draft.tolerance : draft.budget;
  $("amount").min = q ? 0 : 1;
  $("amount").step = q ? "any" : 1;
  $("unit").textContent = q ? (dataStore.sample ? "ppm" : "RMSE") : "B";
  $("count").textContent = draft.rules.length;
  $("rulelist").innerHTML = draft.rules
    .map(
      (r, i) =>
        `<div class="policy"><b>${esc(ruleName(r, draft))}</b><span>${esc(r.op)} ${r.limit}</span><select aria-label="${esc(r.name)} 读取要求" data-vi="${i}">${viaOptions(r.via)}</select></div>`,
    )
    .join("");
  all("[data-vi]").forEach(
    (el) =>
      (el.onchange = () => {
        draft.rules[el.dataset.vi].via = el.value;
        updateState();
      }),
  );
  updateState();
}
$("target").onchange = () => {
  const mode = $("target").value;
  draft.tolerance = mode === "quality" ? 2 : null;
  draft.shared = mode === "shared";
  draft.budget = draft.shared ? 432 : 144;
  renderSettings();
};
$("amount").oninput = () => {
  const a = $("amount").value;
  if (draft.tolerance != null) draft.tolerance = a === "" ? "" : Number(a);
  else draft.budget = a === "" ? "" : Number(a);
  updateState();
};
$("day").onchange = () => {
  meta();
  updateState();
};
const metric = (iconName, title, value, unit, tag = "") =>
  `<div class="metric"><div class="title">${icon(iconName, 17)}${title}</div><div class="value">${value}<small>${unit}</small>${tag}</div></div>`;
function metrics() {
  if (!result) {
    $("metrics").innerHTML = ["读数总量", "归档载荷", "均方根误差", "规则核验"]
      .map((v, i) => metric(["database", "box", "wave", "shield"][i], v, "—", ""))
      .join("");
    return;
  }
  const { bytes, n, rmse, total, bad } = result.sum,
    p = result.plan;
  const cap = p.shared ? p.budget : p.budget * result.stats.length;
  $("metrics").innerHTML =
    metric("database", "原始读数", n.toLocaleString(), "条") +
    metric(
      "box",
      "归档载荷",
      bytes.toLocaleString(),
      p.tolerance != null ? "B" : `/ ${cap.toLocaleString()} B`,
    ) +
    metric("wave", "均方根误差", rmse.toFixed(3), currentUnit()) +
    metric(
      "shield",
      "规则核验",
      (total - bad).toLocaleString(),
      "项",
      pill(bad ? `${bad} 项不符` : "全部一致", bad ? "warn" : ""),
    );
}
async function run(auto = false) {
  if (busy) return;
  busy = true;
  msg("alert");
  updateState();
  const day = checkedDay();
  try {
    const src = source(),
      rooms = dataStore.data[day];
    if (!rooms) throw new Error("请选择需要归档的日期。");
    const r = await api("run", { source: src, rooms, day });
    r.sum = summary(r);
    r.set = dataStore;
    r.id = ++seq;
    r.at = new Date().toLocaleTimeString("zh-CN", { hour12: false });
    const prev = records.find((v) => v.day === day && v.set === dataStore);
    records.unshift(r);
    records.length = Math.min(records.length, 10);
    showResult(r, prev && !auto ? "diff" : "details");
    if (!auto) status(`已生成归档，已核验 ${r.sum.total.toLocaleString()} 项判断`);
  } catch (err) {
    msg("alert", err.message);
  } finally {
    busy = false;
    updateState();
  }
}
function showResult(r, tab) {
  const retain =
    result && result.set === r.set && result.day === r.day
      ? { hall: current().name, rule: result.plan.rules[rule].name, focus, zoom }
      : null;
  result = r;
  useFile(r.set, r.day);
  setDraft(r.plan, r.source);
  $("point").innerHTML = r.stats
    .map((s, i) => option(i, r.set.sample ? `${s.name} 教室` : s.name, 0))
    .join("");
  let preferred = r.stats.findIndex((s) =>
    s.curve.some((a, k) => a.some((v, i) => v !== s.answer[k][i])),
  );
  if (preferred < 0)
    preferred = Math.max(
      0,
      r.stats.findIndex((s) => s.name === "B"),
    );
  if (retain)
    preferred = Math.max(
      0,
      r.stats.findIndex((s) => s.name === retain.hall),
    );
  $("point").value = preferred;
  pane = tab;
  metrics();
  renderSettings();
  changePoint();
  if (retain) {
    focus = retain.focus;
    zoom = retain.zoom;
    rule = Math.max(
      0,
      r.plan.rules.findIndex((t) => t.name === retain.rule),
    );
    page = Math.floor(focus / 8);
    setWindow();
    bottom();
  }
}
function changePoint() {
  which = Number($("point").value);
  const s = current();
  let hit = -1;
  rule = 0;
  for (let k = 0; k < s.curve.length; k++) {
    hit = s.curve[k].findIndex((v, i) => v !== s.answer[k][i]);
    if (hit >= 0) {
      rule = k;
      break;
    }
  }
  hitIndex = hit;
  zoom = hit >= 0 && result.plan.step <= 15;
  focus = hit >= 0 ? hit : s.original.indexOf(Math.max(...s.original));
  filter = "all";
  page = Math.floor(focus / 8);
  setWindow();
  bottom();
}
function setWindow() {
  if (!result) return;
  const n = current().original.length,
    radius = Math.round(60 / result.plan.step);
  const start = Math.max(0, Math.min(focus - radius, n - 1 - radius * 2));
  win = zoom ? [start, Math.min(n - 1, start + radius * 2)] : [0, n - 1];
  all("[data-range]").forEach((b) =>
    b.classList.toggle("active", b.dataset.range === (zoom ? "focus" : "all")),
  );
  draw();
}
$("point").onchange = changePoint;
$("run").onclick = () => run();
all("[data-range]").forEach(
  (b) =>
    (b.onclick = () => {
      zoom = b.dataset.range === "focus";
      setWindow();
    }),
);
function cursor() {
  const s = current(),
    p = result.plan,
    i = focus,
    x = s.original[i],
    y = s.restored[i],
    u = currentUnit();
  $("cursor").innerHTML =
    `<strong>${clock(i, p.step)}</strong><span>原始 <strong>${fmt(x)}</strong></span><span>还原 <strong>${fmt(y)}</strong></span><span class="err">绝对误差 <strong>${fmt(Math.abs(y - x), 3)} ${u}</strong></span>`;
  let k = s.curve.findIndex((arr, j) => arr[i] !== s.answer[j][i]);
  if (k < 0) k = rule;
  const r = p.rules[k],
    a = average(s.original, i, r.width),
    b = average(s.restored, i, r.width),
    hit = a !== b && s.answer[k][i] !== s.curve[k][i];
  $("detail").innerHTML =
    `${icon(hit ? "tag" : "shield", 17)}<span>${esc(ruleName(r, p))} · 原始 ${fmt(a)}，还原 ${fmt(b)}　${routeText[s.routes[k]]}确认${s.answer[k][i] ? "满足" : "不满足"} ${esc(r.op)} ${r.limit} 的条件</span>` +
    `<button class="link" id="jump">${!hit && hitIndex >= 0 ? "定位差异" : "查看明细"} ${icon("right", 15)}</button>`;
  $("jump").onclick = () => {
    if (!hit && hitIndex >= 0) {
      focus = hitIndex;
      zoom = true;
      setWindow();
    } else {
      pane = "details";
      page = Math.floor(focus / 8);
      rule = k;
      filter = "all";
      bottom();
      document.querySelector(".bottom").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  };
}

function draw() {
  if (!result) return;
  drawCurve({
    series: current(),
    plan: result.plan,
    bounds: win,
    rule,
    focus,
    unit: currentUnit(),
    select(index) {
      focus = index;
      draw();
    },
  });
  cursor();
}
new ResizeObserver(draw).observe($("plot"));
function makeDetails() {
  const s = current(),
    p = result.plan,
    r = p.rules[rule];
  $("filterbox").innerHTML =
    `<select id="selectrule" aria-label="核验规则">${p.rules.map((v, k) => option(k, ruleTitle(v, p), rule)).join("")}</select><select id="viewfilter" aria-label="筛选核验记录">${option("all", "全部记录", filter)}${option("hits", "满足条件", filter)}${option("fixed", "曲线判断有差异", filter)}</select>`;
  $("selectrule").onchange = () => {
    rule = Number($("selectrule").value);
    page = Math.floor(focus / 8);
    filter = "all";
    draw();
    bottom();
  };
  $("viewfilter").onchange = () => {
    filter = $("viewfilter").value;
    page = 0;
    bottom();
  };
  const indices = s.original
    .map((_, i) => i)
    .filter((i) =>
      filter === "hits"
        ? s.answer[rule][i]
        : filter === "fixed"
          ? s.answer[rule][i] !== s.curve[rule][i]
          : true,
    );
  if (!indices.length) {
    $("table").innerHTML = '<div class="blank">当前测点和规则下没有符合筛选条件的记录。</div>';
    return;
  }
  const pages = Math.ceil(indices.length / 8);
  page = Math.min(pages - 1, page);
  const rows = indices.slice(page * 8, page * 8 + 8).map((i) => {
    const ok = s.answer[rule][i],
      fixed = ok !== s.curve[rule][i];
    let row = [
      `<button data-ix="${i}">${clock(i, p.step)}</button>`,
      fmt(s.original[i]),
      fmt(s.restored[i]),
      fmt(average(s.original, i, r.width)),
      fmt(average(s.restored, i, r.width)),
      fixed ? pill("判断偏差", "warn") : ok ? "满足" : "不满足",
      `${ok ? "满足" : "不满足"}　${pill(routeText[s.routes[rule]], s.routes[rule] === "curve" ? "muted" : "")}`,
    ];
    row.cls = i === focus;
    return row;
  });
  $("table").innerHTML =
    table(
      ["时间", "原始读数", "还原读数", "原始判定值", "还原判定值", "曲线复算", "归档判断与来源"],
      rows,
    ) +
    `<div class="pagination"><small>共 ${indices.length} 条 · ${esc(s.name)}</small><button id="prev" ${page ? "" : "disabled"}>上一页</button>${page + 1} / ${pages}<button id="next" ${page === pages - 1 ? "disabled" : ""}>下一页</button></div>`;
  $("prev").onclick = () => {
    page--;
    bottom();
  };
  $("next").onclick = () => {
    page++;
    bottom();
  };
  all("[data-ix]").forEach(
    (el) =>
      (el.onclick = () => {
        focus = Number(el.dataset.ix);
        setWindow();
        bottom();
        $("chartcard").scrollIntoView({ behavior: "smooth", block: "nearest" });
      }),
  );
}
function compareResults(prev) {
  const summaryRows = [
    ["归档载荷", prev.sum.bytes, result.sum.bytes, "B"],
    ["均方根误差", prev.sum.rmse, result.sum.rmse, currentUnit()],
    ["曲线复算差异", prev.sum.shift, result.sum.shift, "项"],
    ["归档判断差异", prev.sum.bad, result.sum.bad, "项"],
    ...result.stats.map((s) => [
      `${s.name} · 空间`,
      prev.stats.find((v) => v.name === s.name).bytes,
      s.bytes,
      "B",
    ]),
  ];
  const before = dsl(prev.plan).trim().split("\n"),
    after = dsl(result.plan).trim().split("\n");
  const rm = before.filter((x) => !after.includes(x)),
    add = after.filter((x) => !before.includes(x));
  $("table").innerHTML =
    table(
      ["指标", `上次 · ${prev.at}`, `本次 · ${result.at}`, "变化量"],
      summaryRows.map(([l, a, b, u]) => [
        esc(l),
        `${fmt(a, 3)} ${u}`,
        `${fmt(b, 3)} ${u}`,
        `${b - a > 0 ? "+" : ""}${fmt(b - a, 3)} ${u}`,
      ]),
    ) +
    `<div class="compare">${rm.length + add.length ? rm.map((l) => `<code class="del">− ${esc(l)}</code>`).join("") + add.map((l) => `<code>+ ${esc(l)}</code>`).join("") : "两次运行的规则相同。"}</div>`;
}
function bottom() {
  if (!result) return;
  all("[data-pane]").forEach((b) => b.classList.toggle("active", b.dataset.pane === pane));
  $("filterbox").innerHTML = "";
  if (pane === "details") makeDetails();
  if (pane === "share") {
    $("table").innerHTML = table(
      [
        "测点",
        "编码方案",
        "数据载荷",
        "均方根误差",
        ...result.plan.rules.map((r) => ruleName(r, result.plan)),
      ],
      result.stats.map((s, i) => [
        `<button data-pt="${i}">${esc(s.name)}</button>`,
        esc(s.encoder),
        `${s.bytes} B`,
        s.rmse.toFixed(3),
        ...s.routes.map((x) => pill(routeText[x], x === "curve" ? "muted" : "")),
      ]),
    );
    all("[data-pt]").forEach(
      (b) =>
        (b.onclick = () => {
          $("point").value = b.dataset.pt;
          pane = "details";
          changePoint();
        }),
    );
  }
  if (pane === "diff") {
    const prev = records.filter(
      (r) => r.id !== result.id && r.set === result.set && r.day === result.day,
    );
    if (!prev.length) {
      $("table").innerHTML =
        '<div class="blank">修改策略后再次运行，即可比较同一份数据的精度、空间和规则变化。</div>';
      return;
    }
    $("filterbox").innerHTML =
      `<select id="compare" aria-label="选择比较的运行">${prev.map((r) => option(r.id, `运行 ${r.id} · ${r.at}`, prev[0].id)).join("")}</select>`;
    $("compare").onchange = () =>
      compareResults(prev.find((r) => r.id === Number($("compare").value)));
    compareResults(prev[0]);
  }
}
all("[data-pane]").forEach(
  (b) =>
    (b.onclick = () => {
      pane = b.dataset.pane;
      bottom();
    }),
);
const dlg = $("dialog");
function modal(title, markup, footer = "") {
  $("dialogTitle").textContent = title;
  $("dcontent").innerHTML = markup;
  $("dbottom").innerHTML = footer;
  msg("dmsg");
  if (!dlg.open) dlg.showModal();
  $("close").onclick = () => dlg.close();
}
dlg.addEventListener("click", (e) => {
  if (e.target === dlg && e.clientX < dlg.getBoundingClientRect().left) dlg.close();
});
function editor(mode) {
  let temp = structuredClone(draft),
    raw = source();
  modal(
    "编辑归档策略",
    `<div class="row"><div class="seg"><button id="form">条件编辑</button><button id="text">DSL 源码</button></div><div class="push"></div><button id="readRule" class="link">${icon("upload", 15)}导入 .es</button><input type="file" accept=".es,.txt" id="esfile" hidden></div><div id="editBody"></div>`,
    `<button id="saveES" class="link">${icon("download", 15)}保存规则</button><div class="push"></div><button id="apply" class="btn">应用</button><button class="btn accent" id="applyRun">应用并运行</button>`,
  );
  const read = () => {
    if (mode === "text") return $("src").value;
    const copy = structuredClone(temp);
    copy.rules = all(".rline").map((row) => {
      const [name, window, op, limit, via] = all("input,select", row).map((el) => el.value.trim());
      if (!name.match(/^[A-Za-z_]\w*$/))
        throw new Error("请用英文字母、数字和下划线命名，首位不能是数字。");
      if (!/^-?\d+$/.test(limit) || !/^\d+$/.test(window))
        throw new Error("统计窗口和阈值都要填写整数。");
      return { name, width: Number(window) / copy.step, op, limit: Number(limit), via };
    });
    return JSON.stringify(copy.rules) === JSON.stringify(temp.rules) ? raw : dsl(copy);
  };
  const validate = async () => {
    const src = read();
    const p = await api("check", { source: src });
    if (p.step !== dataStore.step)
      throw new Error(`grid 应为 ${dataStore.step}m，与已选数据一致。`);
    raw = src;
    temp = p;
    msg("dmsg");
  };
  function drawEditor() {
    $("form").classList.toggle("active", mode === "form");
    $("text").classList.toggle("active", mode === "text");
    if (mode === "text") {
      $("editBody").innerHTML =
        `<textarea id="src" spellcheck="false" aria-label="DSL 源码"></textarea><div class="hint">curve 仅用曲线复算，tag 保存独立标签，both 同时保留两者。auto 允许自动选择，也可以借助纠正位恢复判断。滚动窗口在每天开始时重置。</div><button class="link" id="verify">${icon("check")} 校验语法</button> <span id="passed" class="tag" hidden>校验通过</span>`;
      $("src").value = raw;
      $("src").oninput = () => {
        $("passed").hidden = true;
        msg("dmsg");
      };
      $("verify").onclick = () =>
        validate()
          .then(() => ($("passed").hidden = false))
          .catch((e) => msg("dmsg", e.message));
    } else {
      $("editBody").innerHTML =
        `<p class="hint">窗口填采样间隔（${temp.step} 分钟）表示单次读数，其他窗口使用滚动均值。每天起始时段按已有样本计算。</p><div class="re labels"><small>规则名</small><small>窗口（分钟）</small><small>条件</small><small>阈值</small><small>读取方式</small></div>` +
        temp.rules
          .map(
            (r, i) =>
              `<div class="re rline"><input aria-label="规则名 ${i + 1}" value="${esc(r.name)}"><input aria-label="窗口分钟 ${i + 1}" type="number" value="${r.width * temp.step}" step="${temp.step}"><select aria-label="条件 ${i + 1}">${[">", ">=", "<", "<="].map((op) => option(op, op, r.op)).join("")}</select><input aria-label="阈值 ${i + 1}" type="number" value="${r.limit}"><select aria-label="读取方式 ${i + 1}">${viaOptions(r.via)}</select><button aria-label="移除规则 ${i + 1}" class="icon" data-rm="${i}" ${temp.rules.length === 1 ? "disabled" : ""}>${icon("x")}</button></div>`,
          )
          .join("") +
        `<button id="newRule" class="link pad" ${temp.rules.length >= 4 ? "disabled" : ""}>${icon("plus")}添加规则</button><p class="hint">最多 4 条规则。选择“曲线”要求只看还原数据就能算对；选择“标签”会单独保存原始判断。选择“两者”可同时满足这两项要求。</p>`;
      const revise = async (fn) => {
        try {
          await validate();
          fn();
          raw = dsl(temp);
          drawEditor();
        } catch (e) {
          msg("dmsg", e.message);
        }
      };
      $("newRule").onclick = () =>
        revise(() => {
          let i = 1;
          while (temp.rules.some((r) => r.name === "rule_" + i)) i++;
          temp.rules.push({ name: "rule_" + i, width: 1, op: ">", limit: 1000, via: "auto" });
        });
      all("[data-rm]").forEach(
        (b) => (b.onclick = () => revise(() => temp.rules.splice(Number(b.dataset.rm), 1))),
      );
    }
  }
  for (const id of ["form", "text"])
    $(id).onclick = async () => {
      if (mode !== id)
        try {
          await validate();
          mode = id;
          drawEditor();
        } catch (e) {
          msg("dmsg", e.message);
        }
    };
  $("readRule").onclick = () => $("esfile").click();
  $("esfile").onchange = async () => {
    const f = $("esfile").files[0];
    if (!f) return;
    raw = await f.text();
    mode = "text";
    drawEditor();
  };
  $("saveES").onclick = async () => {
    try {
      await validate();
      save(new Blob([raw]), temp.name + ".es");
    } catch (e) {
      msg("dmsg", e.message);
    }
  };
  for (const id of ["apply", "applyRun"])
    $(id).onclick = async () => {
      try {
        await validate();
        setDraft(temp, raw);
        renderSettings();
        dlg.close();
        if (id === "applyRun") run();
      } catch (e) {
        msg("dmsg", e.message);
      }
    };
  drawEditor();
}
$("edit").onclick = () => editor("text");
$("manage").onclick = $("ruleEdit").onclick = () => editor("form");
const menu = (on) => {
  $("menu").hidden = !on;
  $("exports").setAttribute("aria-expanded", String(on));
};
$("exports").onclick = () => menu($("menu").hidden);
document.addEventListener("click", (e) => {
  if (!e.target.closest(".drop")) menu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
});
all("[data-file]").forEach(
  (b) =>
    (b.onclick = () => {
      const k = b.dataset.file;
      const blob =
        k === "es"
          ? new Blob([result.source])
          : new Blob([Uint8Array.from(atob(result[k]), (ch) => ch.charCodeAt(0))]);
      save(blob, `${result.plan.name}_${result.day}.${k}`);
      menu(false);
    }),
);
$("import").onclick = () => {
  modal(
    "导入测点数据",
    `<label class="filedrop" id="filearea" for="file">${icon("upload", 28)}<strong id="picked">选择文件或拖放到这里</strong><span>CSV 或 Excel 工作簿（.xlsx） · 最大 10 MB</span></label>
 <input type="file" id="file" accept=".csv,.xlsx" hidden><div class="hint">长表使用 hall、date、time、value 四列，也可用“测点、日期、时间、数值”。只读取工作簿第一张表。每个测点需提供一个或多个完整自然日的整数读数，间隔支持 5、10、15、30 或 60 分钟。</div>
 <div class="row"><a href="/template.xlsx" download="EventSample_template.xlsx">下载 Excel 模板</a><div class="push"></div><button id="sampleReset" class="link">打开内置教室数据</button></div>`,
    '<button class="btn" id="cancel">取消</button><button class="btn accent" id="applyImport">导入文件</button>',
  );
  let file;
  const choose = (f) => {
    if (!f) return;
    file = f;
    $("picked").textContent = f.name;
    msg("dmsg");
  };
  $("file").onchange = (e) => choose(e.target.files[0]);
  $("filearea").ondragover = (e) => e.preventDefault();
  $("filearea").ondrop = (e) => {
    e.preventDefault();
    choose(e.dataTransfer.files[0]);
  };
  $("cancel").onclick = () => dlg.close();
  $("sampleReset").onclick = () => {
    useFile(originalSet, "2024-07-11");
    setDraft(originalPlan);
    renderSettings();
    dlg.close();
    run();
  };
  $("applyImport").onclick = async () => {
    if (!file || file.size > 10 * 1024 ** 2) {
      msg("dmsg", "请先选择一个不超过 10 MB 的文件。");
      return;
    }
    const btn = $("applyImport");
    btn.disabled = true;
    btn.textContent = "正在校验…";
    try {
      const src = await new Promise((resolve, reject) => {
        const x = new FileReader();
        x.onload = () => resolve(x.result.split(",")[1]);
        x.onerror = () => reject(new Error("无法读取文件。"));
        x.readAsDataURL(file);
      });
      const loaded = await api("import", { name: file.name, file: src });
      loaded.name = file.name;
      loaded.sample = false;
      useFile(loaded, Object.keys(loaded.data).sort().at(-1));
      if (draft.step !== loaded.step) {
        const policy = structuredClone(originalPlan);
        policy.name = "measurements";
        policy.step = loaded.step;
        policy.rules = [{ name: "reading", width: 1, op: ">", limit: 1000, via: "auto" }];
        policy.shared = false;
        policy.budget = 144;
        setDraft(policy);
      }
      result = null;
      $("point").innerHTML = "";
      $("plot").innerHTML = '<div class="blank">确认日期和策略后，点击「运行归档」查看曲线。</div>';
      $("scope").textContent = "";
      $("cursor").textContent = "";
      $("detail").textContent = "等待运行 · 请核对读取要求和阈值是否适合新数据。";
      $("filterbox").innerHTML = "";
      $("table").innerHTML = '<div class="blank">运行后显示每条规则的核验结果。</div>';
      metrics();
      renderSettings();
      dlg.close();
      msg("alert");
      status(`导入成功，共 ${Object.keys(loaded.data).length} 天`);
    } catch (e) {
      msg("dmsg", e.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "导入文件";
    }
  };
};
$("runs").onclick = () => {
  modal(
    "本次会话的运行记录",
    '<p class="hint">保留最近 10 次运行。刷新页面会清空记录，请先导出需要的归档。</p>' +
      records
        .map(
          (r, i) =>
            `<button class="historyitem" data-history="${i}"><strong>${esc(r.set.name)} · ${r.day}<small>运行 ${r.id}　${r.at}　${r.stats.length} 个测点</small></strong><span>${r.sum.bytes} B　RMSE ${r.sum.rmse.toFixed(3)}　${r === result ? "当前" : "打开 →"}</span></button>`,
        )
        .join(""),
  );
  all("[data-history]").forEach(
    (b) =>
      (b.onclick = () => {
        showResult(records[b.dataset.history], "details");
        dlg.close();
        msg("alert");
      }),
  );
};
$("help").onclick = () =>
  modal(
    "使用帮助",
    `<section class="article"><h3>1　选择数据与日期</h3><p>内置数据来自塞浦路斯三间大学教室，记录 CO₂ 浓度。切换日期后点击运行。导入自己的数据时可先下载 Excel 模板。</p>
<h3>2　确定要保留的判断</h3><p>打开规则编辑，可修改比较符、阈值和窗口。选择“曲线”适用于需要自行复算的报表。“标签”允许单独读取原始判断。“两者”同时保留两种能力。“自动”会尝试曲线、独立标签或少量纠正位。</p>
<h3>3　运行与核验</h3><p>点击曲线或用方向键查看时刻。原始和还原判定值按所选规则计算。数据载荷仅统计实际编码记录。均方根误差越小，曲线整体越接近原值。日初滚动均值按当天现有读数计算。</p>
<h3>4　保存结果</h3><p>导出 SQLite 保存策略与压缩记录。核验表中 raw、curve、answer 分别表示原始判断、仅凭曲线复算的判断和归档查询的最终判断。修改规则后再次运行可查看差异。</p>
<p>样例阈值只用于实验。服务仅监听本机，刷新后不保留本次会话记录。</p></section>`,
  );
$("home").onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
async function init() {
  metrics();
  try {
    const { sample, plan, source: src } = await api("start");
    originalSet = { ...sample, name: "rooms.csv", sample: true };
    originalPlan = plan;
    $("network").textContent = "本地服务已连接";
    useFile(originalSet, "2024-07-11");
    setDraft(plan, src);
    renderSettings();
    await run(true);
  } catch (e) {
    $("network").textContent = "服务未连接";
    msg("alert", e.message + " · 请确认本地服务已启动。");
  }
}
init();
