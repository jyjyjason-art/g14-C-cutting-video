# Browser Automation Collection Research

Collected on 2026-05-11.

## Core conclusion

For browser collection tasks, choose the shortest verified path in this order:

1. Reuse existing browser state if login already exists.
2. Inspect network requests first. If a real API can be reproduced, switch to HTTP/script collection.
3. If UI is required, use the smallest Playwright script.
4. Use `Page` for multiple tabs, `BrowserContext` for multiple login states/accounts, and multiple browsers only when strong isolation or parallel scaling is required.
5. Use Playwright MCP mainly for exploration, login-state reuse, interactive verification, and network discovery.
6. Move repeated collection into a script or crawler framework quickly.

## Source table

| Source | Link | Useful capability | Execution constraint |
| --- | --- | --- | --- |
| Playwright Pages | https://playwright.dev/docs/pages | A browser context can host multiple pages/tabs; `context.waitForEvent('page')` handles new tabs/popups. | For one-browser multi-tab collection, start with `Page`, not a crawler framework. |
| Playwright BrowserContext | https://playwright.dev/docs/browser-contexts | Contexts isolate localStorage, sessionStorage, cookies and can model multiple users in one browser. | For multiple accounts/login states, use contexts before launching multiple browsers. |
| Playwright MCP | https://github.com/microsoft/playwright-mcp | Supports persistent profile, isolated contexts, storage state, and extension connection to existing browser tabs. | If the target site is already logged in, first try existing profile/extension connection instead of relogging. |
| Playwright MCP capabilities | https://playwright.dev/mcp/capabilities | Includes `browser_run_code`, `browser_network_requests`, `browser_tabs`, and `browser_storage_state`; official data extraction config is `--caps=network,storage`. | For collection, enable only relevant capabilities and use network inspection early. |
| Playwright MCP setup | https://playwright.dev/docs/getting-started-mcp | Official install works with Claude Code and other MCP clients: `claude mcp add playwright npx @playwright/mcp@latest`. | MCP is a tool layer, not the collection architecture. |
| Claude Code MCP docs | https://code.claude.com/docs/en/mcp | MCP connects Claude Code to tools, databases, APIs, and external systems. | Do not treat MCP presence as a complete scraping plan. |
| Crawlee PlaywrightCrawler | https://apify.github.io/apify-ts/api/playwright-crawler/class/PlaywrightCrawler | Parallel crawling, request list/queue, one page/tab per request, JavaScript rendering. | Use for Node/TS batch collection; if JS is unnecessary, Crawlee says raw HTTP/Cheerio is about 10x faster. |
| Apify PlaywrightCrawler example | https://docs.apify.com/sdk/js/docs/next/examples/playwright-crawler | Starts from one URL, enqueues links, stores results to dataset/JSON locally. | Good template for recursive crawl with durable output. |
| scrapy-playwright | https://github.com/scrapy-plugins/scrapy-playwright | Python Scrapy integration; `PLAYWRIGHT_CONTEXTS`, `playwright_context`, browser install workflow. | Use for Python batch jobs with Scrapy scheduling and multiple contexts. |
| Crawl4AI sessions | https://docs.crawl4ai.com/advanced/session-management/ | Maintains state across requests with `session_id`; reuses browser tab/page across sequential actions. | Use when output should feed LLM/RAG or when multi-step stateful collection matters. |
| browser-use Python | https://github.com/browser-use/browser-use | Agent-oriented browser automation, persistent CLI, real browser profile reuse, Claude Code skill. | Study/use for agent workflows; do not default to it for simple deterministic collection. |
| browser-use TypeScript MCP | https://github.com/webllm/browser-use | MCP tools include tab/session operations such as list/switch/close tabs and sessions. | Useful reference for agent-managed tabs/sessions. |
| browser-use CLI skill | https://github.com/browser-use/browser-use/blob/main/browser_use/skill_cli/README.md | Named sessions, real Chrome profile, CDP connection, JSON output, persistent daemon. | Useful when command latency and persistent sessions matter. |
| puppeteer-cluster | https://github.com/thomasdondorf/puppeteer-cluster | Explains concurrency models: page, context, browser. | Use as conceptual reference for isolation/scaling choices, even if implementation is Playwright. |
| Firefox MCP server | https://github.com/JediLuke/firefox-mcp-server | Experimental multi-session MCP with debugging, network/WebSocket/console monitoring. | Reference only; not first production choice. |
| Playwriter | https://github.com/remorses/playwriter | Extension and CLI for controlling existing browser tabs with Playwright snippets. | Reference for existing-browser control and stateful snippets. |
| Crawl4AI MCP server | https://github.com/sadiuysal/crawl4ai-mcp-server | MCP exposes `scrape`, `crawl`, `crawl_site`, `crawl_sitemap`; powered by Playwright/Crawl4AI. | Useful when the desired MCP tool is direct scraping/crawling rather than click automation. |
| Anthropic Playwright plugin page | https://claude.com/plugins/playwright | Describes Playwright MCP as browser automation via accessibility tree, with tab/network/console/script capabilities. | Confirms Playwright MCP is interaction/testing automation, not automatically high-throughput crawling. |
| Playwright MCP videos | https://playwright.dev/community/mcp-videos | Official video list for MCP/agent workflows. | Use only after docs/GitHub; videos are supplemental. |
| AlienMcp | https://www.alien-mcp.com/ | Chrome extension + MCP server for real Chrome tabs, tab group scoping, cookies/storage/network/console/tools. | Strong reference when the task must use the user's real logged-in Chrome tabs. |
| Stealth Browser MCP | https://github.com/vibheksoni/stealth-browser-mcp | MCP browser automation using real browser instances, CDP, network interception, modular tool loading. | Reference for difficult anti-bot targets; do not make it the default for ordinary sites. |
| chrome-playwright-mcp | https://github.com/bradsjm/chrome-playwright-mcp | Docker image with KasmVNC desktop, Chrome, and Playwright MCP server exposed by SSE/HTTP. | Useful when a reproducible remote/visible browser environment is more important than using the user's local profile. |
| ScrapingBee scrapy-playwright tutorial | https://www.scrapingbee.com/blog/scrapy-playwright-tutorial/ | Practical Scrapy + Playwright setup, JavaScript rendering, form interaction, infinite scroll, screenshot and proxy examples. | Good implementation reference when Python collection needs Scrapy scheduling plus Playwright rendering. |
| Crawlee infinite scroll example | https://crawlee.dev/blog/infinite-scroll-using-python | Shows Playwright crawling context and infinite scroll helper for pages that load more content while scrolling. | Use as a pattern for infinite-scroll collection before writing custom scroll loops. |
| GitHub crawlee topic | https://github.com/topics/crawlee | Lists Crawlee templates and production-style crawler repositories. | Use only to find examples/templates; prefer official Crawlee docs for design decisions. |
| Reddit MCP discussion: CLI/browser scripts vs MCP | https://www.reddit.com/r/mcp/comments/1sx45zv/browser_mcp_or_playwright_mcp/ | Practitioner discussion that script/CLI wrappers can reduce many MCP tool calls for repeatable tasks. | Treat as supporting evidence, not primary authority. It reinforces converting proven MCP work into commands/scripts. |
| Reddit MCP discussion: Playwright MCP token cost | https://www.reddit.com/r/mcp/comments/1spvkrz/microsoft_recommends_cli_over_mcp_for_playwright/ | Community discussion around Playwright MCP being suited to interactive UI automation but costly for simple extraction. | Supporting evidence only; aligns with Microsoft README's CLI+skills note. |

## Default collection workflow

### A. Existing login or authenticated website

1. Check whether the user has an already logged-in browser/profile.
2. Prefer Playwright MCP extension, CDP connection, persistent profile, or storage state.
3. Open the target page and inspect network requests.
4. If the useful API request is visible, reproduce it with cookies/headers and switch to a script.
5. If no stable API is available, write a small Playwright script that extracts DOM data.
6. Persist the working script/command so later runs do not depend on manual MCP clicking.

### B. One browser with many detail pages/tabs

1. Use one browser and one context.
2. Use multiple `Page` objects for tabs.
3. For target blank/popups, wait with `context.waitForEvent('page')`.
4. Close pages after extraction to avoid memory growth.
5. Do not introduce Crawlee/Scrapy unless there is queueing, retry, or batch-scale need.

### C. Multiple accounts or isolated sessions

1. Use one browser with multiple `BrowserContext` objects first.
2. Store each account's cookies/localStorage separately.
3. Route each task/request to the correct context.
4. Escalate to multiple browser instances only when process isolation, anti-detection, or memory separation is required.

### D. Batch collection

1. First determine whether the target requires JavaScript.
2. If not, use HTTP/Cheerio/requests style collection.
3. If JavaScript rendering is required and the project is Node/TS, use Crawlee `PlaywrightCrawler`.
4. If the project is Python and needs Scrapy scheduling, use `scrapy-playwright`.
5. If the result is for LLM/RAG and clean Markdown/structured extraction is the point, use Crawl4AI.

### E. Agent-driven browser work

1. Use Playwright MCP for exploration and verification.
2. Use `browser_tabs` only when tab state matters.
3. Use `browser_network_requests` early to find real APIs.
4. Use `browser_run_code` for complex repeatable interactions instead of many manual click/fill calls.
5. Convert a proven MCP flow into a script, skill, or command.

## Practical decision matrix

| Situation | First choice | Avoid as first choice |
| --- | --- | --- |
| Already logged in and need a few fields | Existing browser/profile + network inspection | New browser and relogin |
| Search/list page opens detail tabs | Playwright `Page` objects | Full crawler framework |
| Two or more accounts | Multiple `BrowserContext` objects | Shared page/session hacks |
| Hundreds/thousands of URLs | Crawlee or scrapy-playwright | MCP clicking loop |
| LLM-ready Markdown extraction | Crawl4AI | Raw DOM dump then manual cleanup |
| Unknown dynamic UI | Playwright MCP exploration, then script | Building a crawler before knowing the API/DOM |
| Agent needs persistent browser commands | browser-use CLI/session model or Playwriter reference | Reopening browser on every command |
| Must control the user's already-open Chrome tabs | Playwright MCP extension, Playwriter, or AlienMcp-style extension bridge | Fresh headless browser |
| Need visible remote browser in a reproducible container | chrome-playwright-mcp style Docker desktop | User-local profile dependency |
| Anti-bot blocks normal Playwright immediately | First check API/manual export; if browser is required, evaluate real-browser/CDP tools such as Stealth Browser MCP | Spending hours retrying vanilla headless Playwright |

## Second-pass findings

The second GitHub/search pass added these corrections:

1. There are more "real browser tab" MCP projects than the official Playwright MCP extension. AlienMcp and Playwriter are the most relevant references because both center on using the user's actual Chrome state instead of a fresh browser.
2. Anti-bot-focused MCP projects exist, but they are specialized escalation paths. They should not be the first tool for normal authenticated admin pages or simple public collection.
3. Containerized browser MCP setups are useful for reproducibility and remote visibility, but they usually trade away the user's local logged-in browser state.
4. YouTube search results are noisy. The only stable video source worth keeping as a primary reference is Playwright's official MCP video index. Random YouTube tutorials should be used only for a very specific implementation gap.
5. Community discussions repeatedly match the official Playwright MCP README: MCP is useful for interactive browser reasoning, while CLI/scripts are usually faster and cheaper for repeatable extraction.

## Rules for future assistant behavior

1. Do not spend hours building a collection framework before checking network requests.
2. Do not relogin if an existing browser state can be reused.
3. Do not confuse multiple tabs with multiple contexts.
4. Do not confuse multiple contexts with multiple browsers.
5. Do not keep using MCP manual operations once the repeatable path is known.
6. Do not add Crawlee/Scrapy/Crawl4AI unless the task shape justifies it.
7. Always leave objective evidence: command output, collected sample data, saved JSON/CSV/Markdown, or a visible browser result.
