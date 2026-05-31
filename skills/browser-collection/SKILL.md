---
name: browser-collection
description: Efficient web collection and browser automation skill for Playwright, MCP, multi-tab, multi-context, crawler, and real browser login-state tasks.
---

# Browser Collection Skill

Use this skill when the task involves web collection, scraping, crawling, browser automation, Playwright, Playwright MCP, browser-use, Crawlee, scrapy-playwright, Crawl4AI, multi-tab extraction, multi-account sessions, or reuse of an already logged-in browser.

## Required First Step

Read the workflow first:

- [_agents/workflows/browser-collection.md](/c:/cutting%20video/_agents/workflows/browser-collection.md)

Use the source research when tool choice is unclear:

- [docs/browser_automation_collection_research.md](/c:/cutting%20video/docs/browser_automation_collection_research.md)

## Default Route

1. Reuse an existing login/session/profile when available.
2. Inspect network requests before UI automation.
3. Prefer HTTP/script extraction when a stable API exists.
4. Use minimal Playwright when UI interaction is unavoidable.
5. Use `Page` for multiple tabs.
6. Use `BrowserContext` for multiple accounts or isolated sessions.
7. Escalate to Crawlee, scrapy-playwright, or Crawl4AI only when the task requires batch scheduling, retry, or LLM-ready output.
8. Convert proven MCP interactions into a script or command.

## Templates

Reusable starting points:

- [_agents/templates/browser-collection/network-first-inspector.mjs](/c:/cutting%20video/_agents/templates/browser-collection/network-first-inspector.mjs)
- [_agents/templates/browser-collection/multi-tab-pages.mjs](/c:/cutting%20video/_agents/templates/browser-collection/multi-tab-pages.mjs)
- [_agents/templates/browser-collection/multi-context-accounts.mjs](/c:/cutting%20video/_agents/templates/browser-collection/multi-context-accounts.mjs)

## Completion Rule

Do not report completion without objective evidence: command output, saved sample data, response sample, screenshot, or visible browser result.

