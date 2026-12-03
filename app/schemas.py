from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any

class AuditRequest(BaseModel):
    url: str
    max_pages: int = Field(default=25, ge=1, le=50)

class BrokenLink(BaseModel):
    url: str
    status_code: int
    found_on: str

class CrawledPage(BaseModel):
    url: str
    status_code: int
    html: str
    headers: Dict[str, str]
    internal_links: List[str]

class CrawlResult(BaseModel):
    start_url: str
    pages_crawled: int
    pages: List[CrawledPage]
    broken_links: List[BrokenLink]
    robots_txt: Optional[str] = None
    llms_txt_present: bool = False
    crawl_errors: List[str]

class MetricResult(BaseModel):
    name: str
    passed: bool
    score: float
    summary: str
    details: Dict[str, Any]

class ActionItem(BaseModel):
    priority: str
    metric: str
    action: str
    impact: str

class ActionPlan(BaseModel):
    source: str
    items: List[ActionItem]

class AuditReport(BaseModel):
    url: str
    pages_crawled: int
    overall_score: float
    metrics: List[MetricResult]
    action_plan: ActionPlan
    crawl_errors: List[str]