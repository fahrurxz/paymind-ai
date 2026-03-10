"""
defi_executor.py — Real on-chain DeFi execution engine for PayMind AI.

Executes actual DeFi operations on Ethereum Sepolia via web3.py:
  - deposit_to_aave()    : approve + supply USDT to Aave V3 Pool
  - withdraw_from_aave() : withdraw all USDT from Aave V3 Pool
  - get_reserve_info()   : fetch current on-chain APY and aToken address
  - get_usdt_balance()   : USDT wallet balance
  - get_atoken_balance() : deposited balance (aToken = aUSDT receipt)

Aave V3 Sepolia addresses:
  Pool  : 0x6Ae43d3271ff6888e7Fc43Fd7321a503ff738951
  USDT  : 0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0  (Aave testnet USDT)
  aUSDT : 0xAF0F6e8b0Dc5c913bbF4d14c22B4E78Dd14310B6  (aToken receipt)
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# ── Sepolia contract addresses ─────────────────────────────────────────────────
AAVE_V3_POOL  = "0x6Ae43d3271ff6888e7Fc43Fd7321a503ff738951"
USDT_CONTRACT = "0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0"
ATOKEN_ADDR   = "0xAF0F6e8b0Dc5c913bbF4d14c22B4E78Dd14310B6"  # aUSDT Sepolia
USDT_DECIMALS = 6
RAY           = 10 ** 27  # Aave ray unit

# ── Minimal ABIs ───────────────────────────────────────────────────────────────
ERC20_ABI = [
    {
        "name": "approve", "type": "function", "stateMutability": "nonpayable",
        "inputs":  [{"name": "spender", "type": "address"}, {"name": "amount", "type": "uint256"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "name": "balanceOf", "type": "function", "stateMutability": "view",
        "inputs":  [{"name": "account", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
]

AAVE_POOL_ABI = [
    {
        "name": "supply", "type": "function", "stateMutability": "nonpayable",
        "inputs": [
            {"name": "asset",        "type": "address"},
            {"name": "amount",       "type": "uint256"},
            {"name": "onBehalfOf",   "type": "address"},
            {"name": "referralCode", "type": "uint16"},
        ],
        "outputs": [],
    },
    {
        "name": "withdraw", "type": "function", "stateMutability": "nonpayable",
        "inputs": [
            {"name": "asset",  "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "to",     "type": "address"},
        ],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "name": "getReserveData", "type": "function", "stateMutability": "view",
        "inputs":  [{"name": "asset", "type": "address"}],
        "outputs": [{"name": "", "type": "tuple", "components": [
            {"name": "configuration",               "type": "tuple",    "components": [{"name": "data", "type": "uint256"}]},
            {"name": "liquidityIndex",              "type": "uint128"},
            {"name": "currentLiquidityRate",        "type": "uint128"},
            {"name": "variableBorrowIndex",         "type": "uint128"},
            {"name": "currentVariableBorrowRate",   "type": "uint128"},
            {"name": "currentStableBorrowRate",     "type": "uint128"},
            {"name": "lastUpdateTimestamp",         "type": "uint40"},
            {"name": "id",                          "type": "uint16"},
            {"name": "aTokenAddress",               "type": "address"},
            {"name": "stableDebtTokenAddress",      "type": "address"},
            {"name": "variableDebtTokenAddress",    "type": "address"},
            {"name": "interestRateStrategyAddress", "type": "address"},
            {"name": "accruedToTreasury",           "type": "uint128"},
            {"name": "unbacked",                    "type": "uint128"},
            {"name": "isolationModeTotalDebt",      "type": "uint128"},
        ]}],
    },
]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _w3():
    from web3 import Web3
    return Web3(Web3.HTTPProvider(os.getenv("WEB3_RPC_URL", "")))


def _account():
    from eth_account import Account
    return Account.from_key(os.getenv("WALLET_PRIVATE_KEY", ""))


def _gas_price(w3, extra_gwei: float = 1.5):
    """Return current gas price with a small bump to avoid stuck TXs."""
    from web3 import Web3
    base = w3.eth.gas_price
    bump = int(base * extra_gwei) if extra_gwei > 1 else int(Web3.to_wei(extra_gwei, "gwei"))
    return base + bump


# ── Public read functions ──────────────────────────────────────────────────────

def get_reserve_info() -> Dict[str, Any]:
    """
    Fetch Aave V3 USDT reserve data directly from the Sepolia smart contract.
    Returns: protocol, apy (%), atoken_address, source, timestamp.
    """
    try:
        w3   = _w3()
        pool = w3.eth.contract(address=w3.to_checksum_address(AAVE_V3_POOL), abi=AAVE_POOL_ABI)
        data = pool.functions.getReserveData(w3.to_checksum_address(USDT_CONTRACT)).call()
        rate_ray = data[2]   # currentLiquidityRate (index 2)
        atoken   = data[8]   # aTokenAddress (index 8)
        apy      = round(rate_ray / RAY * 100, 4)
        return {
            "protocol":       "Aave V3",
            "network":        "Ethereum Sepolia",
            "apy":            apy,
            "atoken_address": atoken,
            "source":         "on-chain Aave V3 getReserveData()",
            "timestamp":      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as err:
        return {
            "protocol":       "Aave V3",
            "network":        "Ethereum Sepolia",
            "apy":            2.0,
            "atoken_address": ATOKEN_ADDR,
            "source":         f"fallback (on-chain read failed: {err})",
            "timestamp":      datetime.now(timezone.utc).isoformat(),
        }


def get_usdt_balance(address: str) -> float:
    """Return USDT token balance of `address` (in USDT units)."""
    try:
        w3   = _w3()
        usdt = w3.eth.contract(address=w3.to_checksum_address(USDT_CONTRACT), abi=ERC20_ABI)
        raw  = usdt.functions.balanceOf(w3.to_checksum_address(address)).call()
        return round(raw / 10 ** USDT_DECIMALS, 6)
    except Exception:
        return 0.0


def get_atoken_balance(wallet_address: str, atoken_address: Optional[str] = None) -> float:
    """
    Return aToken balance (= deposited USDT + accrued interest).
    aToken address defaults to the known Sepolia aUSDT address.
    """
    try:
        w3     = _w3()
        addr   = atoken_address or ATOKEN_ADDR
        atoken = w3.eth.contract(address=w3.to_checksum_address(addr), abi=ERC20_ABI)
        raw    = atoken.functions.balanceOf(w3.to_checksum_address(wallet_address)).call()
        return round(raw / 10 ** USDT_DECIMALS, 6)
    except Exception:
        return 0.0


# ── Public write functions ─────────────────────────────────────────────────────

def deposit_to_aave(amount_usdt: float) -> Dict[str, Any]:
    """
    Execute a 2-step on-chain DeFi deposit:
      1. approve(pool, amount)  — give Aave permission to pull USDT
      2. supply(usdt, amount, wallet, 0) — deposit into Aave V3 Pool

    Returns: approve_tx, deposit_tx, amount, status, block, gas_used, timestamp.
    Raises on any on-chain failure.
    """
    w3      = _w3()
    account = _account()
    amount_micro = int(amount_usdt * 10 ** USDT_DECIMALS)

    # ── Pre-flight: check USDT balance ────────────────────────────────────────
    balance = get_usdt_balance(account.address)
    if balance < amount_usdt:
        raise ValueError(
            f"Insufficient USDT balance: wallet has {balance:.6f} USDT, "
            f"need {amount_usdt} USDT. "
            f"Get testnet USDT from the Aave Sepolia faucet: "
            f"https://app.aave.com/faucet/ (switch network to Sepolia)."
        )

    usdt_c  = w3.eth.contract(address=w3.to_checksum_address(USDT_CONTRACT), abi=ERC20_ABI)
    pool_c  = w3.eth.contract(address=w3.to_checksum_address(AAVE_V3_POOL),  abi=AAVE_POOL_ABI)

    logger.info("[AAVE] Depositing %.6f USDT from %s", amount_usdt, account.address)

    # ── Step 1: Approve ────────────────────────────────────────────────────────
    nonce  = w3.eth.get_transaction_count(account.address, "pending")
    app_tx = usdt_c.functions.approve(
        w3.to_checksum_address(AAVE_V3_POOL), amount_micro
    ).build_transaction({
        "from": account.address, "nonce": nonce,
        "gas": 70_000, "gasPrice": _gas_price(w3), "chainId": w3.eth.chain_id,
    })
    signed       = account.sign_transaction(app_tx)
    approve_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    w3.eth.wait_for_transaction_receipt(approve_hash, timeout=60)
    logger.info("[AAVE] approve TX confirmed: %s", w3.to_hex(approve_hash))

    # ── Step 2: Supply ─────────────────────────────────────────────────────────
    # Use nonce + 1 to avoid stale nonce from node — do not re-query
    nonce   = nonce + 1
    sup_tx  = pool_c.functions.supply(
        w3.to_checksum_address(USDT_CONTRACT), amount_micro, account.address, 0
    ).build_transaction({
        "from": account.address, "nonce": nonce,
        "gas": 320_000, "gasPrice": _gas_price(w3), "chainId": w3.eth.chain_id,
    })
    signed       = account.sign_transaction(sup_tx)
    supply_hash  = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt      = w3.eth.wait_for_transaction_receipt(supply_hash, timeout=120)

    if receipt.status != 1:
        logger.error("[AAVE] supply TX reverted: %s", w3.to_hex(supply_hash))
        raise RuntimeError(f"Aave supply TX reverted: {w3.to_hex(supply_hash)}")

    logger.info(
        "[AAVE] deposit confirmed: block=%s gas=%s tx=%s",
        receipt.blockNumber, receipt.gasUsed, w3.to_hex(supply_hash),
    )

    return {
        "approve_tx":  w3.to_hex(approve_hash),
        "deposit_tx":  w3.to_hex(supply_hash),
        "amount_usdt": amount_usdt,
        "wallet":      account.address,
        "protocol":    "Aave V3",
        "network":     f"Ethereum Sepolia (chain {w3.eth.chain_id})",
        "status":      "confirmed",
        "block":       receipt.blockNumber,
        "gas_used":    receipt.gasUsed,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
    }


def withdraw_from_aave(amount_usdt: Optional[float] = None) -> Dict[str, Any]:
    """
    Withdraw USDT from Aave V3.
    If amount_usdt is None, withdraws the full position (uint256.max).

    Returns: withdraw_tx, amount_usdt, status, block, gas_used, timestamp.
    Raises on any on-chain failure.
    """
    w3      = _w3()
    account = _account()

    # uint256 max = withdraw all
    amount_micro = (
        int(amount_usdt * 10 ** USDT_DECIMALS)
        if amount_usdt is not None
        else 2**256 - 1
    )

    pool_c = w3.eth.contract(address=w3.to_checksum_address(AAVE_V3_POOL), abi=AAVE_POOL_ABI)
    logger.info("[AAVE] Withdrawing %s USDT from Aave V3 (account: %s)", amount_usdt or 'ALL', account.address)
    nonce  = w3.eth.get_transaction_count(account.address)
    wtx    = pool_c.functions.withdraw(
        w3.to_checksum_address(USDT_CONTRACT), amount_micro, account.address
    ).build_transaction({
        "from": account.address, "nonce": nonce,
        "gas": 320_000, "gasPrice": _gas_price(w3), "chainId": w3.eth.chain_id,
    })
    signed       = account.sign_transaction(wtx)
    withdraw_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt       = w3.eth.wait_for_transaction_receipt(withdraw_hash, timeout=120)

    if receipt.status != 1:
        logger.error("[AAVE] withdraw TX reverted: %s", w3.to_hex(withdraw_hash))
        raise RuntimeError(f"Aave withdraw TX reverted: {w3.to_hex(withdraw_hash)}")

    logger.info(
        "[AAVE] withdraw confirmed: block=%s gas=%s tx=%s",
        receipt.blockNumber, receipt.gasUsed, w3.to_hex(withdraw_hash),
    )

    return {
        "withdraw_tx": w3.to_hex(withdraw_hash),
        "amount_usdt": amount_usdt or "all",
        "wallet":      account.address,
        "protocol":    "Aave V3",
        "network":     f"Ethereum Sepolia (chain {w3.eth.chain_id})",
        "status":      "confirmed",
        "block":       receipt.blockNumber,
        "gas_used":    receipt.gasUsed,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
    }
