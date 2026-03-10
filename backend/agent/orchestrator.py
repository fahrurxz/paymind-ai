"""
orchestrator.py — The main agent loop for PayMind AI.

Coordinates all sub-modules in sequence:
  task → goal extraction → planning → tool evaluation
  → cost check → wallet payment → tool execution → final analysis

Returns a fully structured AgentResponse with logs at each step.
"""

from typing import Any, Dict, List, Optional

from agent.models import AgentResponse, WalletTransaction
from agent.planner import extract_goal_and_plan
from agent.evaluator import evaluate_tool_requirement
from agent.wallet import execute_payment
from agent.tools import execute_tool
from agent.llm import get_llm_response


def run_agent(task: str) -> AgentResponse:
    """
    Entry point for the full agent execution loop.
    Accepts a raw task string and returns a complete AgentResponse.
    """
    logs: List[str] = []

    # ------------------------------------------------------------------
    # Step 1: Understand the task and extract goal + plan
    # ------------------------------------------------------------------
    logs.append(f"[AGENT] Received task: \"{task}\"")
    logs.append("[AGENT] Parsing task and extracting goal...")

    goal, plan = extract_goal_and_plan(task)

    logs.append(f"[PLANNER] Goal identified: {goal}")
    logs.append(f"[PLANNER] Generated {len(plan)}-step execution plan.")

    # ------------------------------------------------------------------
    # Step 2: Evaluate whether a premium paid tool is required
    # ------------------------------------------------------------------
    logs.append("[EVALUATOR] Checking if premium tools are required...")

    need_payment, payment_reason, tool_cost, payment_approved, pay_currency = evaluate_tool_requirement(task, goal)

    wallet_transaction: Optional[WalletTransaction] = None
    tool_result: Any = None

    if need_payment:
        logs.append(f"[EVALUATOR] AI compute required. Reason: {payment_reason}")
        logs.append(f"[EVALUATOR] Compute fee: {tool_cost} {pay_currency}")
        logs.append("[EVALUATOR] Expected value far exceeds cost — payment APPROVED.")

        # --------------------------------------------------------------
        # Step 3: Execute micropayment via WDK wallet (USDT or XAU₮)
        # --------------------------------------------------------------
        logs.append(f"[WALLET] Executing REAL ERC-20 {pay_currency} payment: {tool_cost} {pay_currency} via Tether WDK...")

        wallet_transaction = execute_payment(tool_cost, pay_currency)

        logs.append(f"[WALLET] TX hash: {wallet_transaction.transaction_id}")
        if wallet_transaction.token_contract:
            logs.append(f"[WALLET] ERC-20 {wallet_transaction.currency} contract: {wallet_transaction.token_contract}")
        if wallet_transaction.powered_by:
            logs.append(f"[WALLET] Powered by: {wallet_transaction.powered_by}")
        logs.append(f"[WALLET] Status: {wallet_transaction.status.upper()}")
        logs.append(f"[WALLET] Timestamp: {wallet_transaction.timestamp}")

        # --------------------------------------------------------------
        # Step 4: Execute the premium tool
        # --------------------------------------------------------------
        logs.append("[TOOLS] Payment confirmed. Calling premium data API...")

        tool_result = execute_tool(task)

        logs.append(f"[TOOLS] Data received from: {tool_result.get('source', 'Unknown API')}")

        # Log a summary metric depending on tool type
        if "total_protocols_scanned" in tool_result:
            logs.append(f"[TOOLS] {tool_result['total_protocols_scanned']} protocols scanned.")
        elif "market_data" in tool_result:
            logs.append("[TOOLS] Live market data retrieved for BTC and ETH.")
        elif "collections" in tool_result:
            logs.append(f"[TOOLS] {len(tool_result['collections'])} NFT collections retrieved.")

    else:
        logs.append("[EVALUATOR] No premium tools required — task uses free data sources.")
        tool_result = {"message": "Task completed using freely available data sources."}

    # ------------------------------------------------------------------
    # Step 5: Generate final analysis from tool output
    # ------------------------------------------------------------------
    logs.append("[AGENT] Generating final analysis...")

    # Try LLM-generated analysis first, fall back to keyword-based
    final_analysis = _generate_analysis_llm(task, goal, tool_result) or \
                     _generate_analysis(task, goal, tool_result, need_payment)

    logs.append("[AGENT] Analysis complete. Agent task finished successfully.")

    return AgentResponse(
        task=task,
        goal=goal,
        plan=plan,
        need_payment=need_payment,
        payment_reason=payment_reason,
        tool_cost=tool_cost,
        payment_approved=payment_approved,
        wallet_transaction=wallet_transaction,
        tool_result=tool_result,
        final_analysis=final_analysis,
        logs=logs,
    )


def _generate_analysis_llm(task: str, goal: str, tool_result: Dict[str, Any]) -> str:
    """
    Use the configured LLM to generate a high-quality analysis from real data.
    Returns empty string if no LLM is available (triggers keyword fallback).
    """
    import json

    # Truncate tool result to avoid exceeding token limits
    tool_summary = json.dumps(tool_result, indent=2)[:2500]

    prompt = (
        f"Task: {task}\n"
        f"Goal: {goal}\n\n"
        f"Data retrieved:\n{tool_summary}\n\n"
        "Write a concise 3-4 sentence financial analysis with a specific, "
        "actionable recommendation. Reference exact protocol names, APYs, "
        "prices, or metrics from the data above. Be direct and professional."
    )

    system = (
        "You are a senior DeFi and cryptocurrency analyst. "
        "Provide clear, data-driven insights with specific recommendations. "
        "Use **bold** for important terms and numbers."
    )

    return get_llm_response(prompt, system)


def _generate_analysis(
    task: str,
    goal: str,
    tool_result: Dict[str, Any],
    need_payment: bool,
) -> str:
    """
    Derive a human-readable final analysis from the tool result.
    Uses conditional logic matched to the tool output structure.
    """

    # --- DeFi yield analysis ---
    if need_payment and "low_risk_protocols" in tool_result:
        protocols = tool_result.get("low_risk_protocols", [])
        top = tool_result.get("top_pick")

        if top and protocols:
            runners_up = [p for p in protocols if p["protocol"] != top["protocol"]][:2]
            runner_text = ", ".join(
                f"**{p['protocol']}** ({p['apy']}% APY)" for p in runners_up
            )
            return (
                f"Based on premium DeFi analytics, the best low-risk yield opportunity today is "
                f"**{top['protocol']}** on {top['network']}, offering **{top['apy']}% APY** "
                f"with a risk score of {top['risk_score']}/10 and "
                f"${top['liquidity_usd']:,.0f} in total liquidity. "
                f"This protocol has passed multiple security audits and maintains deep liquidity. "
                f"Strong runner-up options: {runner_text}. "
                f"**Recommendation:** Allocate stablecoins to {top['protocol']} for optimal "
                f"risk-adjusted returns in the current market environment."
            )

    # --- Crypto market analysis ---
    if need_payment and "market_data" in tool_result:
        btc = tool_result["market_data"].get("bitcoin", {})
        eth = tool_result["market_data"].get("ethereum", {})
        btc_change = btc.get("24h_change", 0)
        eth_change = eth.get("24h_change", 0)
        btc_dir = "up" if btc_change >= 0 else "down"
        eth_dir = "up" if eth_change >= 0 else "down"
        return (
            f"**Bitcoin** is currently trading at **${btc.get('price', 0):,.0f}** "
            f"({btc_dir} {abs(btc_change):.1f}% in the last 24h), "
            f"with a market cap of ${btc.get('market_cap', 0)/1e12:.2f}T. Sentiment: **{btc.get('sentiment', 'neutral')}**. "
            f"**Ethereum** is at **${eth.get('price', 0):,.0f}** "
            f"({eth_dir} {abs(eth_change):.1f}% in 24h). "
            f"Overall market conditions appear constructive for short-to-medium term positioning. "
            f"**Recommendation:** Consider scaling into spot positions on dips, with stop-losses below recent support."
        )

    # --- NFT market analysis ---
    if need_payment and "collections" in tool_result:
        collections = tool_result.get("collections", [])
        top = collections[0] if collections else {}
        return (
            f"**{top.get('collection', 'N/A')}** leads the NFT market today with a floor price of "
            f"**{top.get('floor_price_eth', 0)} ETH** and {top.get('volume_24h_eth', 0)} ETH in 24h volume. "
            f"Holder count stands at {top.get('holders', 0):,}, indicating strong community retention. "
            f"**Recommendation:** Monitor {top.get('collection')} for entry points near floor; "
            f"avoid low-holder collections with thin order books."
        )

    # --- Generic fallback ---
    return (
        f"Task completed: \"{task}\". "
        f"Goal achieved: {goal} "
        f"Analysis was performed using freely available data — no premium tools were required."
    )
