import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
import httpx
from app.main import app
from app.crawler import crawl_site
from app.metrics import evaluate_metrics
from app.scoring import compute_overall_score

client = TestClient(app)

# Mock DNS resolution host-aware to prevent recursion errors
@pytest.fixture(autouse=True)
def mock_dns():
    with patch("socket.getaddrinfo") as mock:
        def side_effect(host, *args, **kwargs):
            if host in ("127.0.0.1", "localhost"):
                return [(2, 1, 6, '', ('127.0.0.1', 0))]
            if host == "169.254.169.254":
                return [(2, 1, 6, '', ('169.254.169.254', 0))]
            # Default to a safe public IP for all other test URLs
            return [(2, 1, 6, '', ('93.184.216.34', 0))]
        mock.side_effect = side_effect
        yield mock

def create_mock_client(handler_func):
    transport = httpx.MockTransport(handler_func)
    return httpx.Client(transport=transport)

# 1. Valid mocked site crawl
def test_valid_site_audit():
    def handler(request):
        if request.url.path == "/":
            return httpx.Response(200, text="""<html><head><title>This is a perfect title that is 30-60 chars</title>
            <meta name='description' content='This is a meta description that is between 70 and 160 characters long. It is a good description.'>
            <script type='application/ld+json'>{"@context":"https://schema.org","@type":"WebSite"}</script></head>
            <body><h1>This is a valid H1 heading</h1></body></html>""", headers={"content-type": "text/html"})
        elif request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        elif request.url.path == "/llms.txt":
            return httpx.Response(404)
        return httpx.Response(404)
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com", client=mock_c)
    m = evaluate_metrics(r)
    score = compute_overall_score(m)
    
    assert r.pages_crawled == 1
    assert score > 80.0
    assert m[0].passed is True # Title/Meta
    assert m[1].passed is True # Broken links
    assert m[2].passed is True # AI Crawler
    assert m[3].passed is True # JSON-LD
    assert m[4].passed is True # Heading

# 2. Invalid inputs & SSRF
def test_invalid_inputs_and_ssrf():
    res = client.post("/audit", json={"url": "not-a-url"})
    assert res.status_code == 400
    
    res = client.post("/audit", json={"url": "http://127.0.0.1"})
    assert res.status_code == 400
    assert "restricted IP" in res.json()["detail"]
    
    res = client.post("/audit", json={"url": "http://169.254.169.254/latest/meta-data/"})
    assert res.status_code == 400

# 3. Broken links (404 & 500)
def test_broken_internal_links():
    def handler(request):
        if request.url.path == "/":
            return httpx.Response(200, text="<html><body><a href='/missing'>404</a><a href='/error'>500</a></body></html>", headers={"content-type": "text/html"})
        elif request.url.path == "/missing":
            return httpx.Response(404)
        elif request.url.path == "/error":
            return httpx.Response(500)
        return httpx.Response(404)
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com", client=mock_c)
    m = evaluate_metrics(r)
    
    broken_metric = next(m for m in m if m.name == "Broken Internal Links")
    assert broken_metric.passed is False
    assert len(r.broken_links) == 2
    assert r.broken_links[0].status_code == 404
    assert r.broken_links[0].found_on == "https://example.com"
    assert r.broken_links[1].status_code == 500

# 4. Title and Meta boundaries
def test_title_and_meta_boundaries():
    test_cases = [
        ("A" * 29, "B" * 70, False), 
        ("A" * 30, "B" * 70, True),  
        ("A" * 60, "B" * 160, True), 
        ("A" * 61, "B" * 160, False),
        ("A" * 30, "B" * 69, False), 
        ("A" * 30, "B" * 161, False) 
    ]
    
    for title, meta, expected_pass in test_cases:
        def handler(request, t=title, m=meta):
            if request.url.path == "/":
                return httpx.Response(200, text=f"<html><head><title>{t}</title><meta name='description' content='{m}'></head></html>", headers={"content-type": "text/html"})
            return httpx.Response(404)
            
        mock_c = create_mock_client(handler)
        r = crawl_site("https://example.com", client=mock_c)
        m = evaluate_metrics(r)
        tm_metric = next(m for m in m if m.name == "Title & Meta Description")
        assert tm_metric.passed is expected_pass

# 5. Circular links edge case
def test_circular_links_edge_case():
    def handler(request):
        if request.url.path in ("/robots.txt", "/llms.txt"):
            return httpx.Response(404)
        elif request.url.path == "/a":
            return httpx.Response(200, text="<html><a href='/b'>B</a></html>", headers={"content-type": "text/html"})
        elif request.url.path == "/b":
            return httpx.Response(200, text="<html><a href='/a'>A</a></html>", headers={"content-type": "text/html"})
        return httpx.Response(404)
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com/a", client=mock_c)
    
    assert r.pages_crawled == 2
    assert r.crawl_errors == []

# 6. Zero-page crawl (DNS failure)
def test_zero_page_crawl():
    def handler(request):
        raise httpx.ConnectError("Connection failed")
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com", client=mock_c)
    
    assert r.pages_crawled == 0
    assert len(r.crawl_errors) > 0
    
    m = evaluate_metrics(r)
    assert len(m) == 5
    assert all(metric.score == 0.0 for metric in m)

# 7. JSON-LD Edge Cases (Malformed, List, @graph)
def test_json_ld_edge_cases():
    def handler(request):
        if request.url.path == "/malformed":
            return httpx.Response(200, text="<html><script type='application/ld+json'>{broken json</script></html>", headers={"content-type": "text/html"})
        elif request.url.path == "/list":
            return httpx.Response(200, text="""<html><script type='application/ld+json'>[{"@context":"https://schema.org","@type":"WebSite"}]</script></html>""", headers={"content-type": "text/html"})
        elif request.url.path == "/graph":
            return httpx.Response(200, text="""<html><script type='application/ld+json'>{"@context":"https://schema.org","@graph":[{"@type":"WebPage"}]}</script></html>""", headers={"content-type": "text/html"})
        return httpx.Response(404)
        
    mock_c = create_mock_client(handler)
    
    # Test Malformed JSON
    r1 = crawl_site("https://example.com/malformed", client=mock_c)
    m1 = evaluate_metrics(r1)
    assert m1[3].details["syntax_errors"] == 1
    assert m1[3].passed is False
    
    # Test List format
    r2 = crawl_site("https://example.com/list", client=mock_c)
    m2 = evaluate_metrics(r2)
    assert m2[3].details["syntax_errors"] == 0
    assert "WebSite" in m2[3].details["detected_types"]
    
    # Test @graph format
    r3 = crawl_site("https://example.com/graph", client=mock_c)
    m3 = evaluate_metrics(r3)
    assert m3[3].details["syntax_errors"] == 0
    assert "WebPage" in m3[3].details["detected_types"]

# 8. Redirect-based SSRF Protection
def test_redirect_ssrf_protection():
    def handler(request):
        if request.url.path == "/":
            # Simulate a malicious redirect to localhost
            return httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})
        return httpx.Response(404)
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com", client=mock_c)
    
    # Should terminate and log an error rather than following the redirect
    assert r.pages_crawled == 0
    assert len(r.crawl_errors) > 0
    assert "restricted IP" in r.crawl_errors[0]

# 9. Dirty HTML (Uppercase Meta tags, missing title)
def test_dirty_html_meta():
    def handler(request):
        # Missing title, uppercase META description
        return httpx.Response(200, text="""<html><head><META NAME="DESCRIPTION" content="This is a valid uppercase meta description that is between 70 and 160 characters long."></head><body></body></html>""", headers={"content-type": "text/html"})
        
    mock_c = create_mock_client(handler)
    r = crawl_site("https://example.com", client=mock_c)
    m = evaluate_metrics(r)
    
    tm_metric = next(m for m in m if m.name == "Title & Meta Description")
    # Should gracefully handle missing title and find the uppercase meta
    assert tm_metric.details["pages"][0]["title"] == ""
    assert 70 <= tm_metric.details["pages"][0]["meta_length"] <= 160
    assert tm_metric.details["pages"][0]["meta_pass"] is True
    assert tm_metric.passed is False # Fails because title is missing