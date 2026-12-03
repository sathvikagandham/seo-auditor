from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from app.schemas import AuditRequest, AuditReport
from app.crawler import crawl_site, validate_url
from app.metrics import evaluate_metrics
from app.scoring import compute_overall_score
from app.llm_advisor import generate_action_plan

app = FastAPI(title="AI Marketing Intelligence Assistant")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/audit", response_model=AuditReport)
def audit(request: AuditRequest):
    try:
        validate_url(request.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    try:
        crawl = crawl_site(request.url, max_pages=request.max_pages)
        metrics = evaluate_metrics(crawl)
        score = compute_overall_score(metrics)
        
        report_dict = {
            "url": request.url,
            "pages_crawled": crawl.pages_crawled,
            "overall_score": score,
            "metrics": [m.model_dump() for m in metrics],
            "crawl_errors": crawl.crawl_errors
        }
        
        # Moved inside try/except so if LLM completely crashes, we catch it cleanly
        action_plan = generate_action_plan(report_dict)
        
        return AuditReport(
            url=request.url,
            pages_crawled=crawl.pages_crawled,
            overall_score=score,
            metrics=metrics,
            action_plan=action_plan,
            crawl_errors=crawl.crawl_errors
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Audit failed: {str(e)}")

@app.get("/", response_class=HTMLResponse)
def index():
    return """
    <html>
        <head><title>SEO Audit Tool</title></head>
        <body style="font-family: sans-serif; padding: 20px;">
            <h2>AI Marketing Intelligence Assistant</h2>
            <input type="text" id="url" placeholder="https://example.com" style="width: 300px; padding: 5px;">
            <button onclick="runAudit()" style="padding: 5px 10px;">Run Audit</button>
            <pre id="result" style="background: #f4f4f4; padding: 15px; margin-top: 20px; max-height: 500px; overflow: auto;"></pre>
            <script>
                async function runAudit() {
                    const url = document.getElementById('url').value;
                    document.getElementById('result').textContent = "Loading...";
                    try {
                        const res = await fetch('/audit', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({url: url, max_pages: 10})
                        });
                        const data = await res.json();
                        document.getElementById('result').textContent = JSON.stringify(data, null, 2);
                    } catch (e) {
                        document.getElementById('result').textContent = "Error: " + e.message;
                    }
                }
            </script>
        </body>
    </html>
    """