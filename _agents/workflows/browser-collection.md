---
description: Efficient browser collection workflow for Playwright, MCP, real browser state, and crawler escalation.
---

# Browser Collection Workflow

Use this workflow for web collection, scraping, crawling, browser automation, multi-tab collection, multi-account collection, and MCP browser tasks.

## Opening Checks

Before implementation, state:

- Task type: research, collection, fix, implementation, or review.
- Current object state: whether target site/project/script is available and whether login state exists.
- Reuse path check: existing browser session, existing script, API endpoint, README/workflow/skill/template.
- Minimal plan: the shortest verifiable route.
- Verification: command output, saved sample data, browser evidence, or API response.

## Route Order

1. Reuse existing logged-in browser/profile/storage state when possible.
2. Inspect network requests before writing UI automation.
3. If a stable API is visible, reproduce it with HTTP/script collection.
4. If UI is required, write the smallest Playwright script.
5. Use `Page` for multiple tabs.
6. Use `BrowserContext` for multiple accounts or isolated sessions.
7. Use multiple browsers only for strong process isolation, anti-bot escalation, or high parallel scale.
8. Use Crawlee, scrapy-playwright, or Crawl4AI only when task shape justifies crawler infrastructure.

## MCP Use

Use Playwright MCP for:

- Exploring unknown UI.
- Reusing visible/login browser state.
- Inspecting tabs, console, network, storage, or page structure.
- Verifying a candidate workflow.

Do not keep clicking through MCP when the repeatable path is known. Convert the path to a script, command, template, or skill.

Recommended MCP collection capabilities:

```text
--caps=network,storage
```

Add tab/code tools only when needed:

```text
browser_tabs
browser_run_code
browser_network_requests
browser_storage_state
```

## Decision Matrix

| Situation | First route | Do not start with |
| --- | --- | --- |
| User already logged in | Existing browser/profile + network inspection | Fresh browser relogin |
| List page opens detail tabs | One context, many `Page` objects | Full crawler framework |
| Multiple accounts | Multiple `BrowserContext` objects | Shared session hacks |
| Large batch URLs | Crawlee or scrapy-playwright | MCP click loop |
| LLM/RAG output | Crawl4AI | Raw DOM dump |
| Unknown dynamic UI | MCP exploration then script | Building crawler before probing |
| Real open Chrome tabs required | Playwright MCP extension, Playwriter, AlienMcp-style bridge | Headless browser |
| Anti-bot blocks normal Playwright | API/manual export first, then real-browser/CDP escalation | Repeating vanilla headless attempts |

## Required Verification

Never mark a collection task complete by reasoning only. Provide at least one objective result:

- command stdout showing success,
- saved JSON/CSV/Markdown sample,
- API response sample,
- screenshot or visible browser result,
- collected row count and output path.

If the same error or same fix path fails three times, stop and report the blocker with evidence.

