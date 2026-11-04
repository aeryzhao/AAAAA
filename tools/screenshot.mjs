/**
 * 生成 README 展示图（输出到 docs/screenshots/，2 倍像素，建议再压缩）
 * 用法：python3 -m http.server 8765 然后 node tools/screenshot.mjs
 * 压缩：sips -Z 1800 docs/screenshots/overview.jpg && sips -s formatOptions 82 <file>.jpg
 */
import { chromium } from 'playwright';
import fs from 'fs';

const out = 'docs/screenshots';
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch();

const desktop = await browser.newContext({ viewport: { width: 1600, height: 1360 }, deviceScaleFactor: 2 });
const page = await desktop.newPage();
await page.goto('http://localhost:8765/index.html', { waitUntil: 'networkidle' });
await page.waitForSelector('.card');
await page.waitForTimeout(2500);

// 1. 首屏全景
await page.screenshot({ path: `${out}/overview.jpg`, type: 'jpeg', quality: 95 });

// 2. 详情弹窗
await page.click('.card');
await page.waitForTimeout(1600);
await page.screenshot({ path: `${out}/detail.jpg`, type: 'jpeg', quality: 95 });
await page.keyboard.press('Escape');
await page.waitForTimeout(600);

// 3. 距离同心圆（选中中心城市）
const city = await page.evaluate(() => {
  const sel = document.getElementById('centerSelect');
  const opt = [...sel.options].find((o) => o.value && o.value.includes('北京')) || sel.options[1];
  sel.value = opt.value;
  sel.dispatchEvent(new Event('change', { bubbles: true }));
  return opt.textContent;
});
await page.waitForTimeout(2200);
await page.locator('#mapStage').screenshot({ path: `${out}/map-rings.jpg`, type: 'jpeg', quality: 95 });
console.log('rings center:', city);

await desktop.close();

// 移动端
const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
const mp = await mobile.newPage();
await mp.goto('http://localhost:8765/index.html', { waitUntil: 'networkidle' });
await mp.waitForSelector('.card');
await mp.waitForTimeout(2000);

await mp.evaluate(() => {
  const grid = document.querySelector('.grid');
  window.scrollTo({ top: grid.getBoundingClientRect().top + window.scrollY - 120 });
});
await mp.waitForTimeout(1000);
await mp.screenshot({ path: `${out}/mobile-list.jpg`, type: 'jpeg', quality: 95 });

await mp.click('#mapViewBtn');
await mp.waitForTimeout(2000);
await mp.evaluate(() => {
  const panel = document.getElementById('mapPanel');
  window.scrollTo({ top: panel.getBoundingClientRect().top + window.scrollY - 10 });
});
await mp.waitForTimeout(1200);
await mp.screenshot({ path: `${out}/mobile-map.jpg`, type: 'jpeg', quality: 95 });
await mobile.close();

await browser.close();
console.log('done');
