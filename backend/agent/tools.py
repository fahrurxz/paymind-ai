"""
tools.py — Premium tool library for PayMind AI.

Real APIs used (no key required):
  - DeFiLlama Yields API  →  https://yields.llama.fi/pools
  - CoinGecko Simple API  →  https://api.coingecko.com/api/v3/simple/price

Each function tries the live API first (10 s timeout) and falls back
to static mock data so the demo always works, even offline.
"""

import httpx
from datetime import datetime, timezone
from typing import Any, Dict, List

# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
DEFI_LLAMA_URL  = "https://yields.llama.fi/pools"
COINGECKO_URL   = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=bitcoin,ethereum&vs_currencies=usd"
    "&include_24hr_change=true&include_market_cap=true"
)
# Reservoir Tools — free public API for NFT collection data (no key required)
RESERVOIR_NFT_URL = "https://api.reservoir.tools/collections/v7"


# ---------------------------------------------------------------------------
# DeFiLlama — Live yield data
# ---------------------------------------------------------------------------

def call_premium_defi_tool() -> Dict[str, Any]:
    """
    Fetch live yield-pool data from DeFiLlama.
    Filters for stablecoin pools with TVL > $10 M and APY 1–40 %.
    Falls back to mock data on any error.
    """
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(DEFI_LLAMA_URL)
            resp.raise_for_status()
            pools: List[Dict] = resp.json().get("data", [])

        total = len(pools)

        # Filter: stablecoin, sane APY range, meaningful TVL, active
        filtered = [
            p for p in pools
            if p.get("stablecoin") is True
            and 1.0 < p.get("apy", 0) < 40.0
            and p.get("tvlUsd", 0) > 10_000_000
        ]

        # Normalize all qualifying pools then filter by risk
        protocols = [_normalize_pool(p) for p in filtered]
        low_risk  = [p for p in protocols if p["risk_score"] <= 3]

        # Sort low-risk: lowest risk first, then best APY
        low_risk.sort(key=lambda p: (p["risk_score"], -p["apy"]))

        return {
            "source": "DeFiLlama Yields API (Live Data)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_protocols_scanned": total,
            "low_risk_protocols": low_risk[:6],
            "top_pick": low_risk[0] if low_risk else (protocols[0] if protocols else None),
        }

    except Exception as exc:
        # Return mock data with a note so the demo never breaks
        result = _mock_defi()
        result["source"] = f"DeFiLlama Mock Fallback (API error: {exc})"
        return result


def _normalize_pool(p: Dict) -> Dict[str, Any]:
    """Map a raw DeFiLlama pool dict to our internal schema."""
    return {
        "protocol":      p.get("project", "unknown").replace("-", " ").title(),
        "network":       p.get("chain", "Unknown"),
        "apy":           round(p.get("apy", 0.0), 2),
        "risk_score":    _risk_score(p),
        "liquidity_usd": int(p.get("tvlUsd", 0)),
        "token":         p.get("symbol", "???"),
    }


def _risk_score(p: Dict) -> int:
    """
    Estimate a 1–10 risk score from TVL and IL-risk fields.
    Lower is safer.
    """
    tvl  = p.get("tvlUsd", 0)
    il   = p.get("ilRisk", "yes")
    proj = p.get("project", "").lower()

    score = 5
    if tvl > 1_000_000_000:   score -= 2
    elif tvl > 500_000_000:   score -= 1
    elif tvl < 50_000_000:    score += 1

    if il == "no":             score -= 1
    elif il == "yes":          score += 1

    # Well-audited protocols earn a further discount
    if any(k in proj for k in ("aave", "compound", "curve", "maker", "morpho")):
        score -= 1

    return max(1, min(10, score))


# ---------------------------------------------------------------------------
# CoinGecko — Live crypto price data
# ---------------------------------------------------------------------------

def call_premium_crypto_tool() -> Dict[str, Any]:
    """
    Fetch current BTC and ETH price data from CoinGecko (free, no key).
    Falls back to mock data on any error.
    """
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(COINGECKO_URL)
            resp.raise_for_status()
            raw = resp.json()

        def _coin(key: str, name: str, symbol: str) -> Dict:
            d = raw.get(key, {})
            change = round(d.get("usd_24h_change", 0.0), 2)
            return {
                "price":        round(d.get("usd", 0), 2),
                "24h_change":   change,
                "market_cap":   int(d.get("usd_market_cap", 0)),
                "sentiment":    "bullish" if change > 0 else "bearish",
            }

        return {
            "source":      "CoinGecko API (Live Data)",
            "timestamp":   datetime.now(timezone.utc).isoformat(),
            "market_data": {
                "bitcoin":  _coin("bitcoin",  "Bitcoin",  "BTC"),
                "ethereum": _coin("ethereum", "Ethereum", "ETH"),
            },
        }

    except Exception as exc:
        result = _mock_crypto()
        result["source"] = f"CoinGecko Mock Fallback (API error: {exc})"
        return result


# ---------------------------------------------------------------------------
# NFT — Reservoir Tools public API (free, no key required for basic data)
# ---------------------------------------------------------------------------

def call_premium_nft_tool() -> Dict[str, Any]:
    """
    Fetch top NFT collections by 24h volume from Reservoir.tools public API.
    Falls back to curated mock data on any error.
    """
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                RESERVOIR_NFT_URL,
                params={"limit": 5, "sortBy": "1DayVolume"},
                headers={"x-api-key": "demo-api-key"},
            )
            resp.raise_for_status()
            data = resp.json()

        collections = []
        for c in data.get("collections", []):
            floor  = c.get("floorAsk", {})
            native = (floor.get("price") or {}).get("amount", {}).get("native", 0) or 0
            vol_1d = (c.get("volume") or {}).get("1day", 0) or 0
            collections.append({
                "collection":     c.get("name", "Unknown"),
                "floor_price_eth": round(float(native), 3),
                "volume_24h_eth":  round(float(vol_1d), 2),
                "holders":         int(c.get("ownerCount", 0) or 0),
            })

        if not collections:
            raise ValueError("Empty collection list from Reservoir API")

        return {
            "source":      "Reservoir API (Live Data)",
            "timestamp":   datetime.now(timezone.utc).isoformat(),
            "collections": collections,
        }

    except Exception as exc:
        result = _mock_nft()
        result["source"] = f"NFT Mock Fallback (Reservoir API error: {exc})"
        return result


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

def execute_tool(task: str) -> Dict[str, Any]:
    """Route to the correct tool based on task keywords."""
    t = task.lower()

    if any(k in t for k in ["defi", "yield", "apy", "protocol", "staking", "farming", "liquidity", "earn"]):
        return call_premium_defi_tool()

    if any(k in t for k in ["nft", "floor price", "opensea", "collectible", "collection"]):
        return call_premium_nft_tool()

    if any(k in t for k in ["bitcoin", "ethereum", "btc", "eth", "crypto", "price", "market"]):
        return call_premium_crypto_tool()

    return {"source": "Generic Free Data API", "message": "No specialised tool matched.", "status": "ok"}


# ---------------------------------------------------------------------------
# Mock fallback datasets
# ---------------------------------------------------------------------------

def _mock_defi() -> Dict[str, Any]:
    protocols = [
        {"protocol": "Aave V3",      "network": "Ethereum", "apy": 4.85, "risk_score": 2, "liquidity_usd": 8_500_000_000, "token": "USDC"},
        {"protocol": "Morpho Blue",  "network": "Ethereum", "apy": 5.67, "risk_score": 2, "liquidity_usd": 1_200_000_000, "token": "USDC"},
        {"protocol": "Compound III", "network": "Ethereum", "apy": 5.12, "risk_score": 2, "liquidity_usd": 3_200_000_000, "token": "USDC"},
        {"protocol": "Curve Finance","network": "Ethereum", "apy": 6.43, "risk_score": 3, "liquidity_usd": 4_100_000_000, "token": "3CRV"},
        {"protocol": "Fluid Protocol","network": "Arbitrum","apy": 5.88, "risk_score": 3, "liquidity_usd":   890_000_000, "token": "USDC"},
    ]
    low_risk = [p for p in protocols if p["risk_score"] <= 3]
    return {
        "source": "DeFiLlama Mock (cached)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_protocols_scanned": 1500,
        "low_risk_protocols": low_risk,
        "top_pick": low_risk[0],
    }


def _mock_crypto() -> Dict[str, Any]:
    return {
        "source": "CoinGecko Mock (cached)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "bitcoin":  {"price": 94_250.0, "24h_change": 1.8, "market_cap": 1_860_000_000_000, "sentiment": "bullish"},
            "ethereum": {"price":  3_420.0, "24h_change": 2.3, "market_cap":   411_000_000_000, "sentiment": "bullish"},
        },
    }


def _mock_nft() -> Dict[str, Any]:
    return {
        "source": "Mock NFT Data (no free public API without key)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "collections": [
            {"collection": "CryptoPunks",          "floor_price_eth": 48.5, "volume_24h_eth": 120.4, "holders": 3_500},
            {"collection": "Bored Ape Yacht Club",  "floor_price_eth": 12.3, "volume_24h_eth":  85.2, "holders": 6_400},
            {"collection": "Azuki",                 "floor_price_eth":  8.1, "volume_24h_eth": 210.7, "holders": 5_800},
        ],
    }
