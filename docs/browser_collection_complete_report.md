# Browser Collection Complete Report

Date: 2026-05-11

Purpose: give another Codex instance enough context to quickly understand and execute efficient browser collection, scraping, Playwright MCP, multi-tab, multi-session, and crawler tasks without repeating slow exploration.

## Executive Summary

The default route for browser collection is:

1. Reuse an existing logged-in browser/profile/storage state when possible.
2. Inspect network requests before writing UI automation.
3. If a stable API is visible, reproduce it with an HTTP/script collector.
4. If UI is required, write the smallest Playwright script.
5. Use `Page` for multiple tabs.
6. Use `BrowserContext` for multiple accounts or isolated sessions.
7. Use multiple browsers only for strong isolation, anti-bot escalation, or high parallel scale.
8. Use Crawlee, scrapy-playwright, or Crawl4AI only when the task shape justifies crawler infrastructure.
9. Use Playwright MCP for exploration and verification, then convert repeatable work into scripts or commands.

Do not spend hours building a crawler framework before checking whether the site exposes a usable API request.

## Collected Source Material

| Category | Source | Link | What it teaches | Operational rule |
| --- | --- | --- | --- | --- |
| Playwright core | Playwright Pages | https://playwright.dev/docs/pages | A browser context can contain many pages/tabs. New tabs/popups can be handled with `context.waitForEvent('page')`. | One-browser multi-tab extraction should start with `Page`, not a crawler framework. |
| Playwright core | Playwright BrowserContext | https://playwright.dev/docs/browser-contexts | Contexts isolate cookies, localStorage, sessionStorage, and login state. | Multiple accounts or sessions should start with multiple `BrowserContext` objects. |
| Official MCP | Playwright MCP GitHub | https://github.com/microsoft/playwright-mcp | Official MCP server, persistent profile, isolated contexts, storage state, extension connection to existing browser tabs. | Use MCP for stateful exploration, not as the final high-throughput scraper. |
| Official MCP | Playwright MCP capabilities | https://playwright.dev/mcp/capabilities | Includes `browser_tabs`, `browser_run_code`, `browser_network_requests`, `browser_storage_state`; data extraction can use `--caps=network,storage`. | For collection, inspect network early and enable only needed capabilities. |
| Official MCP | Playwright MCP setup | https://playwright.dev/docs/getting-started-mcp | Install example: `claude mcp add playwright npx @playwright/mcp@latest`. | MCP is a tool layer; it does not replace collection design. |
| Claude/MCP | Claude Code MCP docs | https://code.claude.com/docs/en/mcp | MCP connects Claude Code to tools and external systems. | Do not assume "using MCP" means there is already a good scraping plan. |
| Node crawler | Crawlee PlaywrightCrawler | https://apify.github.io/apify-ts/api/playwright-crawler/class/PlaywrightCrawler | Batch crawling, request queue/list, one page per request, JavaScript rendering. | Use for Node/TS batch collection with retry/queue needs. |
| Node crawler | Apify PlaywrightCrawler example | https://docs.apify.com/sdk/js/docs/next/examples/playwright-crawler | Starts from one URL, enqueues links, stores results. | Good reference for recursive collection with durable output. |
| Python crawler | scrapy-playwright | https://github.com/scrapy-plugins/scrapy-playwright | Scrapy integration, `PLAYWRIGHT_CONTEXTS`, `playwright_context`, browser install flow. | Use for Python collection that needs Scrapy scheduling plus Playwright rendering. |
| Python crawler | ScrapingBee scrapy-playwright tutorial | https://www.scrapingbee.com/blog/scrapy-playwright-tutorial/ | Practical setup, JS rendering, form interaction, infinite scroll, screenshots, proxies. | Good implementation reference after deciding Python + Scrapy is justified. |
| LLM/RAG crawler | Crawl4AI sessions | https://docs.crawl4ai.com/advanced/session-management/ | `session_id` keeps browser state across sequential steps. | Use when clean Markdown/LLM-ready output and stateful crawling matter. |
| LLM/RAG MCP | Crawl4AI MCP server | https://github.com/sadiuysal/crawl4ai-mcp-server | MCP exposes `scrape`, `crawl`, `crawl_site`, `crawl_sitemap`. | Use when the desired MCP tool is direct crawling, not click automation. |
| Agent browser | browser-use Python | https://github.com/browser-use/browser-use | Agent-oriented browser automation, persistent CLI, real profile reuse, Claude Code skill. | Study/use for agent workflows; do not default to it for deterministic simple collection. |
| Agent browser | browser-use TypeScript MCP | https://github.com/webllm/browser-use | MCP tools for tabs and sessions. | Useful reference for agent-managed browser sessions. |
| Agent browser | browser-use CLI skill | https://github.com/browser-use/browser-use/blob/main/browser_use/skill_cli/README.md | Named sessions, CDP, JSON output, persistent daemon. | Useful when command latency and persistent sessions matter. |
| Concurrency concept | puppeteer-cluster | https://github.com/thomasdondorf/puppeteer-cluster | Clear concurrency model: page, context, browser. | Use as conceptual guide even if implementation is Playwright. |
| Existing browser | Playwriter | https://github.com/remorses/playwriter | Extension/CLI for controlling existing browser tabs with Playwright snippets. | Reference for stateful existing-browser control. |
| Existing browser | AlienMcp | https://www.alien-mcp.com/ | Chrome extension + MCP server for real Chrome tabs, tab groups, cookies, storage, network, console. | Strong reference when the task must use the user's already-open Chrome tabs. |
| Anti-bot escalation | Stealth Browser MCP | https://github.com/vibheksoni/stealth-browser-mcp | MCP using real browser instances, CDP, network interception, modular tool loading. | Escalation path for anti-bot sites, not a default starting point. |
| Reproducible browser | chrome-playwright-mcp | https://github.com/bradsjm/chrome-playwright-mcp | Docker + KasmVNC + Chrome + Playwright MCP over SSE/HTTP. | Useful for visible remote browser environments; trades away local logged-in state. |
| Firefox MCP | firefox-mcp-server | https://github.com/JediLuke/firefox-mcp-server | Experimental multi-session MCP, debug, network/WebSocket/console monitoring. | Reference only; not first production choice. |
| Infinite scroll | Crawlee infinite scroll example | https://crawlee.dev/blog/infinite-scroll-using-python | Playwright crawling context and infinite scroll helper. | Use as a pattern before writing ad hoc scroll loops. |
| Examples | GitHub Crawlee topic | https://github.com/topics/crawlee | Crawlee templates and example repositories. | Use for example discovery; prefer official docs for architecture. |
| Video | Playwright MCP videos | https://playwright.dev/community/mcp-videos | Official MCP/agent video index. | Stable video entry point; random YouTube results are noisy. |
| Community evidence | Reddit MCP discussion: CLI/browser scripts vs MCP | https://www.reddit.com/r/mcp/comments/1sx45zv/browser_mcp_or_playwright_mcp/ | Discussion that scripts reduce repeated MCP calls. | Supporting evidence only; convert proven MCP flows to scripts. |
| Community evidence | Reddit MCP discussion: Playwright MCP token cost | https://www.reddit.com/r/mcp/comments/1spvkrz/microsoft_recommends_cli_over_mcp_for_playwright/ | Discussion around MCP token cost for simple extraction. | Supporting evidence only; aligns with using MCP for interaction, scripts for repetition. |

## Decision Rules

### Already logged in

Use existing browser/profile/storage state first.

Preferred route:

1. Connect to existing browser/profile or use Playwright MCP extension/CDP/storage state.
2. Inspect network requests.
3. Reproduce API request if possible.
4. Fall back to Playwright DOM extraction only if API is unavailable or unstable.

Avoid:

- opening a new browser and forcing relogin,
- rebuilding a crawler before checking the actual traffic,
- repeated MCP click loops after the path is known.

### One browser, many detail tabs

Use one browser and one context with multiple `Page` objects.

Preferred route:

1. Open list page.
2. Extract detail links or catch popups with `context.waitForEvent('page')`.
3. Open or capture detail pages.
4. Extract fields.
5. Close detail pages after each extraction.

Avoid:

- Crawlee/Scrapy unless there is batch scheduling, retry, or queueing need,
- multiple browser processes for ordinary multi-tab extraction.

### Multiple accounts or isolated sessions

Use multiple `BrowserContext` objects first.

Preferred route:

1. Store each account's Playwright `storageState` separately.
2. Create a context per account.
3. Route tasks to the correct context.
4. Close contexts after extraction.

Escalate to multiple browsers only for process isolation, memory isolation, anti-bot needs, or high parallel scale.

### Batch collection

Choose by task shape:

- No JavaScript needed: use HTTP/Cheerio/requests style collection.
- Node/TS with JavaScript rendering and queue/retry: use Crawlee `PlaywrightCrawler`.
- Python with Scrapy scheduling: use `scrapy-playwright`.
- LLM/RAG/Markdown output: use Crawl4AI.

Avoid using MCP as a high-volume loop.

### Unknown dynamic UI

Use MCP to explore, not to finish the whole job manually.

Preferred route:

1. Open the page with Playwright MCP or browser automation.
2. Inspect page structure and network.
3. Use `browser_run_code` for complex repeatable interactions.
4. Convert the interaction into a script/template once it works.
5. Save output and show objective evidence.

## Files Created In This Workspace

The following files were created so another Codex can use the research operationally.

### Research document

Path:

```text
docs/browser_automation_collection_research.md
```

Purpose: source material and condensed rules from the external research.

### Workflow

Path:

```text
_agents/workflows/browser-collection.md
```

Purpose: execution workflow for web collection, scraping, Playwright, MCP, multi-tab and multi-account tasks.

Key route order:

1. Reuse existing logged-in browser/profile/storage state.
2. Inspect network requests before writing UI automation.
3. Reproduce stable API requests with scripts.
4. Use minimal Playwright only when UI is required.
5. Use `Page` for tabs and `BrowserContext` for accounts/sessions.
6. Escalate to crawler frameworks only when justified.

### Skill

Path:

```text
skills/browser-collection/SKILL.md
```

Purpose: triggerable local skill for future Codex sessions. It tells Codex to read the workflow first, then use the research document when tool choice is unclear.

### Templates

Directory:

```text
_agents/templates/browser-collection/
```

Files:

```text
network-first-inspector.mjs
multi-tab-pages.mjs
multi-context-accounts.mjs
```

## Template Usage

### Network-first inspector

Path:

```text
_agents/templates/browser-collection/network-first-inspector.mjs
```

Purpose: open a target URL, collect document/XHR/fetch responses, and save a JSON summary.

Example:

```powershell
$env:TARGET_URL='https://example.com'
$env:OUTPUT_PATH='tmp_runs/browser_collection_network_smoke.json'
node '_agents/templates/browser-collection/network-first-inspector.mjs'
```

Expected output:

```text
Saved N network entries to <output path>
```

Use this before writing a DOM scraper.

### Multi-tab pages

Path:

```text
_agents/templates/browser-collection/multi-tab-pages.mjs
```

Purpose: open a list page, collect links matching a selector, open each detail page as a separate `Page`, save detail titles/URLs.

Example:

```powershell
$env:LIST_URL='https://example.com/list'
$env:LINK_SELECTOR='a.detail'
$env:LIMIT='10'
$env:OUTPUT_PATH='tmp_runs/multi_tab_results.json'
node '_agents/templates/browser-collection/multi-tab-pages.mjs'
```

Use this when the site is one browser/session with many detail pages.

### Multi-context accounts

Path:

```text
_agents/templates/browser-collection/multi-context-accounts.mjs
```

Purpose: open the same target URL under multiple Playwright `storageState` files, one context per account/session.

Example:

```powershell
$env:TARGET_URL='https://example.com/dashboard'
$env:STORAGE_STATES='account_a.json;account_b.json'
$env:OUTPUT_PATH='tmp_runs/multi_context_results.json'
node '_agents/templates/browser-collection/multi-context-accounts.mjs'
```

Use this for multiple accounts or isolated login states.

## Environment Notes

On this machine, `node` loaded Playwright from:

```text
C:\Users\Junzhang\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\playwright
```

The default `npx playwright` resolved to a different Playwright version than the runtime package. When the smoke test failed due to a missing browser binary, the fix was to install browsers using the same Playwright package that Node loaded:

```powershell
node "C:\Users\Junzhang\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\playwright\cli.js" install chromium
```

On another computer, first check:

```powershell
node -e "console.log(require.resolve('playwright/package.json')); console.log(require('playwright/package.json').version)"
npx playwright --version
```

If the versions differ, install browsers with the CLI that belongs to the package actually loaded by Node.

## Verification Already Performed

Syntax checks passed:

```powershell
node --check '_agents/templates/browser-collection/network-first-inspector.mjs'
node --check '_agents/templates/browser-collection/multi-tab-pages.mjs'
node --check '_agents/templates/browser-collection/multi-context-accounts.mjs'
```

Smoke test command:

```powershell
$env:TARGET_URL='https://example.com'
$env:OUTPUT_PATH='tmp_runs/browser_collection_network_smoke.json'
node '_agents/templates/browser-collection/network-first-inspector.mjs'
```

Smoke test output:

```text
Saved 1 network entries to tmp_runs/browser_collection_network_smoke.json
```

Saved smoke result:

```json
[
  {
    "url": "https://example.com/",
    "method": "GET",
    "status": 200,
    "resourceType": "document",
    "contentType": "text/html"
  }
]
```

## Rules Another Codex Should Follow

1. Always start with reuse and network inspection.
2. Do not relogin if existing browser state can be reused.
3. Do not confuse tabs, contexts, and browsers:
   - tab = `Page`
   - account/session = `BrowserContext`
   - process isolation/scale = browser instance
4. Do not use MCP as a long repeated scraping loop.
5. Convert a proven MCP/browser flow into a script or command.
6. Do not introduce Crawlee, Scrapy, Crawl4AI, browser-use, or stealth tooling unless the task shape requires it.
7. Leave objective evidence before claiming completion: stdout, saved sample data, response sample, screenshot, collected row count, or visible browser result.
8. If the same error or repair path fails three times, stop and report the blocker with evidence.

## Practical Start Checklist

For any future browser collection task, another Codex should first answer:

```text
Task type:
Target state:
Is there an existing logged-in browser/profile:
Can network requests be inspected:
Likely route: API / minimal Playwright / multi-page / multi-context / crawler / MCP exploration
Smallest output sample to prove success:
Verification command:
```

Then execute the shortest route and save the result.

