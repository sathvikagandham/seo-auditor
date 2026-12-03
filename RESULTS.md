
**File 2: `RESULTS.md`**
```markdown
# SEO Audit Results

## Website Chosen
**Website:** `https://fastapi.tiangolo.com`
**Why I chose it:** It is the documentation site for the FastAPI framework used in this project. It is a real-world product site built with static HTML generation, making it an ideal, realistic candidate for an SEO audit.

## Custom Metrics Explanation
1. **AI Crawler & Indexability Access:** Measures if major AI bots (`GPTBot`, `PerplexityBot`) are blocked via `robots.txt`, checks for `noindex` tags, and verifies `llms.txt` presence. *Business impact:* As AI search engines grow, blocking them means losing visibility. *Good:* 0 blocked bots, 0 noindex pages, `llms.txt` present. *Bad:* Any bot blocked or noindex detected.
2. **Structured Data (JSON-LD) Coverage:** Parses and validates JSON-LD blocks per page. *Business impact:* Helps search engines understand content and display rich snippets. *Good:* >= 80% of pages have valid schema. *Bad:* < 80% or any syntax errors.
3. **Heading Hierarchy (H1–H3):** Checks for exactly one valid `<h1>` (10-70 chars) and no skipped levels (e.g., h1 to h3). *Business impact:* Improves accessibility and semantic structure for crawlers. *Good:* >= 90% of pages pass. *Bad:* < 90% pass.

## Actual Audit Output (Live)
```json
{
  "url": "https://fastapi.tiangolo.com",
  "pages_crawled": 25,
  "overall_score": 48.2,
  "metrics": [
    {
      "name": "Title & Meta Description",
      "passed": false,
      "score": 12.0,
      "summary": "3/25 pages passed.",
      "details": { ... }
    },
    {
      "name": "Broken Internal Links",
      "passed": true,
      "score": 100.0,
      "summary": "Found 0 broken links."
    },
    {
      "name": "AI Crawler & Indexability",
      "passed": true,
      "score": 80.0,
      "summary": "Blocked bots: 0. Noindex pages: 0. llms.txt: False"
    },
    {
      "name": "Structured Data (JSON-LD)",
      "passed": false,
      "score": 0.0,
      "summary": "0/25 pages valid. 0 syntax errors."
    },
    {
      "name": "Heading Hierarchy",
      "passed": false,
      "score": 28.0,
      "summary": "7/25 pages passed (need >=90%)."
    }
  ],
  "action_plan": {
    "source": "fallback",
    "items": [
      {
        "priority": "P1",
        "metric": "Title & Meta Description",
        "action": "Adjust title tags to 30-60 chars and meta descriptions to 70-160 chars."
      },
      {
        "priority": "P2",
        "metric": "Structured Data (JSON-LD)",
        "action": "Add valid JSON-LD schema markup to pages missing it."
      },
      {
        "priority": "P3",
        "metric": "Heading Hierarchy",
        "action": "Ensure one H1 per page and fix skipped heading levels."
      }
    ]
  }
}