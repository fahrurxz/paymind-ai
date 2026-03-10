"""
evaluator.py — Cost vs. benefit analysis for premium tool usage.

Determines whether the agent should pay USDT for AI compute access.

Two-Party Economic Model (real Oracle Economy simulation):
  ┌─────────────────────────┐          ┌──────────────────────────────────┐
  │  Agent Wallet (consumer)│─USDT──→  │  Compute Treasury (provider)     │
  │  WDK self-custodial     │          │  AI Compute Marketplace          │
  │  wallet on Sepolia      │←insights─│  0xC86D... (INDEPENDENT wallet)  │
  └─────────────────────────┘          └──────────────────────────────────┘

  The treasury is an INDEPENDENTLY CONTROLLED address separate from the
  agent. The agent genuinely sends USDT *out* of its own wallet to pay
  for compute. In production this would be a registered oracle/inference
  provider on a decentralised compute marketplace (e.g., Bittensor, Akash).
  The agent acts as a self-sovereign economic actor shopping for compute
  from external providers — it is NOT sending funds to itself.

The economic logic: raw on-chain data (DeFiLlama, CoinGecko) is freely
available, but *processing* it — risk-scoring 1,200+ protocols, running
ML-based sentiment models, detecting NFT wash-trading — requires GPU
compute that the external Compute Marketplace charges for via USDT
micropayments. Agent pays → receives premium analysis → user captures
actionable insight worth far more than the compute fee paid.
"""

from typing import Tuple


# Maps task categories to their payment decision metadata
PAID_TOOL_TRIGGERS = {
    "defi": {
        "keywords": ["defi", "yield", "apy", "protocol", "liquidity", "staking", "farming", "earn"],
        "reason": (
            "PayMind AI Engine charges a USDT compute fee to run risk-scoring "
            "across 1,200+ on-chain yield protocols, apply ML-based TVL decay "
            "detection, and surface the top low-risk opportunities in real time."
        ),
        "cost": 0.20,
        "expected_value": 18.50,
    },
    "crypto": {
        "keywords": ["bitcoin", "ethereum", "btc", "eth", "crypto", "price", "market", "trading"],
        "reason": (
            "Real-time on-chain flow analysis and market sentiment scoring "
            "require GPU inference on live L1/L2 mempool data. "
            "The PayMind quant engine charges a per-analysis USDT fee."
        ),
        "cost": 0.10,
        "expected_value": 9.20,
    },
    "nft": {
        "keywords": ["nft", "collectible", "opensea", "floor price", "mint", "collection"],
        "reason": (
            "NFT wash-trade detection and rarity-adjusted floor pricing run on "
            "a specialised ML pipeline. PayMind AI charges a USDT compute fee "
            "per collection scan to cover model inference costs."
        ),
        "cost": 0.15,
        "expected_value": 11.75,
    },
    "gold": {
        # XAU₮ (Tether Gold) micropayment — agent pays in gold-backed stablecoin
        # for precious-metals analysis, honouring Tether's full asset spectrum.
        "keywords": ["gold", "xaut", "xau", "tether gold", "precious metal", "commodity", "silver"],
        "reason": (
            "Precious-metals price modelling and macro correlation analysis "
            "require specialised quant compute. PayMind AI pays a small XAU\u20ae "
            "(Tether Gold) fee — matching the asset class being analysed."
        ),
        "cost": 0.000005,   # ~0.50 USD at ~100,000 USD/oz — micro XAU₮ unit
        "expected_value": 0.000050,
        "currency": "XAUT",
    },
}


def evaluate_tool_requirement(
    task: str, goal: str
) -> Tuple[bool, str, float, bool]:
    """
    Evaluate whether a premium tool is needed and whether the cost is justified.

    Returns:
        need_payment   — True if a paid tool is required
        payment_reason — Human-readable explanation
        tool_cost      — Cost in USDT
        payment_approved — True if expected_value >= tool_cost
    """
    combined = (task + " " + goal).lower()

    for category, config in PAID_TOOL_TRIGGERS.items():
        if any(kw in combined for kw in config["keywords"]):
            approved  = config["expected_value"] >= config["cost"]
            currency  = config.get("currency", "USDT")
            return True, config["reason"], config["cost"], approved, currency

    # No premium tool needed
    return (
        False,
        "This task can be completed using freely available data sources.",
        0.0,
        False,
        "USDT",
    )
