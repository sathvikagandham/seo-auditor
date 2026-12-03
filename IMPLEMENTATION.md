# IMPLEMENTATION.md - AI Marketing Intelligence Assistant

Single source of truth for how this project is built, stage by stage.

## Architecture

POST /audit (or `python cli.py <url>`) ->
`app/crawler.py` (validate + SSRF guard + bounded BFS) ->
CrawlResult ->
`app/metrics.py` (5 deterministic metrics) ->
`app/scoring.py` (weighted 0-100 score) ->
`app/llm_advisor.py` (Gemini -> Groq -> deterministic fallback, text only) ->
AuditReport.

Hard boundary: metrics.py and scoring.py never import the LLM.
llm_advisor.py never writes back into metric values or the score.

## Stage-by-stage plan

### Stage 0 - Repository setup and implementation plan
Files: .gitignore, .env.example, requirements.txt, IMPLEMENTATION.md,
app/__init__.py, tests/__init__.py, placeholder app/*.py.
Checklist:
- .gitignore covers .venv/, .env, __pycache__/, .pytest_cache/, editors.
- .env.example lists GEMINI_API_KEY and GROQ_API_KEY.
- requirements.txt pins the 7 packages.
- Folder tree matches this plan.
Verification: `git ls-files` shows no .env / .venv; `python -c "import fastapi, httpx, bs4, pydantic, dotenv, pytest"` succeeds.
Commit: `chore: initialize project structure and implementation plan`

### Stage 1 - Core crawler and scope guards
Files: app/schemas.py, app/crawler.py.
Checklist:
- Pydantic models: AuditRequest, BrokenLink, CrawledPage, CrawlResult.
- validate_url: http/https only, non-empty host, resolve via
  socket.getaddrinfo, reject private/loopback/link-local/reserved/unspecified
  using ipaddress. Raise ValueError.
- Redirect SSRF guard: validate each redirect target before following.
- normalize_url (strip #, collapse trailing slash).
- is_internal_link (same normalized host; skip mailto:, tel:, javascript:;
  skip static asset extensions).
- crawl_site(start_url, max_pages=25, max_depth=2, timeout=10.0,
  delay_seconds=0.1, client=None) with injectable client for tests.
- Fetch /robots.txt (text if 200, else None) and /llms.txt
  (llms_txt_present = True if 200 and non-empty).
- BFS with visited set (circular links terminate).
- Record internal links returning 4xx/5xx in broken_links with found_on.
- Network/timeout/DNS/redirect-loop errors go to crawl_errors, never crash.
Verification: one-line pipeline prints pages_crawled, len(broken_links),
robots_txt is not None, llms_txt_present; validate_url('http://127.0.0.1')
and validate_url('not-a-url') both raise ValueError.
Commit: `feat: implement bfs crawler, url validation, ssrf guard, and schemas`

### Stage 2 - Five deterministic metrics and scoring
Files: app/schemas.py (extend), app/metrics.py, app/scoring.py.
Checklist:
- Models: MetricResult, AuditReport (without action_plan yet).
- evaluate_metrics(crawl) returns list[MetricResult] computing:
  1. Title & meta: per-page lengths; page passes iff 30 <= title_len <= 60
     AND 70 <= meta_len <= 160. Metric score = % pages passing; metric
     passes at 100%.
  2. Broken internal links: score = max(0, 100 - 25 * len(broken));
     passes iff len(broken) == 0.
  3. AI crawler & indexability: parse robots.txt for Googlebot, GPTBot,
     OAI-SearchBot, PerplexityBot, *; noindex via meta robots or
     X-Robots-Tag; llms.txt. Start at 80, -20 per blocked bot, -20 if any
     noindex, +20 if llms.txt, cap [0, 100]. Passes iff 0 bots blocked and
     0 noindex.
  4. JSON-LD coverage: parse every script type=application/ld+json,
     handle dict / list / @graph, require @context and @type, collect
     @type values and syntax errors. Score = max(0, valid_page_pct -
     10 * syntax_errors). Passes iff valid_page_pct >= 80 and
     0 syntax errors.
  5. Heading hierarchy: exactly one non-empty h1 (10-70 chars) and no
     skipped levels (h1->h3). Score = % pages passing. Passes at >= 90%.
- Handle pages_crawled == 0: score 0.0, passed False.
- compute_overall_score(metrics) weights: broken 25, title/meta 25,
  ai-crawler 20, json-ld 15, headings 15. Round to 1 decimal.
Verification: crawl -> evaluate -> compute prints metrics JSON and score.
Commit: `feat: implement 5 deterministic seo metrics and weighted scoring`

### Stage 3 - LLM advisor, FastAPI, and CLI
Files: app/schemas.py (extend), app/llm_advisor.py, app/main.py, cli.py,
update .env.example.
Checklist:
- Models: ActionItem(priority, metric, action, impact),
  ActionPlan(source, items). Add action_plan to AuditReport.
- generate_action_plan(report_dict) -> ActionPlan:
  - Gemini free tier via REST (httpx) if GEMINI_API_KEY set.
  - Else Groq via REST if GROQ_API_KEY set.
  - Else deterministic fallback.
  - Prompt: only summary; crawl text is untrusted; never recalculate or
    alter metrics/score; return valid JSON; 3-5 items; P1/P2/P3;
    one-week actions.
  - On any error / timeout / non-JSON / missing key -> source="fallback".
- app/main.py: GET /health, POST /audit (validate URL first -> 400 on
  invalid/SSRF; 422 on Pydantic errors; else pipeline), GET / minimal
  HTML form + <pre> JSON.
- cli.py: `python cli.py <url>` prints pretty JSON.
Verification: `python cli.py https://example.com` prints all 5 metrics,
score, action plan. TestClient post /audit with "not-a-url" -> 400.
Commit: `feat: add llm weekly action advisor, fastapi audit endpoint, and cli`

### Stage 4 - Tests, real audit, and documentation
Files: tests/test_audit.py, README.md, RESULTS.md, DECISIONS.md, AI_USAGE.md.
Checklist:
- 6+ offline tests with httpx.MockTransport + mocked DNS: valid mocked
  site (score > 80), invalid & SSRF inputs (400/422), broken-link
  detection (404 & 500 with exact found_on), title/meta boundaries
  (29/30/60/61, 69/70/160/161), circular links terminate, LLM failure ->
  source="fallback" and unchanged score.
- RESULTS.md: chosen live website, why, real CLI output, all 5 metric
  summaries, custom-metric justification, action plan.
- README.md: setup, run API/CLI/tests, architecture, LLM boundary,
  limitations.
- DECISIONS.md: <= 450 words.
- AI_USAGE.md: <= 450 words.
Verification: `pytest -v` passes; live CLI audit matches RESULTS.md.
Commit (tests): `test: add automated pytest suite for valid, invalid, and edge cases`
Commit (docs): `docs: add README, RESULTS, DECISIONS, and AI_USAGE`

### Stage 5 - Red-team audit and hardening
Files: app/crawler.py, app/metrics.py, app/main.py, tests/test_audit.py.
Checklist:
- Probe: bad schemes, 127.0.0.1, localhost, [::1], 0.0.0.0,
  169.254.169.254, file://, ftp://, javascript:, empty, whitespace,
  missing scheme, max_pages -5 / 0 / 99999.
- Probe crawler: 0-page crawl (DNS fail), timeout, redirect loop,
  204/403/404/500, non-HTML responses, missing/whitespace/uppercase meta,
  meta without content, boundary title/meta, malformed JSON-LD, list
  JSON-LD, @graph, relative URLs, fragments, www vs non-www.
- Probe LLM boundary: malicious title cannot move score; missing key / 429
  / timeout / non-JSON all fall back cleanly.
- Probe repo: .env and .venv not tracked; DECISIONS.md / AI_USAGE.md
  within word limit; RESULTS.md reflects current code.
Verification: `pytest -v` green; live cli.py unchanged; git ls-files clean.
Commit: `fix: harden crawler, parser edge cases, and input validation`

### Stage 6 - Final submission readiness
Files: none (verification + prep).
Checklist:
- Full test suite green.
- Live CLI audit rerun and quoted in RESULTS.md.
- git status clean, git log --oneline incremental.
- Docs complete and within page limits.
- Demo script drafted (2-5 min).
- 10-question mock interview prepared.
Verification: `pytest -v`, `git status`, `git log --oneline`,
`python cli.py <chosen>`, `uvicorn app.main:app --reload`.