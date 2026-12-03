# AI Marketing Intelligence Assistant

A FastAPI-based SEO audit tool designed for marketing teams. It crawls a product website, computes 5 deterministic SEO metrics, generates an overall 0-100 score, and uses an LLM to generate a prioritized weekly action plan.

## Setup
1. Create a virtual environment and activate it:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1  # Windows
   source .venv/bin/activate     # Mac/Linux