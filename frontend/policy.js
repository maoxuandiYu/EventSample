// Pure functions shared by the editor, the curve view and the comparison table.
const ruleName = (r, p) => (r.width === 1 ? "单次读数" : `${r.width * p.step} 分钟均值`);
const ruleTitle = (r, p) => `${ruleName(r, p)} ${r.op} ${r.limit}`;
function dsl(p) {
  const goal = p.tolerance != null;
  return [
    `archive ${p.name}`,
    `grid ${p.step}m`,
    "scope day partial",
    goal
      ? `quality rmse <= ${p.tolerance}`
      : `budget ${p.budget} bytes${p.shared ? " shared" : ""}`,
    ...p.rules.map(
      (r) =>
        `keep ${r.name} when ${r.width === 1 ? "value" : `mean(${r.width * p.step}m)`} ${r.op} ${r.limit} via ${r.via}`,
    ),
    `minimize ${goal ? "bytes" : "rmse"}`,
    "end",
    "",
  ].join("\n");
}
function summary(r) {
  let bytes = 0,
    se = 0,
    n = 0,
    total = 0,
    bad = 0,
    shift = 0;
  for (const stat of r.stats) {
    bytes += stat.bytes;
    n += stat.original.length;
    se += stat.rmse ** 2 * stat.original.length;
    stat.answer.forEach((arr, k) =>
      arr.forEach((v, i) => {
        total++;
        bad += v !== stat.truth[k][i];
        shift += v !== stat.curve[k][i];
      }),
    );
  }
  return { bytes, n, total, bad, shift, rmse: Math.sqrt(se / n) };
}
function average(arr, i, width) {
  const xs = arr.slice(Math.max(0, i - width + 1), i + 1);
  return xs.reduce((a, b) => a + b, 0) / xs.length;
}

export { dsl, ruleName, ruleTitle, summary, average };
