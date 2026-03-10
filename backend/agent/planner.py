"""
planner.py — Goal extraction and execution plan generation.

When an LLM is configured (OPENAI_API_KEY or GEMINI_API_KEY in .env),
it uses the model to understand ANY task and generate a tailored plan.

Falls back to keyword matching if no API key is available,
so the project still works fully offline.
"""

import json
from typing import Tuple, List

from agent.llm import get_llm_response

# ---------------------------------------------------------------------------
# LLM prompts
# ---------------------------------------------------------------------------

_SYSTEM = """You are a financial AI agent planner. Given a user task, return a JSON object with:
- "goal": a single clear sentence describing the objective
- "plan": an array of exactly 5-6 specific, actionable execution steps

Return ONLY valid JSON. No markdown, no explanation."""

_PROMPT = "Task: {task}\n\nReturn JSON with keys: goal (string), plan (array of 5-6 strings)."


# Task templates: each maps a category to keywords, goal, and plan steps
TASK_TEMPLATES = {
    "defi": {
        "keywords": ["defi", "yield", "apy", "protocol", "liquidity", "staking", "farming", "earn"],
        "goal": "Identify the best low-risk DeFi yield opportunities currently available",
        "plan": [
            "Scan the DeFi landscape for active yield protocols via live on-chain data",
            "Filter protocols by risk score (target: low-risk, score ≤ 3/10)",
            "Pay USDT compute fee → unlock AI risk-scoring engine across 1,200+ protocols",
            "Retrieve and process live APY rates with ML-based TVL decay detection",
            "Rank opportunities by risk-adjusted return and liquidity depth",
            "Generate final ranked recommendation with actionable entry points",
        ],
    },
    "crypto": {
        "keywords": ["bitcoin", "ethereum", "btc", "eth", "crypto", "price", "market", "trading"],
        "goal": "Analyze current cryptocurrency market conditions and identify key trends",
        "plan": [
            "Fetch latest price and volume data for target crypto assets",
            "Pay USDT compute fee → activate quant AI for on-chain flow analysis",
            "Run mempool sentiment scoring and whale activity detection",
            "Evaluate market momentum and macro indicators",
            "Generate market outlook with risk-adjusted trading signals",
        ],
    },
    "nft": {
        "keywords": ["nft", "collectible", "opensea", "floor price", "mint", "collection"],
        "goal": "Research top NFT collections by floor price and trading volume",
        "plan": [
            "Identify top NFT collections by 24h trading volume",
            "Pay USDT compute fee → activate NFT wash-trade detection ML pipeline",
            "Retrieve rarity-adjusted floor prices per collection",
            "Analyze holder distribution and trading velocity",
            "Provide ranked investment summary with wash-trade risk flags",
        ],
    },
}

# Fallback plan used when no category matches
DEFAULT_PLAN = [
    "Parse and understand the user's task in detail",
    "Identify the required data sources and tools",
    "Retrieve relevant information from available sources",
    "Analyze and synthesize the findings",
    "Compile and return the final report",
]


def extract_goal_and_plan(task: str) -> Tuple[str, List[str]]:
    """
    Given a raw user task string, return (goal, plan).

    1. Try LLM (OpenAI / Gemini) for full natural-language understanding.
    2. Fall back to keyword matching if no LLM is configured or call fails.
    """
    # --- LLM path ---
    raw = get_llm_response(_PROMPT.format(task=task), _SYSTEM, json_mode=True)
    if raw:
        try:
            data = json.loads(raw)
            goal = str(data.get("goal", "")).strip()
            plan = [str(s) for s in data.get("plan", [])]
            if goal and len(plan) >= 3:
                return goal, plan
        except Exception:
            pass

    # --- Keyword fallback ---
    return _keyword_fallback(task)


def _keyword_fallback(task: str) -> Tuple[str, List[str]]:
    """Offline keyword-based matching (no LLM required)."""
    task_lower = task.lower()
    for category, template in TASK_TEMPLATES.items():
        if any(kw in task_lower for kw in template["keywords"]):
            return template["goal"], template["plan"]

    goal = task.strip()
    if not goal.endswith("."):
        goal += "."
    return goal[0].upper() + goal[1:], DEFAULT_PLAN
