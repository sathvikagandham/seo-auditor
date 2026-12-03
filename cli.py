import sys
import json
from app.crawler import crawl_site, validate_url
from app.metrics import evaluate_metrics
from app.scoring import compute_overall_score
from app.llm_advisor import generate_action_plan

def main():
    if len(sys.argv) < 2:
        print("Usage: python cli.py <url> [max_pages]")
        sys.exit(1)
        
    url = sys.argv[1]
    
    try:
        max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    except ValueError:
        print("Error: max_pages must be a valid integer.")
        sys.exit(1)
        
    max_pages = min(max(1, max_pages), 50)
    
    try:
        validate_url(url)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
        
    print(f"Auditing {url} (max_pages={max_pages})...")
    crawl = crawl_site(url, max_pages=max_pages)
    metrics = evaluate_metrics(crawl)
    score = compute_overall_score(metrics)
    
    report_dict = {
        "url": url,
        "pages_crawled": crawl.pages_crawled,
        "overall_score": score,
        "metrics": [m.model_dump() for m in metrics],
        "crawl_errors": crawl.crawl_errors
    }
    
    plan = generate_action_plan(report_dict)
    report_dict["action_plan"] = plan.model_dump()
    
    print(json.dumps(report_dict, indent=2))

if __name__ == "__main__":
    main()