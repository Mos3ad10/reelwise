import { chromium } from "playwright";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const out = new URL("../output/playwright/", import.meta.url);
await mkdir(out, { recursive: true });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({
    viewport: { width: 1104, height: 621 },
    reducedMotion: "reduce",
  });
  await page.goto(new URL("../presentation/index.html", import.meta.url).href);
  const n = await page.locator("section").count();
  assert(n >= 6);
  for (let i = 0; i < n; i++) {
    const slide = page.locator("section:visible");
    await slide.waitFor();
    assert.equal(await slide.count(), 1);
    assert.equal(await slide.getAttribute("id"), "s" + (i + 1));
    assert(
      await slide.evaluate(
        (e) =>
          e.scrollHeight <= e.clientHeight + 1 &&
          e.scrollWidth <= e.clientWidth + 1 &&
          [...e.children].every(child => { const r=child.getBoundingClientRect(), box=e.getBoundingClientRect(); return r.top >= box.top + 15 && r.bottom <= box.bottom - 35; }) &&
          [...e.querySelectorAll("img")].every((i) => i.naturalWidth > 0),
      ),
    );
    await page.screenshot({
      path: fileURLToPath(new URL("slide-" + (i + 1) + ".png", out)),
    });
    await page.keyboard.press("ArrowRight");
  }
  await page.keyboard.press("Home");
  assert.equal(await page.locator("section:visible").getAttribute("id"), "s1");
  console.log(n, "slides passed");
} finally {
  await browser.close();
}
