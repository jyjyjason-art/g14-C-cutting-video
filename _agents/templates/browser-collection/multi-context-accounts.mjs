import { chromium } from 'playwright';
import fs from 'node:fs/promises';

const targetUrl = process.env.TARGET_URL || 'https://example.com';
const stateFiles = (process.env.STORAGE_STATES || '')
  .split(';')
  .map((item) => item.trim())
  .filter(Boolean);
const outputPath = process.env.OUTPUT_PATH || 'tmp_browser_multi_context_results.json';
const headless = process.env.HEADLESS !== '0';

if (stateFiles.length === 0) {
  throw new Error('Set STORAGE_STATES to semicolon-separated Playwright storageState JSON files.');
}

const browser = await chromium.launch({ headless });
const results = [];

for (const storageState of stateFiles) {
  const context = await browser.newContext({ storageState });
  const page = await context.newPage();
  await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 60000 });
  results.push({
    storageState,
    url: page.url(),
    title: await page.title(),
  });
  await context.close();
}

await fs.writeFile(outputPath, JSON.stringify(results, null, 2), 'utf8');
console.log(`Saved ${results.length} context rows to ${outputPath}`);

await browser.close();

