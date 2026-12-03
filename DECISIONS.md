
**File 3: `DECISIONS.md`**
```markdown
# Decisions & Assumptions

## Key Assumptions
- **Crawl Limits:** Defaulted to 25 pages and depth 2 to balance thoroughness with politeness. 
- **Static HTML Only:** The crawler uses `httpx` and `BeautifulSoup` without JavaScript rendering. Single Page Applications (SPAs) that render purely client-side will show thin results. This is documented as a known limitation.
- **Internal Links:** Defined as same-hostname links, with `www.` and apex domains treated as separate to avoid complex canonicalization logic.
- **SSRF Protection:** Rejects private/loopback IPs at both the initial request and every redirect. This is critical for security in a public API.

## Ambiguities Resolved
- **Zero-Page Crawl:** If a site is completely unreachable, all metrics score 0.0. However, "Broken Links" is marked as `passed=True` because technically 0 broken links were found. This is documented here.
- **Non-HTML Responses:** PDFs, images, and 204 No Content responses are skipped and not counted as broken links.
- **403/429 Errors:** Treated as broken links in this assignment context, as they prevent crawlers from accessing content.

## Top 3 Choices to Revisit
1. **Synchronous API:** The FastAPI endpoints are synchronous (`def` instead of `async def`). With more time, I would use `asyncio` and `httpx.AsyncClient` to crawl pages concurrently for much faster audits.
2. **JS Rendering:** Integrating Playwright to handle SPAs (like React or Vue frontends) would make the tool much more robust for modern SaaS websites.
3. **robots.txt Parser:** The current parser is a simple regex-based line reader. I would use `urllib.robotparser` for strict RFC compliance.