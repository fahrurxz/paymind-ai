"""
position_tracker.py — Persistent DeFi position state for PayMind AI.

Tracks the agent's on-chain DeFi positions in backend/data/positions.json.
State survives server restarts so the autonomous loop can resume correctly.

Schema (positions.json):
  {
    "active": { ...DeFiPosition fields... } | null,
    "history": [ ...closed positions... ],
    "stats": { "total_deposits": int, "total_yield_earned": float }
  }
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

POSITIONS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "positions.json")


def _load() -> Dict[str, Any]:
    try:
        os.makedirs(os.path.dirname(POSITIONS_FILE), exist_ok=True)
        with open(POSITIONS_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            "active":  None,
            "history": [],
            "stats":   {"total_deposits": 0, "total_yield_earned": 0.0},
        }


def _save(data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(POSITIONS_FILE), exist_ok=True)
    with open(POSITIONS_FILE, "w") as f:
        json.dump(data, f, indent=2)


# ── Read helpers ───────────────────────────────────────────────────────────────

def get_active_position() -> Optional[Dict[str, Any]]:
    """Return the currently open DeFi position, or None."""
    return _load().get("active")


def get_all_positions() -> List[Dict[str, Any]]:
    """Return active position (first) followed by closed history."""
    data    = _load()
    active  = data.get("active")
    history = data.get("history", [])
    return ([active] if active else []) + history


def get_stats() -> Dict[str, Any]:
    """Return aggregate stats: total_deposits, total_yield_earned."""
    return _load().get("stats", {"total_deposits": 0, "total_yield_earned": 0.0})


# ── Write helpers ──────────────────────────────────────────────────────────────

def open_position(
    protocol:        str,
    network:         str,
    amount_usdt:     float,
    apy:             float,
    deposit_tx:      str,
    approve_tx:      str,
    block:           int,
    atoken_address:  Optional[str] = None,
    agent_reasoning: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Record a new active DeFi position.
    Only one active position is supported at a time.
    agent_reasoning stores the full decision rationale (why the agent entered).
    """
    data      = _load()
    timestamp = datetime.now(timezone.utc).isoformat()
    position  = {
        "id":                f"pos_{block}",
        "protocol":          protocol,
        "network":           network,
        "amount_usdt":       amount_usdt,
        "apy_at_entry":      apy,
        "deposit_tx":        deposit_tx,
        "approve_tx":        approve_tx,
        "deposit_block":     block,
        "deposit_timestamp": timestamp,
        "atoken_address":    atoken_address,
        "status":            "active",
        "agent_reasoning":   agent_reasoning,
    }
    data["active"] = position
    data.setdefault("stats", {})
    data["stats"]["total_deposits"] = data["stats"].get("total_deposits", 0) + 1
    _save(data)
    return position


def close_position(withdraw_tx: str, amount_withdrawn: Optional[float] = None, exit_reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Mark the active position as closed.
    Estimates yield earned based on time held and entry APY.
    Moves it to history (keeps last 20 entries).
    """
    data   = _load()
    active = data.get("active")
    if not active:
        return None

    now          = datetime.now(timezone.utc)
    deposit_time = datetime.fromisoformat(active["deposit_timestamp"])
    hold_hours   = (now - deposit_time).total_seconds() / 3600
    est_yield    = round(active["amount_usdt"] * active["apy_at_entry"] / 100 / 8760 * hold_hours, 6)

    active.update({
        "status":               "closed",
        "withdraw_tx":          withdraw_tx,
        "amount_withdrawn":     amount_withdrawn or active["amount_usdt"],
        "close_timestamp":      now.isoformat(),
        "hold_hours":           round(hold_hours, 2),
        "estimated_yield_usdt": est_yield,
        "exit_reason":          exit_reason,
    })

    data["history"] = ([active] + data.get("history", []))[:20]
    data["active"]  = None
    data.setdefault("stats", {})
    data["stats"]["total_yield_earned"] = round(
        data["stats"].get("total_yield_earned", 0.0) + est_yield, 6
    )
    _save(data)
    return active


def update_active(fields: Dict[str, Any]) -> None:
    """Merge `fields` into the active position (e.g. to update current_apy)."""
    data = _load()
    if data.get("active"):
        data["active"].update(fields)
        _save(data)
