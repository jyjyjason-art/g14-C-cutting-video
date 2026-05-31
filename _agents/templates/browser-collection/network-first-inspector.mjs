import { chromium } from 'playwright';
import fs from 'node:fs/promises';

const targetUrl = process.env.TARGET_URL || 'https://example.com';
const outputPath = process.env.OUTPUT_PATH || 'tmp_browser_network_requests.json';
const headless = process.env.HEADLESS !== '0';

const browser = await chromium.launch({ headless });
const context = await browser.newContext();
const page = await context.newPage();
const requests = [];

page.on('response', async (response) => {
  const request = response.request();
  const resourceType = request.resourceType();
  if (!['xhr', 'fetch', 'document'].includes(resourceType)) return;

  requests.push({
    url: response.url(),
    method: request.method(),
    status: response.status(),
    resourceType,
    contentType: response.headers()['content-type'] || '',
  });
});

await page.goto(targetUrl, { waitUntil: 'networkidle', timeout: 60000 });
await fs.writeFile(outputPath, JSON.stringify(requests, null, 2), 'utf8');
console.log(`Saved ${requests.length} network entries to ${outputPath}`);

await browser.close();

