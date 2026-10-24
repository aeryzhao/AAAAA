import { chromium } from 'playwright';
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto('http://localhost:8899/index.html', { waitUntil: 'networkidle' });
await p.waitForTimeout(1500);
let total = 0, broken = [], pages = 0;
while (true) {
  await p.waitForTimeout(900);
  const r = await p.evaluate(() => {
    const imgs = [...document.querySelectorAll('.card-img img')];
    return {
      n: imgs.length,
      bad: imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src')),
      cards: document.querySelectorAll('.card').length
    };
  });
  pages++; total += r.n; broken.push(...r.bad);
  const next = await p.$('button:has-text("下一页"), .pagination button:last-child, [data-page="next"]');
  const disabled = next ? await next.isDisabled() : true;
  if (!next || disabled) break;
  await next.click();
  if (pages > 25) break;
}
console.log(JSON.stringify({ pages, cards: total, brokenCount: broken.length, broken: broken.slice(0, 5) }));
// 截个卡片网格图
await p.evaluate(() => { document.querySelectorAll('.pagination button')[0]?.click(); });
await p.waitForTimeout(1200);
await p.screenshot({ path: 'tools/预览-列表页.png' });
// 打开一个景区详情
await p.evaluate(() => { document.querySelectorAll('.card')[0]?.click(); });
await p.waitForTimeout(1200);
await p.screenshot({ path: 'tools/预览-详情页.png' });
await b.close();
