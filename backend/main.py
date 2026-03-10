"""
main.py — FastAPI application entry point for PayMind AI.

Exposes endpoints:
  GET  /health              — liveness check
  POST /run-agent           — runs the full AI agent loop on-demand
  GET  /autonomous/status   — latest results from the background DeFi scanner
  POST /autonomous/trigger  — manually trigger an immediate autonomous scan
  GET  /positions           — active DeFi position + closed history
  POST /defi/execute        — manually deposit or withdraw via Aave V3

CORS is open to allow the static HTML frontend to connect.
API keys and Web3 settings are loaded from backend/.env (see .env.example).

Autonomous loop: background asyncio task that every 30 minutes:
  1. Fetches live DeFiLlama APY data
  2. Reads on-chain Aave V3 APY directly from the Sepolia smart contract
  3. AUTO-DEPOSITS USDT when APY > HIGH_APY_THRESHOLD and no position is open
  4. AUTO-WITHDRAWS when on-chain APY drops below EXIT_APY_THRESHOLD
  5. Stores full agent reasoning (why it entered/exited) in positions.json
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
logger = logging.getLogger("paymind")

from dotenv import load_dotenv
load_dotenv()   # loads backend/.env into os.environ before anything else

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agent.models import TaskRequest, AgentResponse, DefiExecuteRequest
from agent.orchestrator import run_agent
from agent.tools import execute_tool
from agent.defi_executor import deposit_to_aave, withdraw_from_aave, get_reserve_info, get_usdt_balance, get_atoken_balance
from agent.position_tracker import (
    get_active_position, get_all_positions, get_stats,
    open_position, close_position, update_active,
)

# ---------------------------------------------------------------------------
# Autonomous scanner state (module-level singleton)
# ---------------------------------------------------------------------------

HIGH_APY_THRESHOLD  = 10.0        # trigger deposit when a low-risk pool exceeds this APY
# EXIT_APY_THRESHOLD is intentionally low (0.5%) for Ethereum Sepolia testnet:
#   Aave Sepolia reports near-zero synthetic rates (often < 0.01% on testnet).
#   In mainnet production the sensible threshold would be 2–3%.
#   Override via EXIT_APY_THRESHOLD env var for live deployment.
EXIT_APY_THRESHOLD  = float(os.getenv("EXIT_APY_THRESHOLD", "0.5"))   # testnet-calibrated; use 2-3 on mainnet
DEPOSIT_AMOUNT_USDT = 1.0         # USDT deployed per autonomous entry
SCAN_INTERVAL_SEC   = 30 * 60     # 30-minute scan cycle

_state: Dict[str, Any] = {
    "status":               "starting",
    "last_scan":            None,
    "scan_count":           0,
    "next_scan_in_sec":     SCAN_INTERVAL_SEC,
    "latest_opportunities": [],
    "high_apy_alerts":      [],
    "active_position":      None,
    "last_action":          None,
    "current_onchain_apy":  None,
}


async def _autonomous_scanner() -> None:
    """
    Background task: autonomously scan DeFi yields every SCAN_INTERVAL_SEC.
    No human input required.

    Decision logic each cycle:
      - If active position exists and on-chain APY < EXIT_APY_THRESHOLD  → AUTO-WITHDRAW
      - If no active position and a high-APY pool is found               → AUTO-DEPOSIT
    Full agent reasoning is persisted in positions.json for every action.
    """
    # Brief initial delay so the server starts before first scan
    await asyncio.sleep(10)

    while True:
        try:
            _state["status"] = "scanning"
            now = datetime.now(timezone.utc).isoformat()

            # ── Step 1: Fetch live DeFiLlama yield data ────────────────────────────────
            result         = execute_tool("find best DeFi yield opportunity")
            opportunities  = result.get("low_risk_protocols", [])
            high_apy_pools = [p for p in opportunities if p.get("apy", 0) > HIGH_APY_THRESHOLD]

            _state["last_scan"]             = now
            _state["scan_count"]           += 1
            _state["latest_opportunities"]  = opportunities[:6]

            # ── Step 2: Read on-chain Aave V3 APY directly from Sepolia ─────────────
            reserve     = get_reserve_info()
            onchain_apy = reserve.get("apy", 0.0)
            _state["current_onchain_apy"] = onchain_apy

            # ── Step 3: Autonomous capital management ─────────────────────────────
            active = get_active_position()

            if active:
                # Refresh live APY in the position record
                update_active({"current_apy": onchain_apy})

                # AUTO-WITHDRAW: on-chain APY dropped below safety threshold
                if onchain_apy < EXIT_APY_THRESHOLD:
                    _state["status"] = "withdrawing"
                    reason = (
                        f"[AUTO-EXIT] On-chain Aave USDT APY fell to {onchain_apy:.4f}% "
                        f"(below exit threshold {EXIT_APY_THRESHOLD}%). "
                        "Agent withdrawing full position to protect capital."
                    )
                    withdraw_result = await asyncio.to_thread(withdraw_from_aave)
                    close_position(
                        withdraw_tx=withdraw_result["withdraw_tx"],
                        exit_reason=reason,
                    )
                    _state["last_action"] = {
                        "action":    "withdraw",
                        "timestamp": now,
                        "reason":    reason,
                        "tx":        withdraw_result["withdraw_tx"],
                    }
                    _state["high_apy_alerts"] = (_state["high_apy_alerts"] + [{
                        "timestamp": now,
                        "type":      "AUTO-WITHDRAW",
                        "message":   reason,
                        "tx":        withdraw_result["withdraw_tx"],
                    }])[-10:]

            else:
                # AUTO-DEPOSIT: high-APY opportunity found, no current position open
                if high_apy_pools:
                    best      = high_apy_pools[0]
                    entry_apy = onchain_apy if onchain_apy > 0 else best.get("apy", 0.0)
                    _state["status"] = "depositing"
                    reason = (
                        f"[AUTO-ENTRY] Found {len(high_apy_pools)} low-risk pool(s) above "
                        f"{HIGH_APY_THRESHOLD}% APY. Best: {best.get('protocol')} "
                        f"on {best.get('network')} at {best.get('apy')}% APY | "
                        f"On-chain Aave rate: {onchain_apy:.4f}% | "
                        f"Deploying {DEPOSIT_AMOUNT_USDT} USDT to Aave V3 Sepolia."
                    )
                    deposit_result = await asyncio.to_thread(deposit_to_aave, DEPOSIT_AMOUNT_USDT)
                    open_position(
                        protocol="Aave V3",
                        network="Ethereum Sepolia",
                        amount_usdt=DEPOSIT_AMOUNT_USDT,
                        apy=entry_apy,
                        deposit_tx=deposit_result["deposit_tx"],
                        approve_tx=deposit_result["approve_tx"],
                        block=deposit_result["block"],
                        atoken_address=reserve.get("atoken_address"),
                        agent_reasoning=reason,
                    )
                    _state["last_action"] = {
                        "action":      "deposit",
                        "timestamp":   now,
                        "reason":      reason,
                        "amount_usdt": DEPOSIT_AMOUNT_USDT,
                        "tx":          deposit_result["deposit_tx"],
                    }
                    _state["high_apy_alerts"] = (_state["high_apy_alerts"] + [{
                        "timestamp":  now,
                        "type":       "AUTO-DEPOSIT",
                        "message":    reason,
                        "pools":      high_apy_pools,
                        "deposit_tx": deposit_result["deposit_tx"],
                    }])[-10:]

            _state["active_position"] = get_active_position()
            _state["status"]          = "idle"

        except Exception as exc:
            import traceback
            logger.error("[SCANNER] Unhandled error in autonomous loop:\n%s", traceback.format_exc())
            _state["status"] = f"error: {exc}"

        # Count down to next scan
        for remaining in range(SCAN_INTERVAL_SEC, 0, -5):
            _state["next_scan_in_sec"] = remaining
            await asyncio.sleep(5)


# ---------------------------------------------------------------------------
# App setup with lifespan (starts autonomous scanner on boot)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_autonomous_scanner())
    yield
    task.cancel()


app = FastAPI(
    title="PayMind AI",
    description="Autonomous AI Agent with WDK Wallet — Tether Hackathon",
    version="2.0.0",
    lifespan=lifespan,
)

# Allow any origin so the static frontend (opened as file://) can call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health", tags=["System"])
def health_check():
    """Simple liveness check — confirms the API is running."""
    return {
        "status":   "ok",
        "service":  "PayMind AI Agent",
        "version":  "2.0.0",
        "autonomous_scanner": _state["status"],
    }


@app.post("/run-agent", response_model=AgentResponse, tags=["Agent"])
def run_agent_endpoint(request: TaskRequest):
    """
    Execute the full autonomous agent loop for the given task.

    Accepts:  { "task": "<user task string>" }
    Returns:  AgentResponse with goal, plan, USDT payment, tool result, and analysis.
    """
    return run_agent(request.task)


@app.get("/autonomous/status", tags=["Autonomous"])
def autonomous_status():
    """
    Return current state of the background autonomous DeFi scanner.
    Runs every 30 minutes without any human input.
    """
    return {
        "scanner_status":       _state["status"],
        "last_scan_utc":        _state["last_scan"],
        "total_scans":          _state["scan_count"],
        "next_scan_in_seconds": _state["next_scan_in_sec"],
        "scan_interval_min":    SCAN_INTERVAL_SEC // 60,
        "high_apy_threshold":   HIGH_APY_THRESHOLD,
        "exit_apy_threshold":   EXIT_APY_THRESHOLD,
        "current_onchain_apy":  _state["current_onchain_apy"],
        "active_position":      _state["active_position"],
        "last_action":          _state["last_action"],
        "top_opportunities":    _state["latest_opportunities"],
        "high_apy_alerts":      _state["high_apy_alerts"],
    }


@app.post("/autonomous/trigger", tags=["Autonomous"])
async def autonomous_trigger():
    """
    Manually trigger an immediate autonomous DeFi scan (without waiting for
    the next scheduled interval). Useful for demos.
    """
    try:
        _state["status"]               = "scanning"
        result = execute_tool("find best DeFi yield opportunity")
        now    = datetime.now(timezone.utc).isoformat()

        opportunities  = result.get("low_risk_protocols", [])
        high_apy_pools = [p for p in opportunities if p.get("apy", 0) > HIGH_APY_THRESHOLD]

        _state["last_scan"]            = now
        _state["scan_count"]          += 1
        _state["latest_opportunities"] = opportunities[:6]
        _state["status"]               = "idle"
        _state["next_scan_in_sec"]     = SCAN_INTERVAL_SEC

        if high_apy_pools:
            alert = {
                "timestamp": now,
                "message":   f"{len(high_apy_pools)} pool(s) exceed {HIGH_APY_THRESHOLD}% APY",
                "pools":     high_apy_pools,
            }
            _state["high_apy_alerts"] = (_state["high_apy_alerts"] + [alert])[-10:]

        return {
            "triggered": True,
            "timestamp": now,
            "scan_count": _state["scan_count"],
            "opportunities_found": len(opportunities),
            "high_apy_alerts": len(high_apy_pools),
        }
    except Exception as exc:
        import traceback
        logger.error("[TRIGGER] Scan error:\n%s", traceback.format_exc())
        _state["status"] = f"error: {exc}"
        return {"triggered": False, "error": str(exc)}


@app.get("/wallet/info", tags=["DeFi"])
async def wallet_info():
    """
    Return the agent wallet address, USDT balance, aUSDT (deposited) balance,
    and ETH balance on Ethereum Sepolia. Useful to verify funding state.
    """
    import os
    from eth_account import Account as EthAccount
    from web3 import Web3

    rpc_url     = os.getenv("WEB3_RPC_URL", "")
    private_key = os.getenv("WALLET_PRIVATE_KEY", "")
    if not rpc_url or not private_key:
        return {"error": "WEB3_RPC_URL or WALLET_PRIVATE_KEY not set in .env"}

    try:
        w3      = Web3(Web3.HTTPProvider(rpc_url))
        account = EthAccount.from_key(private_key)
        address = account.address

        usdt_bal   = await asyncio.to_thread(get_usdt_balance,   address)
        atoken_bal = await asyncio.to_thread(get_atoken_balance, address)
        eth_bal    = w3.from_wei(w3.eth.get_balance(address), "ether")

        return {
            "wallet_address":  address,
            "network":         "Ethereum Sepolia",
            "eth_balance":     float(round(eth_bal, 6)),
            "usdt_balance":    usdt_bal,
            "ausdt_balance":   atoken_bal,
            "usdt_contract":   "0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0",
            "faucet_url":      "https://app.aave.com/faucet/",
            "note":            "Get testnet USDT from Aave Sepolia faucet if balance is 0",
        }
    except Exception as exc:
        return {"error": str(exc)}


@app.get("/positions", tags=["DeFi"])
def get_positions():
    """
    Return the agent's active DeFi position and full closed-position history.
    Sourced from positions.json — persists across server restarts.
    Each position includes agent_reasoning (entry) and exit_reason (exit).
    """
    all_pos = get_all_positions()
    active  = get_active_position()
    history = [p for p in all_pos if p.get("status") != "active"]
    return {
        "active_position": active,
        "history":         history,
        "stats":           get_stats(),
    }


@app.post("/defi/execute", tags=["DeFi"])
async def defi_execute(request: DefiExecuteRequest):
    """
    Manually trigger a real on-chain DeFi operation via Aave V3 Sepolia.

    Body: { "action": "deposit"|"withdraw", "amount": 1.0, "reason": "..." }
      - deposit:  ERC-20 approve + supply USDT to Aave V3; opens a tracked position.
      - withdraw: Withdraws full position from Aave V3; closes the tracked position.

    Both operations run in a thread pool so the async event loop is never blocked
    while waiting for on-chain transaction confirmations (up to ~180 s).
    """
    import functools
    action = (request.action or "").lower().strip()

    if action == "deposit":
        amount  = request.amount or DEPOSIT_AMOUNT_USDT
        # get_reserve_info is a quick RPC read — run in thread too for safety
        reserve = await asyncio.to_thread(get_reserve_info)
        try:
            deposit_result = await asyncio.to_thread(deposit_to_aave, amount)
        except Exception as exc:
            return {"error": f"Deposit failed on-chain: {exc}"}
        reason = request.reason or (
            f"Manual deposit of {amount} USDT via /defi/execute | "
            f"On-chain Aave APY: {reserve.get('apy', 0):.4f}%"
        )
        pos = open_position(
            protocol="Aave V3",
            network="Ethereum Sepolia",
            amount_usdt=amount,
            apy=reserve.get("apy", 0.0),
            deposit_tx=deposit_result["deposit_tx"],
            approve_tx=deposit_result["approve_tx"],
            block=deposit_result["block"],
            atoken_address=reserve.get("atoken_address"),
            agent_reasoning=reason,
        )
        _state["active_position"] = pos
        _state["last_action"] = {
            "action": "deposit",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "amount_usdt": amount,
            "tx": deposit_result["deposit_tx"],
        }
        return {"action": "deposit", "result": deposit_result, "position": pos}

    elif action == "withdraw":
        active = get_active_position()
        if not active:
            return {"error": "No active position to withdraw from."}
        try:
            withdraw_result = await asyncio.to_thread(withdraw_from_aave)
        except Exception as exc:
            return {"error": f"Withdraw failed on-chain: {exc}"}
        reason = request.reason or "Manual withdraw via /defi/execute endpoint."
        closed = close_position(
            withdraw_tx=withdraw_result["withdraw_tx"],
            exit_reason=reason,
        )
        _state["active_position"] = None
        _state["last_action"] = {
            "action": "withdraw",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "tx": withdraw_result["withdraw_tx"],
        }
        return {"action": "withdraw", "result": withdraw_result, "closed_position": closed}

    else:
        return {"error": f"Unknown action '{action}'. Use 'deposit' or 'withdraw'."}
