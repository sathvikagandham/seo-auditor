# Placeholder - implemented in Stage 2
from app.schemas import MetricResult

def compute_overall_score(metrics: list[MetricResult]) -> float:
    """
    Computes a weighted average score (0-100).
    Weights: Broken (25%), Title/Meta (25%), AI (20%), JSON-LD (15%), Headings (15%).
    """
    weights = {
        "Broken Internal Links": 0.25,
        "Title & Meta Description": 0.25,
        "AI Crawler & Indexability": 0.20,
        "Structured Data (JSON-LD)": 0.15,
        "Heading Hierarchy": 0.15
    }
    
    total_score = 0.0
    for m in metrics:
        weight = weights.get(m.name, 0.0)
        total_score += m.score * weight
        
    return round(total_score, 1)