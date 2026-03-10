/**
 * script.js — PayMind AI Frontend Logic
 *
 * Handles user input, calls the FastAPI backend, and renders
 * all agent output sections with an animated pipeline.
 */

const API_BASE = "http://localhost:8000";

// ── Helpers ───────────────────────────────────────────────────────────────────

function setTask(text) {
  document.getElementById("taskInput").value = text;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// ── Inline Error Banner ───────────────────────────────────────────────────────

function showError(message) {
  const banner = document.getElementById("error-banner");
  const msgEl  = document.getElementById("error-message");
  if (!banner || !msgEl) { console.error(message); return; }
  msgEl.textContent = message;
  banner.classList.remove("hidden");
  banner.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function dismissError() {
  const banner = document.getElementById("error-banner");
  if (banner) banner.classList.add("hidden");
}

// ── Backend & Wallet Status Bar ───────────────────────────────────────────────

function setStatus(dotId, labelId, state, text) {
  const dot   = document.getElementById(dotId);
  const label = document.getElementById(labelId);
  if (dot)   dot.className   = "status-dot " + state;
  if (label) label.textContent = text;
}

async function checkBackendStatus() {
  // Check backend health
  try {
    const resp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(4000) });
    if (!resp.ok) throw new Error(resp.status);
    const data = await resp.json();
    setStatus("backend-dot", "backend-label", "online",
      `Backend: online (scanner: ${data.autonomous_scanner || "idle"})`);
  } catch {
    setStatus("backend-dot", "backend-label", "offline",
      "Backend: offline — start with: uvicorn main:app --reload");
  }

  // Check WDK service health
  try {
    const resp = await fetch("http://localhost:3001/health", { signal: AbortSignal.timeout(3000) });
    if (!resp.ok) throw new Error(resp.status);
    const data = await resp.json();
    const chains = (data.registered_chains || []).join(", ") || "sepolia";
    setStatus("wdk-dot", "wdk-label", data.wdk_ready ? "online" : "offline",
      data.wdk_ready
        ? `WDK: ready (${chains})`
        : "WDK: initialising…");
  } catch {
    setStatus("wdk-dot", "wdk-label", "offline", "WDK: offline — start wdk-service");
  }

  // Fetch wallet address + balances
  try {
    const resp = await fetch(`${API_BASE}/wallet/info`, { signal: AbortSignal.timeout(5000) });
    if (!resp.ok) throw new Error(resp.status);
    const data = await resp.json();
    if (data.wallet_address) {
      const short = data.wallet_address.slice(0, 6) + "…" + data.wallet_address.slice(-4);
      const usdt  = data.usdt_balance !== undefined ? ` · ${data.usdt_balance} USDT` : "";
      setStatus("wallet-dot", "wallet-label", "online",
        `Wallet: ${short}${usdt}`);
    } else {
      setStatus("wallet-dot", "wallet-label", "offline", "Wallet: no keys in .env");
    }
  } catch {
    setStatus("wallet-dot", "wallet-label", "loading", "Wallet: checking…");
  }
}

// ── Run Agent ─────────────────────────────────────────────────────────────────────────────

async function runAgent() {
  const task = document.getElementById("taskInput").value.trim();
  if (!task) {
    showError("Please enter a task before running the agent.");
    return;
  }

  dismissError();
  const btn = document.getElementById("runBtn");
  btn.disabled = true;

  // Reset previous results
  document.getElementById("results").classList.add("hidden");
  document.getElementById("loading").classList.remove("hidden");
  resetPipeline();

  // Step-based loading messages
  const loadingSteps = [
    "Parsing task and extracting goal…",
    "Building execution plan…",
    "Evaluating cost/benefit…",
    "Executing USDT payment via WDK…",
    "Fetching live DeFi/market data…",
    "Generating final analysis…",
  ];
  let stepIdx = 0;
  document.getElementById("loading-msg").textContent = "Agent is running…";
  document.getElementById("loading-step").textContent = loadingSteps[0];
  const stepInterval = setInterval(() => {
    stepIdx = (stepIdx + 1) % loadingSteps.length;
    document.getElementById("loading-step").textContent = loadingSteps[stepIdx];
  }, 1800);

  try {
    const response = await fetch(`${API_BASE}/run-agent`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task }),
    });

    if (!response.ok) {
      const err = await response.text();
      throw new Error(`Server returned ${response.status}: ${err}`);
    }

    const data = await response.json();

    document.getElementById("loading").classList.add("hidden");
    document.getElementById("results").classList.remove("hidden");

    await renderResults(data);
  } catch (err) {
    document.getElementById("loading").classList.add("hidden");
    showError(
      `Could not reach the PayMind AI backend. Error: ${err.message}. ` +
      `Make sure the server is running: cd backend → uvicorn main:app --reload --port 8000`
    );
  } finally {
    clearInterval(stepInterval);
    btn.disabled = false;
  }
}

// ── Pipeline Animation ────────────────────────────────────────────────────────

function resetPipeline() {
  ["step-goal", "step-plan", "step-eval", "step-wallet", "step-tool", "step-analysis"]
    .forEach((id) => {
      const el = document.getElementById(id);
      el.classList.remove("active", "done");
    });
}

async function activateStep(stepId) {
  const el = document.getElementById(stepId);
  el.classList.add("active");
  await sleep(450);
  el.classList.remove("active");
  el.classList.add("done");
}

// ── Render All Sections ───────────────────────────────────────────────────────

async function renderResults(data) {
  renderGoal(data);
  await activateStep("step-goal");

  renderPlan(data);
  await activateStep("step-plan");

  renderPayment(data);
  await activateStep("step-eval");

  renderWallet(data);
  await activateStep("step-wallet");

  renderToolResult(data);
  await activateStep("step-tool");

  renderAnalysis(data);
  await activateStep("step-analysis");

  renderLogs(data);
}

// ── Individual Section Renderers ──────────────────────────────────────────────

function renderGoal(data) {
  document.getElementById("out-goal").textContent = data.goal;
}

function renderPlan(data) {
  const ol = document.getElementById("out-plan");
  ol.innerHTML = data.plan
    .map(
      (step, i) => `
      <li>
        <span class="plan-num">${i + 1}</span>
        <span>${escapeHtml(step)}</span>
      </li>`
    )
    .join("");
}

function renderPayment(data) {
  const el = document.getElementById("out-payment");

  if (data.need_payment) {
    el.innerHTML = `
      <span class="badge required">⚡ Premium Tool Required</span>
      <p class="payment-reason">${escapeHtml(data.payment_reason)}</p>
      <div class="cost-highlight">${data.tool_cost} USDT</div>
      <span class="badge approved">✓ Payment Approved</span>
    `;
  } else {
    el.innerHTML = `
      <span class="badge not-required">✓ Free Tool</span>
      <p class="payment-reason">${escapeHtml(data.payment_reason)}</p>
    `;
  }
}

function renderWallet(data) {
  const el   = document.getElementById("out-wallet");
  const pill = document.getElementById("wdk-pill");

  if (data.wallet_transaction) {
    const tx = data.wallet_transaction;
    const ts = new Date(tx.timestamp).toLocaleString();

    // Show WDK pill when powered by Tether WDK
    if (tx.powered_by && pill) {
      pill.style.display = "inline-flex";
      pill.textContent   = tx.powered_by;
    }

    // Build the base 4 fields
    let rows = `
      <div class="tx-field">
        <div class="tx-label">Transaction Hash</div>
        <div class="tx-value mono-small">${escapeHtml(tx.transaction_id)}</div>
      </div>
      <div class="tx-field">
        <div class="tx-label">Amount</div>
        <div class="tx-value">${tx.amount} ${escapeHtml(tx.currency)}</div>
      </div>
      <div class="tx-field">
        <div class="tx-label">Status</div>
        <div class="tx-value confirmed">● ${escapeHtml(tx.status.toUpperCase())}</div>
      </div>
      <div class="tx-field">
        <div class="tx-label">Timestamp</div>
        <div class="tx-value">${escapeHtml(ts)}</div>
      </div>
    `;

    // Web3/WDK extra fields
    if (tx.network) {
      rows += `
        <div class="tx-field wide">
          <div class="tx-label">Network</div>
          <div class="tx-value network-badge">${escapeHtml(tx.network)}</div>
        </div>
      `;
    }
    if (tx.from_address) {
      rows += `
        <div class="tx-field wide">
          <div class="tx-label">From Address</div>
          <div class="tx-value mono-small">${escapeHtml(tx.from_address)}</div>
        </div>
        <div class="tx-field wide">
          <div class="tx-label">To Address (Treasury)</div>
          <div class="tx-value mono-small">${escapeHtml(tx.to_address)}</div>
        </div>
      `;
    }
    if (tx.block_number !== null && tx.block_number !== undefined) {
      rows += `
        <div class="tx-field">
          <div class="tx-label">Block Number</div>
          <div class="tx-value">${tx.block_number.toLocaleString()}</div>
        </div>
        <div class="tx-field">
          <div class="tx-label">Gas Used</div>
          <div class="tx-value">${tx.gas_used ? tx.gas_used.toLocaleString() : "—"}</div>
        </div>
      `;
    }
    if (tx.powered_by) {
      rows += `
        <div class="tx-field wide">
          <div class="tx-label">Wallet SDK</div>
          <div class="tx-value wdk-sdk-badge">${escapeHtml(tx.powered_by)}</div>
        </div>
      `;
    }
    if (tx.token_contract) {
      rows += `
        <div class="tx-field wide">
          <div class="tx-label">USDT Contract (ERC-20)</div>
          <div class="tx-value mono-small">
            ${escapeHtml(tx.token_contract)}
            <a href="https://sepolia.etherscan.io/token/${encodeURIComponent(tx.token_contract)}"
               target="_blank" rel="noopener noreferrer"
               style="color:#6366f1;margin-left:.5rem;font-size:.75rem">↗ Etherscan</a>
          </div>
        </div>
      `;
    }

    // Etherscan link for the TX itself
    if (tx.transaction_id && tx.transaction_id.startsWith('0x')) {
      rows += `
        <div class="tx-field wide">
          <div class="tx-label">Verify On-Chain</div>
          <div class="tx-value">
            <a href="https://sepolia.etherscan.io/tx/${encodeURIComponent(tx.transaction_id)}"
               target="_blank" rel="noopener noreferrer"
               style="color:#6366f1">↗ View on Sepolia Etherscan</a>
          </div>
        </div>
      `;
    }

    el.innerHTML = `<div class="wallet-grid">${rows}</div>`;
  } else {
    if (pill) pill.style.display = "none";
    el.innerHTML = `
      <p style="color:#475569;font-size:.875rem;">
        No payment made — free data sources were sufficient.
      </p>`;
  }
}

function renderToolResult(data) {
  const el = document.getElementById("out-tool");
  const result = data.tool_result;

  // DeFi protocols result
  if (result && result.low_risk_protocols) {
    const rows = result.low_risk_protocols
      .map(
        (p) => `
        <tr>
          <td>${escapeHtml(p.protocol)}</td>
          <td>${escapeHtml(p.network)}</td>
          <td><strong style="color:#10b981">${p.apy}%</strong></td>
          <td><span class="risk-pill risk-${p.risk_score}">${p.risk_score}/10</span></td>
          <td>$${formatBillions(p.liquidity_usd)}</td>
          <td>${escapeHtml(p.token)}</td>
        </tr>`
      )
      .join("");

    el.innerHTML = `
      <p class="source-label">
        Source: ${escapeHtml(result.source)} &bull;
        ${result.total_protocols_scanned} protocols scanned
      </p>
      <table class="protocol-table">
        <thead>
          <tr>
            <th>Protocol</th>
            <th>Network</th>
            <th>APY</th>
            <th>Risk Score</th>
            <th>Liquidity</th>
            <th>Token</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
    return;
  }

  // Crypto market result
  if (result && result.market_data) {
    const btc = result.market_data.bitcoin;
    const eth = result.market_data.ethereum;
    el.innerHTML = `
      <p class="source-label">Source: ${escapeHtml(result.source)}</p>
      <div class="coin-grid">
        ${renderCoinCard("Bitcoin", "BTC", btc)}
        ${renderCoinCard("Ethereum", "ETH", eth)}
      </div>
    `;
    return;
  }

  // NFT collections result
  if (result && result.collections) {
    const rows = result.collections
      .map(
        (c) => `
        <tr>
          <td>${escapeHtml(c.collection)}</td>
          <td>${c.floor_price_eth} ETH</td>
          <td>${c.volume_24h_eth} ETH</td>
          <td>${c.holders.toLocaleString()}</td>
        </tr>`
      )
      .join("");

    el.innerHTML = `
      <p class="source-label">Source: ${escapeHtml(result.source)}</p>
      <table class="protocol-table">
        <thead>
          <tr>
            <th>Collection</th>
            <th>Floor Price</th>
            <th>24h Volume</th>
            <th>Holders</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
    return;
  }

  // Generic fallback
  el.innerHTML = `
    <pre style="font-size:.78rem;color:#64748b;white-space:pre-wrap;line-height:1.6">${
      escapeHtml(JSON.stringify(result, null, 2))
    }</pre>
  `;
}

function renderCoinCard(name, symbol, coinData) {
  const change = coinData["24h_change"];
  const dir = change >= 0 ? "up" : "down";
  const sign = change >= 0 ? "+" : "";

  return `
    <div class="coin-card">
      <div class="coin-name">${escapeHtml(name)} (${escapeHtml(symbol)})</div>
      <div class="coin-price">$${coinData.price.toLocaleString()}</div>
      <div class="coin-change ${dir}">${sign}${change}% (24h)</div>
      <div class="coin-sentiment">Sentiment: ${escapeHtml(coinData.sentiment)}</div>
    </div>
  `;
}

function renderAnalysis(data) {
  // Convert **bold** markdown to <strong> tags
  const html = escapeHtml(data.final_analysis).replace(
    /\*\*(.*?)\*\*/g,
    "<strong>$1</strong>"
  );
  document.getElementById("out-analysis").innerHTML = html;
}

function renderLogs(data) {
  const el = document.getElementById("out-logs");
  el.innerHTML = data.logs
    .map((log) => {
      let cls = "log-line";
      if (log.includes("[AGENT]"))     cls += " agent";
      else if (log.includes("[PLANNER]"))   cls += " planner";
      else if (log.includes("[EVALUATOR]")) cls += " evaluator";
      else if (log.includes("[WALLET]"))    cls += " wallet";
      else if (log.includes("[TOOLS]"))     cls += " tools";
      return `<div class="${cls}">${escapeHtml(log)}</div>`;
    })
    .join("");

  // Auto-scroll to latest log
  el.scrollTop = el.scrollHeight;
}

// ── Utilities ─────────────────────────────────────────────────────────────────

/**
 * Escape HTML special characters to prevent XSS when inserting
 * user-derived strings into innerHTML.
 */
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/** Format large USD numbers as $X.XXB */
function formatBillions(value) {
  if (value >= 1e9) return `${(value / 1e9).toFixed(2)}B`;
  if (value >= 1e6) return `${(value / 1e6).toFixed(0)}M`;
  return value.toLocaleString();
}

// Allow Ctrl+Enter to submit
document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("taskInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runAgent();
  });

  // Check backend + WDK + wallet status immediately, then every 30 s
  checkBackendStatus();
  setInterval(checkBackendStatus, 30_000);

  // Start polling autonomous scanner status every 15 seconds
  pollAutonomousStatus();
  setInterval(pollAutonomousStatus, 15_000);

  // Start polling positions every 20 seconds
  pollPositions();
  setInterval(pollPositions, 20_000);

  // Fetch wallet info once on load (balance rarely changes)
  pollWalletInfo();
  setInterval(pollWalletInfo, 60_000);
});

// ── Agent DeFi Positions ──────────────────────────────────────────────────────

async function pollWalletInfo() {
  try {
    const resp = await fetch(`${API_BASE}/wallet/info`);
    if (!resp.ok) return;
    const data = await resp.json();
    renderWalletInfo(data);
  } catch { /* silent */ }
}

function renderWalletInfo(info) {
  const el = document.getElementById("pos-wallet-info");
  if (!el || info.error) return;

  const hasUsdt    = info.usdt_balance > 0;
  const hasAusdt   = info.ausdt_balance > 0;
  const lowEth     = info.eth_balance < 0.001;
  const lowUsdt    = info.usdt_balance < 1.0;

  const warnings = [];
  if (lowEth)  warnings.push(`⚠️ ETH balance low (${info.eth_balance} ETH) — need ETH for gas`);
  if (lowUsdt && !hasAusdt) warnings.push(`⚠️ USDT balance: ${info.usdt_balance} — <a href="${info.faucet_url}" target="_blank" rel="noopener noreferrer" style="color:#f59e0b">get testnet USDT from Aave faucet ↗</a>`);

  el.innerHTML = `
    <div class="wallet-info-bar">
      <div class="wi-field">
        <span class="wi-label">Wallet</span>
        <span class="wi-value mono-small">${escapeHtml(info.wallet_address)}</span>
      </div>
      <div class="wi-field">
        <span class="wi-label">ETH</span>
        <span class="wi-value ${lowEth ? 'wi-warn' : ''}">${info.eth_balance} ETH</span>
      </div>
      <div class="wi-field">
        <span class="wi-label">USDT (wallet)</span>
        <span class="wi-value ${lowUsdt ? 'wi-warn' : 'wi-ok'}">${info.usdt_balance} USDT</span>
      </div>
      <div class="wi-field">
        <span class="wi-label">aUSDT (in Aave)</span>
        <span class="wi-value ${hasAusdt ? 'wi-ok' : ''}">${info.ausdt_balance} aUSDT</span>
      </div>
      ${warnings.length ? `<div class="wi-warning">${warnings.join("<br>")}</div>` : ""}
    </div>
  `;
}

async function pollPositions() {
  try {
    const resp = await fetch(`${API_BASE}/positions`);
    if (!resp.ok) throw new Error(resp.status);
    const data = await resp.json();
    renderPositions(data);
  } catch {
    // silently ignore if backend offline — scanner section already shows status
  }
}

async function manualDeposit() {
  if (!confirm("Trigger a manual 1 USDT deposit to Aave V3 Sepolia?\n\nNote: This sends 2 real on-chain TXs (approve + supply). Confirmation may take up to 2 minutes.")) return;
  const btn = document.querySelector(".btn-deposit");
  btn.disabled = true; btn.textContent = "⏳ Waiting on-chain…";
  try {
    const resp = await fetch(`${API_BASE}/defi/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "deposit", amount: 1.0, reason: "Manual deposit via UI" }),
      signal: AbortSignal.timeout(300_000), // 5-minute timeout
    });
    const data = await resp.json();
    if (data.error) { showError("Deposit error: " + data.error); return; }
    await pollPositions();
    showError(""); dismissError();
    const txMsg = data.result?.deposit_tx || "—";
    document.getElementById("error-banner").classList.add("hidden");
    // show success inline in position section
    const posEl = document.getElementById("pos-active");
    if (posEl) posEl.insertAdjacentHTML("beforebegin",
      `<div class="success-banner">✅ Deposit confirmed! TX: <span class="mono-small">${escapeHtml(txMsg)}</span></div>`);
  } catch (e) {
    showError("Deposit failed: " + e.message);
  } finally {
    btn.disabled = false; btn.textContent = "⬆ Deposit";
  }
}

async function manualWithdraw() {
  if (!confirm("Trigger a manual withdraw of your full position from Aave V3?\n\nNote: This sends a real on-chain TX. Confirmation may take up to 2 minutes.")) return;
  const btn = document.querySelector(".btn-withdraw");
  btn.disabled = true; btn.textContent = "⏳ Waiting on-chain…";
  try {
    const resp = await fetch(`${API_BASE}/defi/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "withdraw", reason: "Manual withdraw via UI" }),
      signal: AbortSignal.timeout(300_000), // 5-minute timeout
    });
    const data = await resp.json();
    if (data.error) { showError("Withdraw error: " + data.error); return; }
    await pollPositions();
    dismissError();
    const txMsg = data.result?.withdraw_tx || "—";
    const posEl = document.getElementById("pos-active");
    if (posEl) posEl.insertAdjacentHTML("beforebegin",
      `<div class="success-banner">✅ Withdraw confirmed! TX: <span class="mono-small">${escapeHtml(txMsg)}</span></div>`);
  } catch (e) {
    showError("Withdraw failed: " + e.message);
  } finally {
    btn.disabled = false; btn.textContent = "⬇ Withdraw";
  }
}

function renderPositions(data) {
  renderActivePosition(data.active_position);
  renderPositionStats(data.stats);
  renderPositionHistory(data.history || []);
}

function renderActivePosition(pos) {
  const el = document.getElementById("pos-active");
  if (!el) return;

  if (!pos) {
    el.innerHTML = `<div class="pos-empty">No active position — agent will auto-deposit when APY &gt; 10%</div>`;
    return;
  }

  const depositTime  = new Date(pos.deposit_timestamp).toLocaleString();
  const etherscanUrl = pos.deposit_tx && pos.deposit_tx.startsWith("0x")
    ? `https://sepolia.etherscan.io/tx/${encodeURIComponent(pos.deposit_tx)}`
    : null;

  el.innerHTML = `
    <div class="pos-active-card">
      <div class="pos-active-header">
        <span class="pos-live-pill">● LIVE</span>
        <strong>${escapeHtml(pos.protocol)}</strong>
        <span class="pos-network">${escapeHtml(pos.network)}</span>
      </div>
      <div class="pos-active-grid">
        <div class="pos-field">
          <div class="pos-label">Deposited</div>
          <div class="pos-value amount">${pos.amount_usdt} USDT</div>
        </div>
        <div class="pos-field">
          <div class="pos-label">APY at Entry</div>
          <div class="pos-value apy">${pos.apy_at_entry}%</div>
        </div>
        <div class="pos-field">
          <div class="pos-label">Current APY (on-chain)</div>
          <div class="pos-value apy">${pos.current_apy !== undefined ? pos.current_apy + "%" : "—"}</div>
        </div>
        <div class="pos-field">
          <div class="pos-label">Opened</div>
          <div class="pos-value">${escapeHtml(depositTime)}</div>
        </div>
        <div class="pos-field wide">
          <div class="pos-label">Deposit TX</div>
          <div class="pos-value mono-small">
            ${escapeHtml(pos.deposit_tx)}
            ${etherscanUrl ? `<a href="${etherscanUrl}" target="_blank" rel="noopener noreferrer" class="pos-link">↗ Etherscan</a>` : ""}
          </div>
        </div>
        ${pos.agent_reasoning ? `
        <div class="pos-field wide reasoning">
          <div class="pos-label">🤖 Agent Reasoning</div>
          <div class="pos-value reasoning-text">${escapeHtml(pos.agent_reasoning)}</div>
        </div>` : ""}
      </div>
    </div>
  `;
}

function renderPositionStats(stats) {
  const el = document.getElementById("pos-stats");
  if (!el || !stats) return;

  el.innerHTML = `
    <div class="pos-stats-row">
      <div class="pos-stat">
        <div class="pos-stat-label">Total Deposits</div>
        <div class="pos-stat-value">${stats.total_deposits || 0}</div>
      </div>
      <div class="pos-stat">
        <div class="pos-stat-label">est. Yield Earned</div>
        <div class="pos-stat-value yield">${(stats.total_yield_earned || 0).toFixed(6)} USDT</div>
      </div>
    </div>
  `;
}

function renderPositionHistory(history) {
  const el = document.getElementById("pos-history");
  if (!el) return;

  if (history.length === 0) {
    el.innerHTML = "";
    return;
  }

  const rows = history.slice(0, 5).map(pos => {
    const closeTime = pos.close_timestamp
      ? new Date(pos.close_timestamp).toLocaleString()
      : "—";
    return `
      <tr>
        <td>${escapeHtml(pos.protocol)}</td>
        <td>${pos.amount_usdt} USDT</td>
        <td><span style="color:#10b981">${pos.apy_at_entry}%</span></td>
        <td>${pos.hold_hours ? pos.hold_hours + "h" : "—"}</td>
        <td><span style="color:#a78bfa">${pos.estimated_yield_usdt ? "+" + pos.estimated_yield_usdt + " USDT" : "—"}</span></td>
        <td style="font-size:.72rem;color:#64748b">${escapeHtml(closeTime)}</td>
        <td style="font-size:.68rem;color:#64748b;max-width:200px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${pos.exit_reason ? escapeHtml(pos.exit_reason) : "—"}</td>
      </tr>`;
  }).join("");

  el.innerHTML = `
    <div class="pos-history-label">Position History</div>
    <table class="protocol-table pos-history-table">
      <thead>
        <tr>
          <th>Protocol</th>
          <th>Amount</th>
          <th>APY</th>
          <th>Hold</th>
          <th>Yield</th>
          <th>Closed</th>
          <th>Exit Reason</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

// ── Autonomous Scanner ────────────────────────────────────────────────────────

async function pollAutonomousStatus() {
  try {
    const resp = await fetch(`${API_BASE}/autonomous/status`);
    if (!resp.ok) throw new Error(resp.status);
    const data = await resp.json();
    renderAutonomousStatus(data);
  } catch {
    const badge = document.getElementById("auto-status-badge");
    if (badge) { badge.textContent = "Offline"; badge.className = "auto-badge offline"; }
    const meta = document.getElementById("auto-meta");
    if (meta) meta.textContent = "Backend not running — start server to activate autonomous scanner.";
  }
}

async function triggerScan() {
  const btn = document.querySelector(".btn-trigger");
  if (btn) { btn.disabled = true; btn.textContent = "Scanning…"; }
  dismissError();
  try {
    const resp = await fetch(`${API_BASE}/autonomous/trigger`, { method: "POST" });
    const data = await resp.json();
    await pollAutonomousStatus();
  } catch (e) {
    showError("Scan trigger failed: " + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "⚡ Scan Now"; }
  }
}

function renderAutonomousStatus(data) {
  const badge = document.getElementById("auto-status-badge");
  const meta  = document.getElementById("auto-meta");
  const opEl  = document.getElementById("auto-opportunities");
  const alEl  = document.getElementById("auto-alerts");

  if (!badge) return;

  // Badge
  const st = data.scanner_status || "idle";
  badge.textContent = st.charAt(0).toUpperCase() + st.slice(1);
  badge.className   = "auto-badge " + (st === "scanning" ? "scanning" : "idle");

  // Meta line
  const lastScan = data.last_scan_utc
    ? new Date(data.last_scan_utc).toLocaleTimeString()
    : "—";
  const nextIn = data.next_scan_in_seconds
    ? Math.ceil(data.next_scan_in_seconds / 60) + " min"
    : "—";
  const onchainApy = data.current_onchain_apy !== null && data.current_onchain_apy !== undefined
    ? `&bull; Aave on-chain APY: <strong>${data.current_onchain_apy}%</strong>`
    : "";
  if (meta) meta.innerHTML =
    `Scans completed: <strong>${data.total_scans}</strong> &bull; ` +
    `Last scan: <strong>${lastScan}</strong> &bull; ` +
    `Next in: <strong>${nextIn}</strong> &bull; ` +
    `Entry threshold: APY &gt; <strong>${data.high_apy_threshold}%</strong> &bull; ` +
    `Exit threshold: APY &lt; <strong>${data.exit_apy_threshold || 3}%</strong> ` +
    `${onchainApy}`;

  // Top opportunities table
  const pools = data.top_opportunities || [];
  if (opEl) {
    if (pools.length === 0) {
      opEl.innerHTML = `<p class="auto-empty">No scan data yet — scanner runs every ${data.scan_interval_min} min.</p>`;
    } else {
      const rows = pools.map(p => `
        <tr>
          <td>${escapeHtml(p.protocol)}</td>
          <td>${escapeHtml(p.network)}</td>
          <td><strong style="color:#10b981">${p.apy}%</strong></td>
          <td><span class="risk-pill risk-${p.risk_score}">${p.risk_score}/10</span></td>
          <td>$${formatBillions(p.liquidity_usd)}</td>
        </tr>`).join("");
      opEl.innerHTML = `
        <table class="protocol-table" style="margin-top:.75rem">
          <thead><tr><th>Protocol</th><th>Network</th><th>APY</th><th>Risk</th><th>TVL</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>`;
    }
  }

  // High-APY / action alerts
  const alerts = data.high_apy_alerts || [];
  if (alEl) {
    if (alerts.length === 0) {
      alEl.innerHTML = "";
    } else {
      const latest = alerts[alerts.length - 1];
      const isDeposit  = latest.type === "AUTO-DEPOSIT";
      const isWithdraw = latest.type === "AUTO-WITHDRAW";
      const color = isDeposit ? "#10b981" : isWithdraw ? "#a78bfa" : "#ef4444";
      const icon  = isDeposit ? "⬆" : isWithdraw ? "⬇" : "🚨";
      const txStr = latest.tx
        ? `<a href="https://sepolia.etherscan.io/tx/${encodeURIComponent(latest.tx)}" target="_blank" rel="noopener noreferrer" style="color:#6366f1;margin-left:.5rem;font-size:.72rem">↗ Etherscan</a>`
        : "";
      alEl.innerHTML = `
        <div class="apy-alert" style="border-color:${color}33;background:${color}1a;color:${color}cc">
          ${icon} <strong>${escapeHtml(latest.type || "Alert")}</strong> — ${escapeHtml(latest.message)}
          ${txStr}
          <span style="color:#94a3b8;font-size:.72rem;margin-left:.5rem">${new Date(latest.timestamp).toLocaleString()}</span>
        </div>`;
    }
  }
}
