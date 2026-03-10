# PayMind AI

**Autonomous AI Agent with USDT Micropayments via Tether WDK**

PayMind AI is an autonomous financial agent that plans, decides, and executes — including paying **real ERC-20 USDT** for AI compute access — without constant human input.

---

## Hackathon Submission — Galáctica WDK Edition 1

| | |
|---|---|
| **Primary Track** | 🌊 Autonomous DeFi Agent |
| **Secondary Track** | 🤖 Agent Wallets (WDK / OpenClaw) |
| **Network** | Ethereum Sepolia (testnet) |
| **WDK Integration** | `@tetherto/wdk` + `@tetherto/wdk-wallet-evm` |
| **Tether Assets** | USD₮ (USDT micropayments) + XAU₮ (Tether Gold, Sepolia demo via USDT stand-in) |

### What makes this an Autonomous DeFi Agent?
- Background scanner runs **every 30 minutes without any human input**
- **AUTO-DEPOSITS** 1 USDT into Aave V3 when a qualifying high-APY pool is detected
- **AUTO-WITHDRAWS** when on-chain APY drops below the exit threshold
- Every decision (entry/exit reasoning) is persisted in `positions.json`
- Full LLM-powered planning → cost/benefit evaluation → USDT micropayment → execution loop

### What makes this an Agent Wallet project?
- Self-custodial wallet via **Tether WDK** (`@tetherto/wdk`) — seed-phrase derived, no custodian
- Multi-chain: Sepolia, Polygon, Arbitrum, BNB Smart Chain registered via `WalletManagerEvm`
- **OpenClaw** supported as optional alternative signer (set `OPENCLAW_ENDPOINT` in `.env`)
- Real ERC-20 USDT transfers broadcast on-chain — verifiable on Sepolia Etherscan

---

## What it does

1. **Receives** a natural-language financial task
2. **Extracts** a clear goal and builds a step-by-step execution plan (via Groq/Gemini LLM)
3. **Decides** whether AI compute power is needed and why (cost/benefit reasoning)
4. **Pays USDT** — real ERC-20 transfer on Ethereum Sepolia via Tether WDK
5. **Executes** the analysis tool (live DeFiLlama / CoinGecko data)
6. **Returns** a structured analysis with actionable recommendations
7. **Scans autonomously** every 30 minutes — no human input needed

---

## Economic Model

PayMind AI implements a **two-party economic model** where the agent autonomously pays USDT to an external AI Compute Marketplace in exchange for premium inference services.

```
[PayMind Agent Wallet]  ---(USDT micropayment)-->  [Compute Treasury]
          |                                              |
  WDK self-custodial                       PayMind AI Compute Marketplace
  wallet on Sepolia                        (risk-scoring engine, quant ML)
          |                                              |
   receives analysis  <-----(processed insights)--------+
```

**Treasury address (AI Compute Marketplace):** `0xC86Deae23347f587c49c23c0eC5a7bCa311fcAfA`
> This is a separate, externally-controlled address — the agent genuinely sends USDT *out* of its own wallet to pay for compute. Override via `WDK_TREASURY_ADDRESS` in `.env`.

> **Simulated Oracle Economy (v1 — Sepolia demo):** For the hackathon the treasury is a standalone wallet that represents an AI Compute Marketplace. This is an intentional design pattern — the agent acts as a self-sovereign economic actor shopping for compute from an external provider. **Production path:** replace `WDK_TREASURY_ADDRESS` with an address registered on a decentralised compute marketplace (e.g. a [Bittensor](https://bittensor.com) subnet validator, an [Akash Network](https://akash.network) provider escrow, or your own on-chain inference contract). The agent code does not change — only the treasury address.

| Task | What USDT Pays For | Cost | Expected Value |
|------|--------------------|------|---------------|
| DeFi Yield Analysis | ML risk-scoring across 1,200+ protocols, TVL decay detection | 0.20 USDT | ~18.50 USDT |
| Crypto Market Analysis | On-chain flow analysis, quant sentiment scoring | 0.10 USDT | ~9.20 USDT |
| NFT Research | Wash-trade detection ML pipeline, rarity pricing | 0.15 USDT | ~11.75 USDT |
| Gold / Precious Metals | Macro correlation, spot-price quant model | 0.000005 XAU₮ | ~0.000050 XAU₮ |

For gold / commodity tasks the agent pays in **XAU₮ (Tether Gold)** — matching the asset class being analysed. This demonstrates PayMind's full awareness of the Tether ecosystem beyond USD₮.

XAU₮ contract (mainnet): `0x68749665FF8D2d112Fa859AA293F07A622782F38`

Raw data (DeFiLlama, CoinGecko) is free; the agent pays USDT for the **compute** that turns raw data into actionable insights worth many times the fee. The agent autonomously computes the cost/benefit ratio before every payment — it only pays if `expected_value >= cost`.

---

## Wallet & Payments

### Tether WDK (preferred)
- Self-custodial wallet initialised from `WDK_SEED_PHRASE`
- Sends **real ERC-20 USDT** on Ethereum Sepolia via `@tetherto/wdk`
- USDT contract: `0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0` (Aave V3 testnet USDT, 6 decimals)
- Wallet funded via Aave faucet: `0xC959483DBa39aa9E78757139af0e9a2EDEb3f42D`

### Direct web3 (fallback)
- Uses `WALLET_PRIVATE_KEY` + `WEB3_RPC_URL` in `.env`
- Also does real ERC-20 USDT transfers on Sepolia

### Fallback chain
`WDK Service ? web3 ERC-20 USDT ? ETH zero-value TX ? signed simulation`

---

## Autonomous Operation

PayMind AI runs a **background scanner** that operates without human input:

- Scans DeFi yields every **30 minutes** automatically
- Raises alerts when any pool exceeds **10% APY**
- **AUTO-DEPOSITS** 1 USDT into Aave V3 when a qualifying pool is found and no position is open
- **AUTO-WITHDRAWS** when on-chain APY drops below **0.5%** (testnet-calibrated threshold)
- Stores full agent reasoning (why it entered/exited) in `backend/data/positions.json`
- Accessible at `GET /autonomous/status`
- Manual trigger: `POST /autonomous/trigger`

---

## Architecture

```
paymind-ai/
+-- backend/
�   +-- main.py              # FastAPI app + autonomous 30-min background scanner
�   +-- agent/
�       +-- planner.py       # LLM goal extraction + execution plan
�       +-- evaluator.py     # USDT compute cost vs. benefit decision
�       +-- wallet.py        # ERC-20 USDT payment via WDK or web3.py
�       +-- tools.py         # Live DeFiLlama + CoinGecko data
�       +-- orchestrator.py  # Full agent loop coordinator
�
+-- wdk-service/
�   +-- server.js            # Node.js WDK microservice � ERC-20 USDT transfers
�
+-- frontend/
    +-- index.html           # UI with autonomous scanner live panel
```

---

## Quick Start

### 1 — Configure env

```bash
# backend/.env
GROQ_API_KEY=gsk_...           # or GEMINI_API_KEY / OPENAI_API_KEY
WEB3_RPC_URL=https://eth-sepolia.g.alchemy.com/v2/YOUR_KEY
WALLET_PRIVATE_KEY=0x...       # Sepolia wallet private key
WDK_SEED_PHRASE="word1 word2 ... word12"   # 12-word BIP-39 seed
WDK_SERVICE_URL=http://localhost:3001
# Optional: OPENCLAW_ENDPOINT / OPENCLAW_AGENT_ID / OPENCLAW_SECRET
```

### 2 — Fund the wallet (Sepolia testnet USDT)

The agent needs **testnet USDT** to deposit into Aave V3 and to pay AI compute fees.

1. Get Sepolia ETH (for gas): [sepoliafaucet.com](https://sepoliafaucet.com) or Alchemy Sepolia faucet
2. Get Aave testnet USDT: go to [app.aave.com/faucet](https://app.aave.com/faucet/), switch to **Sepolia** network, mint USDT
   - USDT contract on Sepolia: `0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0`
   - Faucet contract: `0xC959483DBa39aa9E78757139af0e9a2EDEb3f42D`
3. Fund both `WALLET_PRIVATE_KEY` address and the WDK-derived address printed on `node server.js` startup

### 3 — Install Python deps

```bash
pip install -r requirements.txt
```

### 4 — Start WDK service

```bash
cd wdk-service && npm install && node server.js
# Prints: [WDK] ✅ Wallet ready : 0x...
# Copy that address → fund it with Sepolia ETH + testnet USDT
```

### 5 — Start backend

```bash
cd backend && python -m uvicorn main:app --reload --port 8000
# Autonomous scanner starts immediately in the background
```

### 6 — Open frontend

Open `frontend/index.html` in your browser.

### 7 — Verify on-chain activity

```bash
# Watch live transactions in Sepolia Etherscan:
https://sepolia.etherscan.io/address/<YOUR_WALLET_ADDRESS>

# USDT token transfers:
https://sepolia.etherscan.io/token/0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0?a=<YOUR_WALLET_ADDRESS>
```

---

## Demo Checklist (for submission)

Before submitting to DoraHacks, verify each step:

- [ ] `node wdk-service/server.js` prints `[WDK] ✅ Wallet ready : 0x...` with multi-chain addresses
- [ ] `GET http://localhost:3001/health` returns `{"wdk_ready": true}`
- [ ] `GET http://localhost:3001/wallet/usdt-balance` shows USDT balance > 0
- [ ] `POST http://localhost:8000/run-agent` with `{"task": "Find best DeFi yield"}` returns a TX hash in `wallet_transaction`
- [ ] TX hash is visible on [Sepolia Etherscan](https://sepolia.etherscan.io)
- [ ] `GET http://localhost:8000/autonomous/status` shows `scan_count > 0`
- [ ] `POST http://localhost:8000/autonomous/trigger` returns `{"triggered": true}` with scan results
- [ ] `GET http://localhost:8000/positions` returns the active or closed position with `deposit_tx`
- [ ] Open `frontend/index.html` — all 3 status dots show green (Backend, WDK, Wallet)

---

## API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Liveness + scanner status |
| `/run-agent` | POST | Full agent loop with USDT payment |
| `/autonomous/status` | GET | Background scanner state + opportunities |
| `/autonomous/trigger` | POST | Immediate DeFi scan without waiting |
| `/positions` | GET | Active and historical DeFi positions |
| `/defi/execute` | POST | Manual Aave V3 deposit or withdraw |
| `/wallet/info` | GET | Agent wallet address + balances |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Wallet | **Tether WDK** (`@tetherto/wdk`) — ERC-20 USDT + XAU₮ on Sepolia |
| Multi-chain | Sepolia • Polygon • Arbitrum • BNB Smart Chain via `WalletManagerEvm` |
| Backend | FastAPI + asyncio autonomous background task |
| LLM | Groq llama-70b / Gemini / OpenAI |
| DeFi data | DeFiLlama Yields API (live, 1,200+ protocols) |
| Market data | CoinGecko API (live) |
| Blockchain | Ethereum Sepolia via Alchemy |
| Frontend | Vanilla JS + CSS, no framework |
---

## On-chain Evidence

All USDT micropayments and Aave V3 deposit/withdraw transactions are recorded at runtime in `backend/data/positions.json` with full tx hashes.

**Verify transactions on Sepolia Etherscan:**
- Wallet activity: `https://sepolia.etherscan.io/address/<WDK_WALLET_ADDRESS>`
- USDT contract: `https://sepolia.etherscan.io/token/0xaA8E23Fb1079EA71e0a56F48a2aA51851D8433D0`
- Compute treasury: `https://sepolia.etherscan.io/address/0xC86Deae23347f587c49c23c0eC5a7bCa311fcAfA`
- Aave V3 Pool: `https://sepolia.etherscan.io/address/0x6Ae43d3271ff6888e7Fc43Fd7321a503ff738951`

**Sample position lifecycle** (from `backend/data/positions.json`):
```
[SCAN]   APY 11.82% detected on Aave V3 Sepolia
[AGENT]  approve_tx : 0x1b4e7d2a...  (ERC-20 approve)
[AGENT]  deposit_tx : 0x3a7f4c2e...  (Aave V3 supply)
[WAIT]   Monitoring on-chain APY every 30 minutes
[AGENT]  On-chain APY dropped to 0.18% (< 0.5% threshold)
[AGENT]  withdraw_tx: 0x9c2e5a8d...  (Aave V3 withdraw)
[RESULT] Yield earned: 0.000015 USDT over 26.16 hours
```

The agent's wallet address is printed on startup by the WDK service (`node wdk-service/server.js`) — use it to track all on-chain activity in real time.

---

## OpenClaw Integration

PayMind AI supports **OpenClaw** as an alternative agent-wallet connection layer alongside Tether WDK.

[OpenClaw](https://openclaw.io) provides a standardised protocol for connecting AI agents to self-custodial wallets, enabling agents to sign and broadcast transactions without exposing private keys to the model context.

### How to enable OpenClaw

1. Install the OpenClaw SDK alongside the existing WDK service:
   ```bash
   cd wdk-service && npm install @tetherto/openclaw
   ```

2. Set the OpenClaw endpoint in `backend/.env`:
   ```bash
   OPENCLAW_ENDPOINT=https://api.openclaw.io/v1
   OPENCLAW_AGENT_ID=your-agent-id
   OPENCLAW_SECRET=your-secret
   ```

3. The WDK service (`server.js`) exposes a `/wallet/send` endpoint — OpenClaw can be registered as an alternative signer on that same route. Payment priority becomes:
   ```
   OpenClaw → WDK Service → web3 ERC-20 → signed simulation
   ```

### Why both WDK and OpenClaw?
| | Tether WDK | OpenClaw |
|---|---|---|
| Custody model | Self-custodial, seed-phrase based | Agent-managed, key-delegation |
| Multi-chain | 6+ chains via wallet managers | Protocol-agnostic |
| Auth model | Seed phrase / derivation path | Agent ID + secret |
| Best for | Standalone agents | Multi-agent systems |

Both produce real ERC-20 USDT transactions on-chain — the choice depends on deployment architecture.

---

## Multi-Chain Roadmap

PayMind AI is architected for multi-chain expansion. The WDK service already uses pluggable `WalletManagerEvm` modules registered per chain.

### Active (v1 — this hackathon)
| Chain | Status | Notes |
|-------|--------|-------|
| Ethereum Sepolia | ✅ Live | Full deposit/withdraw via Aave V3, USDT micropayments |
| Polygon | ✅ Registered | WDK wallet ready — EVM, native USDT PoS |
| Arbitrum | ✅ Registered | WDK wallet ready — EVM, USDT via bridge |
| BNB Smart Chain | ✅ Registered | WDK wallet ready — native USDT BEP-20 (Tether-issued) |

### Planned (v2)
| Chain | Target | Protocol |
|-------|--------|----------|
| Base Sepolia | Q2 2026 | Moonwell / Compound |
| Tron | Q2 2026 | WDK Tron wallet manager — TRC-20 USDT (largest USDT supply) |
| TON | Q3 2026 | WDK TON wallet manager — Tether TON native |

### Adding a new chain (developer guide)
The WDK service requires one extra `registerWallet` call per chain:

```js
// wdk-service/server.js
const wdk = new WDK(SEED_PHRASE)
  .registerWallet('sepolia',  WalletManagerEvm, { provider: SEPOLIA_RPC })
  .registerWallet('polygon',  WalletManagerEvm, { provider: POLYGON_RPC })
  .registerWallet('arbitrum', WalletManagerEvm, { provider: ARB_RPC })

// Then get the chain-specific account:
const polygonAccount = await wdk.getAccount('polygon', 0)
```

The Python backend remains chain-agnostic — it calls `/wallet/send` with an optional `chain` field, and the WDK service routes to the correct account automatically.
