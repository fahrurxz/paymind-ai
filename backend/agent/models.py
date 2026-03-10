"""
models.py — Pydantic data models for PayMind AI agent.
Defines the request and response schemas used by the FastAPI endpoints.
"""

from pydantic import BaseModel
from typing import List, Optional, Any


class TaskRequest(BaseModel):
    """Incoming request: the user's natural language task."""
    task: str


class WalletTransaction(BaseModel):
    """Represents a wallet transaction — WDK, web3 broadcast, or signed simulation."""
    transaction_id: str
    amount: float
    currency: str
    status: str
    timestamp: str
    # Extended fields (present when WDK or web3 is active)
    from_address: Optional[str] = None
    to_address:   Optional[str] = None
    network:      Optional[str] = None
    block_number:    Optional[int] = None
    gas_used:        Optional[int] = None
    powered_by:      Optional[str] = None  # "Tether WDK" when using WDK service
    token_contract:  Optional[str] = None  # ERC-20 contract address (e.g. USDT on Sepolia)


class AgentResponse(BaseModel):
    """Full structured response returned after the agent completes its loop."""
    task: str
    goal: str
    plan: List[str]
    need_payment: bool
    payment_reason: str
    tool_cost: float
    payment_approved: bool
    wallet_transaction: Optional[WalletTransaction] = None
    tool_result: Any
    final_analysis: str
    logs: List[str]


class DefiExecuteRequest(BaseModel):
    """Request body for POST /defi/execute — manual DeFi deposit or withdraw."""
    action: str                    # "deposit" or "withdraw"
    amount: Optional[float] = None # USDT amount (deposit only; defaults to DEPOSIT_AMOUNT_USDT)
    reason: Optional[str]  = None  # optional override for agent_reasoning / exit_reason
