// Run from the repository root with: uv run --locked python -m tests.browser
const { chromium } = require("playwright-core");
const path = require("node:path"),
  fs = require("node:fs"),
  assert = require("node:assert/strict");
const output = path.resolve(__dirname, "../../runs/screenshots");
fs.mkdirSync(output, { recursive: true });
const byId = (p, id) => p.locator("#" + id);
async function exercise() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 1030 } });
    p.setDefaultTimeout(20000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    const snapshot = (name, fullPage = false) =>
      p.screenshot({ path: path.join(output, name + ".png"), fullPage });
    const waitForRun = async (task) => {
      const promise = p.waitForResponse((r) => r.url().endsWith("/api/run"));
      await task();
      const reply = await promise;
      assert.equal(reply.status(), 200);
      await p.waitForFunction(() => !document.querySelector("#run").disabled);
      return reply.json();
    };
    const initial = await waitForRun(() =>
      p.goto(process.env.EVENTSAMPLE_URL || "http://127.0.0.1:8771/"),
    );
    assert.equal(
      initial.stats.reduce((n, s) => n + s.bytes, 0),
      430,
    );
    assert.equal(initial.stats[1].routes[1], "tag");
    assert.equal(initial.stats[1].curve[1][134], 0);
    assert.equal(initial.stats[1].answer[1][134], 1);
    assert.match(await byId(p, "detail").innerText(), /1,001.33/);
    await p.waitForSelector("#plot svg");
    await snapshot("01-workbench");
    await p.click("#edit");
    assert.match(await p.inputValue("#src"), /keep quarter/);
    await p.click("#verify");
    await p.waitForSelector("#passed:visible");
    await snapshot("02-policy");
    await p.fill("#src", (await p.inputValue("#src")).replace("mean(15m)", "mean(13m)"));
    await p.click("#verify");
    await p.waitForSelector("#dmsg:visible");
    assert.match(await p.innerText("#dmsg"), /整数倍/);
    await p.click("#close");
    await p.selectOption('[data-vi="1"]', "curve");
    assert.equal(await p.isDisabled("#exports"), true);
    const adjusted = await waitForRun(() => p.click("#run"));
    assert.deepEqual(
      adjusted.stats.map((s) => s.bytes),
      [138, 157, 133],
    );
    assert.equal(adjusted.stats[1].curve[1][134], 1);
    await p.waitForSelector("#compare");
    assert.match(await p.innerText("#table"), /428 B/);
    assert.equal(await p.inputValue("#point"), "1");
    await p.locator("#toast").waitFor({ state: "hidden" });
    await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await snapshot("03-comparison");
    await p.evaluate(() => window.scrollTo(0, 0));
    await p.click("#exports");
    const dl = p.waitForEvent("download");
    await p.click('[data-file="sqlite"]');
    const file = await dl;
    const content = fs.readFileSync(await file.path());
    assert.equal(content.toString("ascii", 0, 15), "SQLite format 3");
    await p.click("#import");
    const evt = p.waitForEvent("download");
    await p.click("#dialog a[download]");
    const template = await evt;
    const input = fs.readFileSync(await template.path());
    await p.setInputFiles("#file", {
      name: "sensor.xlsx",
      mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      buffer: input,
    });
    await p.click("#applyImport");
    await p.waitForSelector("#dialog", { state: "hidden" });
    assert.match(await p.innerText("#filename"), /sensor.xlsx/);
    const imported = await waitForRun(() => p.click("#run"));
    assert.deepEqual(
      imported.stats.map((s) => s.bytes),
      [138, 157, 133],
    );
    await p.click("#manage");
    await p.click("#newRule");
    await p.waitForSelector('[aria-label="规则名 4"]');
    await p.click('[data-rm="3"]');
    await p.waitForFunction(() => document.querySelectorAll(".rline").length === 3);
    await p.click("#apply");
    await p.click("#runs");
    await p.click('[data-history="2"]');
    assert.match(await p.innerText("#metrics"), /430/);
    await p.selectOption("#target", "quality");
    const quality = await waitForRun(() => p.click("#run"));
    assert.ok(quality.stats.every((r) => r.rmse <= 2));
    await p.click("#runs");
    await p.click('[data-history="3"]');
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForFunction(
      () => Number(document.querySelector("#plot svg").getAttribute("width")) < 400,
    );
    assert.equal(await p.evaluate(() => document.documentElement.scrollWidth <= 390), true);
    await p.locator("#toast").waitFor({ state: "hidden" });
    await snapshot("04-mobile", true);
    assert.deepEqual(errors, []);
    console.log(
      "OK | original and revised decisions, DSL diagnostics, SQLite download, Excel roundtrip, history, quality mode and mobile",
    );
  } finally {
    await browser.close();
  }
}
exercise().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
