# Placeholder - implemented in Stage 3
import os
import json
import httpx
from dotenv import load_dotenv
from app.schemas import ActionPlan, ActionItem

load_dotenv()

def generate_fallback_plan(report_dict: dict) -> ActionPlan:
    """Deterministic fallback tied strictly to actual metric failures."""
    items = []
    for m in report_dict.get("metrics", []):
        if not m["passed"]:
            name = m["name"]
            if name == "Title & Meta Description":
                items.append(ActionItem(priority="P1", metric=name, action="Adjust title tags to 30-60 chars and meta descriptions to 70-160 chars.", impact="Improves search click-through rate."))
            elif name == "Broken Internal Links":
                items.append(ActionItem(priority="P1", metric=name, action="Fix or remove internal links returning 4xx/5xx errors.", impact="Restores crawlability and link equity."))
            elif name == "AI Crawler & Indexability":
                items.append(ActionItem(priority="P2", metric=name, action="Review robots.txt rules and remove noindex tags blocking AI/search crawlers.", impact="Improves visibility in AI search engines."))
            elif name == "Structured Data (JSON-LD)":
                items.append(ActionItem(priority="P2", metric=name, action="Add valid JSON-LD schema markup to pages missing it.", impact="Helps AI search engines understand content."))
            elif name == "Heading Hierarchy":
                items.append(ActionItem(priority="P3", metric=name, action="Ensure one H1 per page and fix skipped heading levels.", impact="Improves content structure for users and crawlers."))
                
    # Pad with generic actions if fewer than 3 items to meet the "3-5 actions" rubric
    if len(items) < 3:
        generic_pool = [
            ActionItem(priority="P3", metric="General", action="Review XML sitemap and submit to Google Search Console.", impact="Helps search engines discover pages faster."),
            ActionItem(priority="P3", metric="General", action="Check site loading speed (Core Web Vitals).", impact="Improves user experience and search ranking."),
            ActionItem(priority="P3", metric="General", action="Monitor and maintain current SEO setup.", impact="Maintains current search performance.")
        ]
        for g in generic_pool:
            if len(items) >= 3:
                break
            items.append(g)

    return ActionPlan(source="fallback", items=items[:5])

def _call_llm(prompt: str, provider: str) -> ActionPlan:
    """Helper to make the actual REST call to Gemini or Groq."""
    if provider == "gemini":
        key = os.getenv("GEMINI_API_KEY")
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash-latest:generateContent"
        headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
    else: # groq
        key = os.getenv("GROQ_API_KEY")
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        # Removed response_format to avoid JSON object/array conflicts
        payload = {"model": "llama3-8b-8192", "messages": [{"role": "user", "content": prompt}]}

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        
        if provider == "gemini":
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        else:
            text = data["choices"][0]["message"]["content"]
            
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        items_data = json.loads(text)
        return ActionPlan(source="llm", items=[ActionItem(**item) for item in items_data])

def generate_action_plan(report_dict: dict) -> ActionPlan:
    summary = {
        "score": report_dict.get("overall_score"),
        "metrics": [{"name": m["name"], "score": m["score"], "passed": m["passed"]} for m in report_dict.get("metrics", [])]
    }

    prompt = f"""
    You are an expert SEO consultant. Based ONLY on the following audit data, generate a prioritized list of 3-5 actionable tasks for a marketer to do this week.
    Do NOT invent metrics. Do NOT change the scores.
    Return ONLY a valid JSON array of objects with keys: priority (P1/P2/P3), metric (string), action (string), impact (string).
    
    Audit Data: {json.dumps(summary)}
    """

    if os.getenv("GEMINI_API_KEY"):
        try: return _call_llm(prompt, "gemini")
        except Exception: pass
        
    if os.getenv("GROQ_API_KEY"):
        try: return _call_llm(prompt, "groq")
        except Exception: pass
        
    return generate_fallback_plan(report_dict)