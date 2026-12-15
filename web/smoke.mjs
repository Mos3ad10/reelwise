import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const output = new URL("../output/playwright/", import.meta.url);
await mkdir(output, { recursive: true });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
    reducedMotion: "reduce",
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("http://127.0.0.1:8000", { waitUntil: "domcontentloaded" });
  await page.locator("article").first().waitFor();
  const snapshot = await page.locator("body").ariaSnapshot();
  assert(snapshot.includes("Find movies"));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(
    () =>
      [...document.querySelectorAll("article img")]
        .slice(0, 6)
        .every((img) => img.complete),
    null,
    { timeout: 60000 },
  );
  await page.screenshot({
    path:
      decodeURI(output.pathname.slice(process.platform === "win32" ? 1 : 0)) +
      "discover.png",
  });
    assert(await page.locator("article img").evaluateAll(images => images.slice(0,6).every(image => image.naturalWidth > 0)));
  console.log("Posters loaded", await page.locator("article img").count());
  await page.getByRole("button", { name: "Next films" }).click();
  await page.locator("article button").nth(6).click();
  await page.getByRole("dialog").waitFor();
  assert(await page.getByRole("dialog").getByRole("link").count());
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Evaluation" }).click();
  await page.locator(".charts img").first().waitFor();
  await page.getByRole("button", { name: "Live logs" }).click();
  await page.getByText(/Latest 30/).waitFor();
  await page.getByRole("button", { name: "Discover" }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("article").first().waitFor();
  await page.waitForTimeout(600);
  const shot = async (name) =>
    page.screenshot({
      path:
        decodeURI(output.pathname.slice(process.platform === "win32" ? 1 : 0)) +
        name +
        ".png",
    });
  await shot("mobile");
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page
    .getByRole("textbox")
    .fill("Show me films starring Tom Holland, excluding Spider-Man films");
  const response = page.waitForResponse((r) => r.url().endsWith("/recommend"), {
    timeout: 260000,
  });
  await page.getByRole("button", { name: "Find movies" }).click();
  const data = await (await response).json();
  console.log("Search", data.method, data.ms, data.filters, data.degraded);
  if (process.argv.includes("--qwen"))
    assert(data.method === "Qwen" && !data.degraded && data.qwen.some(call => call.task === "Ranking" && call.selected));
  assert(data.strict > 0 && data.movies.length === 10);
  assert(data.displayed_poster_hits === 10 && !data.notice);
  for (const movie of data.movies) {
    assert(movie.cast.split("|").includes("Tom Holland"));
    assert(movie.poster === "https://image.tmdb.org/t/p/w500" + movie.poster_path);
    assert(movie.tmdb === "https://www.themoviedb.org/movie/" + movie.tmdb_id);
    const text = [movie.title,movie.genre,movie.cast,movie.overview,movie.keywords].join(" ").toLowerCase().replace(/[^a-z0-9]/g, "");
    assert(!text.includes("spiderman"));
  }
  await page.locator(".result").first().waitFor();
  await page.locator(".shelf").scrollIntoViewIfNeeded();
  await page.waitForTimeout(600);
  await shot("results");
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.getByRole("button", { name: "Clear" }).click();
  await page.getByText("In the spotlight").waitFor();
  assert.deepEqual(errors, []);
  console.log("Browser checks passed");
} finally {
  await browser.close();
}

