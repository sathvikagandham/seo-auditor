# AI Usage Report

## Tools Used
- **DeepSeek:** Primary coding assistant for architecture design and boilerplate generation.
- **Perplexity:** Used as a secondary code reviewer to catch edge cases and security flaws.

## Where AI was wrong / poor
1. **Groq API `response_format` bug:** DeepSeek initially wrote the Groq integration using `response_format={"type": "json_object"}` while the prompt asked for a JSON *array*. Perplexity caught this, explaining that Groq's JSON mode requires an object, which would have caused the array parsing to fail and always trigger the fallback.
2. **JSON-LD `@graph` validation:** DeepSeek wrote logic that required `@context` on every item inside a `@graph` array. Perplexity pointed out that schema.org inherits `@context` from the top-level object, so requiring it on children caused valid schemas to be marked as failures.
3. **Gemini API Key in URL:** DeepSeek placed the API key in the URL query string (`?key=...`). Perplexity flagged this as a security risk (logs/proxies can leak it) and corrected it to use the `x-goog-api-key` header.
4. **Test Mocking Recursion:** DeepSeek wrote a `pytest` mock for `socket.getaddrinfo` that called the real socket function to bypass the mock. Because `unittest.mock.patch` replaces the global socket module, this caused a `RecursionError`. I had to manually fix the mock by returning hardcoded IPs instead.

## Written / Verified Manually
The deterministic scoring weights and the exact bounds (Title 30-60, Meta 70-160) were verified manually via the `pytest` boundary tests (`test_title_and_meta_boundaries`). I explicitly wrote the test cases checking 29/30/60/61 characters to guarantee the logic matched the assignment rubric exactly.

## Improvements with 1 More Day
I would add asynchronous crawling with `asyncio.gather` to drastically reduce audit time on large sites, and implement a `sitemap.xml` parser to prioritize high-value pages.