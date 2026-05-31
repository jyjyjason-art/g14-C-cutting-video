import { chromium } from 'playwright';
import fs from 'node:fs/promises';

const listUrl = process.env.LIST_URL || 'https://example.com';
const linkSelector = process.env.LINK_SELECTOR || 'a';
const limit = Number(process.env.LIMIT || 5);
const outputPath = process.env.OUTPUT_PATH || 'tmp_browser_multi_tab_results.json';
const headless = process.env.HEADLESS !== '0';

const browser = await chromium.launch({ headless });
const context = await browser.newContext();
const page = await context.newPage();

await page.goto(listUrl, { waitUntil: 'domcontentloaded', timeout: 60000 });

const links = await page.locator(linkSelector).evaluateAll((nodes, max) => {
  return nodes
    .map((node) => ({ text: node.textContent?.trim() || '', href: node.href || '' }))
    .filter((item) => item.href)
    .slice(0, max);
}, limit);

const results = [];
for (const link of links) {
  const detail = await context.newPage();
  await detail.goto(link.href, { waitUntil: 'domcontentloaded', timeout: 60000 });
  results.push({
    sourceText: link.text,
    url: detail.url(),
    title: await detail.title(),
  });
  await detail.close();
}

await fs.writeFile(outputPath, JSON.stringify(results, null, 2), 'utf8');
console.log(`Saved ${results.length} detail rows to ${outputPath}`);

await browser.close();

