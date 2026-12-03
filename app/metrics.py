import json
import re
from bs4 import BeautifulSoup
from app.schemas import CrawlResult, MetricResult

def evaluate_metrics(crawl: CrawlResult) -> list[MetricResult]:
    if crawl.pages_crawled == 0:
        return [
            MetricResult(name="Title & Meta Description", passed=False, score=0.0, summary="No pages crawled.", details={}),
            MetricResult(name="Broken Internal Links", passed=True, score=0.0, summary="No pages crawled.", details={}), # True because 0 broken links
            MetricResult(name="AI Crawler & Indexability", passed=False, score=0.0, summary="No pages crawled.", details={}),
            MetricResult(name="Structured Data (JSON-LD)", passed=False, score=0.0, summary="No pages crawled.", details={}),
            MetricResult(name="Heading Hierarchy", passed=False, score=0.0, summary="No pages crawled.", details={})
        ]

    metrics = []
    
    # ---------------- METRIC 1: Title & Meta ----------------
    title_meta_details = []
    title_meta_pass_count = 0
    
    for p in crawl.pages:
        soup = BeautifulSoup(p.html, "html.parser")
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""
        title_len = len(title)
        title_pass = 30 <= title_len <= 60
        
        meta_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        meta_desc = meta_tag.get("content", "").strip() if meta_tag else ""
        meta_len = len(meta_desc)
        meta_pass = 70 <= meta_len <= 160
        
        page_pass = title_pass and meta_pass
        if page_pass:
            title_meta_pass_count += 1
            
        title_meta_details.append({
            "url": p.url, "title": title, "title_length": title_len, "title_pass": title_pass,
            "meta_description": meta_desc, "meta_length": meta_len, "meta_pass": meta_pass,
            "page_pass": page_pass
        })
        
    tm_score = (title_meta_pass_count / crawl.pages_crawled) * 100
    metrics.append(MetricResult(
        name="Title & Meta Description", passed=(tm_score == 100.0), score=round(tm_score, 1),
        summary=f"{title_meta_pass_count}/{crawl.pages_crawled} pages passed.", details={"pages": title_meta_details}
    ))

    # ---------------- METRIC 2: Broken Internal Links ----------------
    broken_count = len(crawl.broken_links)
    broken_score = max(0.0, 100.0 - (25.0 * broken_count))
    metrics.append(MetricResult(
        name="Broken Internal Links", passed=(broken_count == 0), score=round(broken_score, 1),
        summary=f"Found {broken_count} broken links.", details={"broken_links": [b.model_dump() for b in crawl.broken_links]}
    ))

    # ---------------- METRIC 3: AI Crawler & Indexability ----------------
    blocked_bots = []
    noindex_pages = []
    if crawl.robots_txt:
        lines = crawl.robots_txt.splitlines()
        current_agent = None
        for line in lines:
            line = line.strip().lower()
            if line.startswith("user-agent:"):
                current_agent = line.split(":", 1)[1].strip()
            elif line.startswith("disallow: /") and current_agent in ["*", "googlebot", "gptbot", "oai-searchbot", "perplexitybot"]:
                if current_agent not in blocked_bots:
                    blocked_bots.append(current_agent)
                    
    for p in crawl.pages:
        soup = BeautifulSoup(p.html, "html.parser")
        meta_robots = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        meta_content = meta_robots.get("content", "").lower() if meta_robots else ""
        header_robots = p.headers.get("x-robots-tag", "").lower()
        if "noindex" in meta_content or "noindex" in header_robots:
            noindex_pages.append(p.url)

    ai_score = 80.0 - (20.0 * len(blocked_bots)) - (20.0 if noindex_pages else 0.0)
    if crawl.llms_txt_present: ai_score += 20.0
    ai_score = max(0.0, min(100.0, ai_score))
    
    metrics.append(MetricResult(
        name="AI Crawler & Indexability", passed=(len(blocked_bots) == 0 and len(noindex_pages) == 0),
        score=round(ai_score, 1), summary=f"Blocked bots: {len(blocked_bots)}. Noindex pages: {len(noindex_pages)}. llms.txt: {crawl.llms_txt_present}",
        details={"blocked_bots": blocked_bots, "noindex_pages": noindex_pages, "llms_txt_present": crawl.llms_txt_present}
    ))

    # ---------------- METRIC 4: Structured Data (JSON-LD) ----------------
    json_ld_valid_pages = 0
    json_ld_errors = 0
    detected_types = set()
    
    for p in crawl.pages:
        soup = BeautifulSoup(p.html, "html.parser")
        scripts = soup.find_all("script", type="application/ld+json")
        page_valid = False
        
        for script in scripts:
            try:
                data = json.loads(script.string or "")
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if isinstance(item, dict):
                        if "@graph" in item and isinstance(item["@graph"], list):
                            # @graph inherits @context from top-level, only check @type
                            for g_item in item["@graph"]:
                                if isinstance(g_item, dict) and "@type" in g_item:
                                    page_valid = True
                                    t = g_item["@type"]
                                    if isinstance(t, list): detected_types.update(t)
                                    else: detected_types.add(t)
                        elif "@context" in item and "@type" in item:
                            page_valid = True
                            t = item["@type"]
                            if isinstance(t, list): detected_types.update(t)
                            else: detected_types.add(t)
            except json.JSONDecodeError:
                json_ld_errors += 1
                
        if page_valid: json_ld_valid_pages += 1
            
    json_ld_pct = (json_ld_valid_pages / crawl.pages_crawled) * 100
    json_ld_score = max(0.0, json_ld_pct - (10.0 * json_ld_errors))
    
    metrics.append(MetricResult(
        name="Structured Data (JSON-LD)", passed=(json_ld_pct >= 80.0 and json_ld_errors == 0),
        score=round(json_ld_score, 1), summary=f"{json_ld_valid_pages}/{crawl.pages_crawled} pages valid. {json_ld_errors} syntax errors.",
        details={"valid_page_percentage": round(json_ld_pct, 1), "syntax_errors": json_ld_errors, "detected_types": list(detected_types)}
    ))

    # ---------------- METRIC 5: Heading Hierarchy ----------------
    heading_pass_count = 0
    heading_details = []
    
    for p in crawl.pages:
        soup = BeautifulSoup(p.html, "html.parser")
        headings = soup.find_all(re.compile("^h[1-6]$"))
        h1_texts = [h.get_text(strip=True) for h in headings if h.name == "h1"]
        h1_texts = [t for t in h1_texts if t]
        
        h1_pass = len(h1_texts) == 1 and 10 <= len(h1_texts[0]) <= 70
        skipped = False
        levels = [int(h.name[1]) for h in headings]
        prev_level = 0
        for level in levels:
            if prev_level > 0 and level > prev_level + 1:
                skipped = True
                break
            prev_level = level
            
        page_pass = h1_pass and not skipped
        if page_pass: heading_pass_count += 1
        heading_details.append({"url": p.url, "h1_count": len(h1_texts), "h1_pass": h1_pass, "skipped_levels": skipped, "page_pass": page_pass})
        
    heading_pct = (heading_pass_count / crawl.pages_crawled) * 100
    
    metrics.append(MetricResult(
        name="Heading Hierarchy", passed=(heading_pct >= 90.0), score=round(heading_pct, 1),
        summary=f"{heading_pass_count}/{crawl.pages_crawled} pages passed (need >=90%).", details={"pages": heading_details}
    ))

    return metrics