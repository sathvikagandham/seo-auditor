# Placeholder - implemented in Stage 1
import socket
import ipaddress
import time
from urllib.parse import urlparse, urljoin
from collections import deque
import httpx
from bs4 import BeautifulSoup
from typing import Optional

from app.schemas import CrawlResult, CrawledPage, BrokenLink

def validate_url(url: str) -> str:
    """Validates URL and protects against SSRF by blocking private/internal IPs."""
    url = url.strip()
    if not url:
        raise ValueError("URL cannot be empty.")
        
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must use http or https scheme.")
    if not parsed.hostname:
        raise ValueError("URL must contain a valid hostname.")

    try:
        # Resolve hostname to IP addresses
        addr_info = socket.getaddrinfo(parsed.hostname, None)
        for info in addr_info:
            ip = ipaddress.ip_address(info[4][0])
            # Reject private (192.168.x.x), loopback (127.0.0.1), link-local, reserved, or unspecified (0.0.0.0)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                raise ValueError(f"URL resolves to a restricted IP address: {ip}")
            
    except socket.gaierror:
        raise ValueError("Could not resolve hostname. Check your network or proxy settings.")
        
    return url

def normalize_url(url: str) -> str:
    """Strips fragments (#) and trailing slashes to prevent duplicate crawling."""
    parsed = urlparse(url)._replace(fragment="")
    url = parsed.geturl()
    if url.endswith("/") and parsed.path != "/":
        url = url.rstrip("/")
    return url

def is_internal_link(link: str, base_url: str) -> bool:
    """Determines if a link belongs to the same host and is a crawlable HTML page."""
    if link.startswith(("mailto:", "tel:", "javascript:")):
        return False
        
    parsed = urlparse(link)
    base = urlparse(base_url)
    
    # Must be same hostname
    if parsed.netloc and parsed.netloc != base.netloc:
        return False
        
    # Skip static assets
    ext = parsed.path.split(".")[-1].lower()
    if ext in ("png", "jpg", "jpeg", "svg", "gif", "pdf", "css", "js", "zip"):
        return False
        
    return True

def _fetch_with_redirects(client: httpx.Client, url: str, max_redirects: int = 5) -> httpx.Response:
    """Manually follows redirects while validating every new URL against SSRF."""
    current_url = url
    redirects = 0
    while redirects <= max_redirects:
        validate_url(current_url) # Validate the redirect target!
        resp = client.get(current_url, follow_redirects=False)
        if resp.is_redirect:
            current_url = urljoin(current_url, resp.headers["location"])
            redirects += 1
        else:
            return resp
    raise ValueError("Redirect loop or max redirects exceeded.")

def crawl_site(
    start_url: str, 
    max_pages: int = 25, 
    max_depth: int = 2, 
    timeout: float = 10.0, 
    delay_seconds: float = 0.1,
    client: Optional[httpx.Client] = None
) -> CrawlResult:
    """Breadth-First Search crawler with scope limits and polite rate limiting."""
    start_url = validate_url(start_url)
    base_url = f"{urlparse(start_url).scheme}://{urlparse(start_url).netloc}"
    
    # Allow dependency injection for offline tests
    if client is None:
        client = httpx.Client(
            headers={"User-Agent": "SEOAuditBot/1.0 (Assignment)"},
            timeout=timeout
        )

    # 1. Fetch robots.txt and llms.txt
    robots_txt = None
    llms_txt_present = False
    try:
        r_resp = _fetch_with_redirects(client, urljoin(base_url, "/robots.txt"))
        if r_resp.status_code == 200:
            robots_txt = r_resp.text
    except Exception:
        pass # Graceful fallback if robots.txt fails

    try:
        l_resp = _fetch_with_redirects(client, urljoin(base_url, "/llms.txt"))
        if l_resp.status_code == 200 and len(l_resp.text.strip()) > 0:
            llms_txt_present = True
    except Exception:
        pass

    # 2. BFS Setup
    visited = set()
    queue = deque([(start_url, 0)])
    pages = []
    broken_links = []
    crawl_errors = []
    discovered_from = {} # Tracks which page found which link

    while queue and len(visited) < max_pages:
        current_url, depth = queue.popleft()
        
        if current_url in visited:
            continue
            
        visited.add(current_url)
        if delay_seconds > 0:
            time.sleep(delay_seconds)

        try:
            resp = _fetch_with_redirects(client, current_url)
            
            # Record 4xx / 5xx responses as broken links
            if resp.status_code >= 400:
                broken_links.append(BrokenLink(
                    url=current_url,
                    status_code=resp.status_code,
                    found_on=discovered_from.get(current_url, "start_url")
                ))
                continue # Don't parse HTML if it's an error page

            # Parse HTML pages
            if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                soup = BeautifulSoup(resp.text, "html.parser")
                internal_links = []
                
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"]
                    abs_url = urljoin(current_url, href)
                    
                    if is_internal_link(abs_url, current_url):
                        norm_url = normalize_url(abs_url)
                        internal_links.append(norm_url)
                        
                        # Enqueue if unseen and within depth limit
                        if norm_url not in visited and depth < max_depth:
                            if norm_url not in discovered_from:
                                discovered_from[norm_url] = current_url
                            queue.append((norm_url, depth + 1))
                            
                pages.append(CrawledPage(
                    url=current_url,
                    status_code=resp.status_code,
                    html=resp.text,
                    headers=dict(resp.headers),
                    internal_links=list(set(internal_links)) # Deduplicate per page
                ))
                
        except Exception as e:
            # Catch timeouts, DNS errors, SSRF redirect blocks cleanly
            crawl_errors.append(f"Error on {current_url}: {str(e)}")

    return CrawlResult(
        start_url=start_url,
        pages_crawled=len(pages),
        pages=pages,
        broken_links=broken_links,
        robots_txt=robots_txt,
        llms_txt_present=llms_txt_present,
        crawl_errors=crawl_errors
    )