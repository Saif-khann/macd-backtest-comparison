# Quantitative Backtesting Framework Comparison
**Strategy:** Custom MACD Crossover (12, 26, 9)  
**Asset:** EURUSD (1-Hour Bars)  
**Testing Runway:** 6,500 Historical Intervals (~1 Year)

## 1. Performance Summary Matrix

| Metric | Vectorized (vectorbt) | Event-Driven (NautilusTrader) | Broker API (MetaTrader 5) |
| :--- | :--- | :--- | :--- |
| **Total Return (%)** | -1.92% | +0.29% | -3.51% |
| **Sharpe Ratio** | -0.48 | 0.44 | -0.69 |
| **Max Drawdown (%)** | 6.12% | N/A* | 7.40% |
| **Total Trade Count** | 233 | 231 | 254 |
| **Execution Style** | Vectorized Matrix | Event-Driven / Historical | Broker-Engine Simulation |

<i> **Note**: Nautilus Trader's Cython engine tear-down report in version 1.228.0 outputs PnL distributions rather than a standard peak-to-trough Max Drawdown percentage natively without a custom observer. </i>

### Why the Metrics (and Trade Counts) Differ
The slight discrepancy in trade counts (233 vs. 254) is an expected result of the differences in data feeds. `vectorbt` and `Nautilus` shared an aggregated historical CSV sourced from `yfinance`, whereas MT5 executed directly on raw historical bars pulled from the MetaQuotes broker database server. 

Execution assumptions account for the performance variations:
* **`vectorbt`** assumes ideal execution, filling orders instantaneously at the exact close price of the signal bar.
* **`Nautilus`** models realistic order queue dynamics, delaying execution slightly. In this specific testing runway, that delay filtered out several false-breakout whipsaws, preserving capital.
* **`MT5`** applies full retail broker execution friction, pricing in variable spreads on every market order to represent true real-world degradation of the baseline alpha.

---

## 2. Core Architectural Insights

### Vectorized Engine (vectorbt)
* **Strengths:** High-speed matrix computation. Ideal for searching large parameter spaces or running parallelized optimization sweeps across hundreds of combinations simultaneously.
* **Limitations:** Vulnerable to look-ahead bias if indices or shift parameters are misaligned. Omits order-routing delays, liquidity constraints, and granular execution queue dynamics.

### Event-Driven Engine (NautilusTrader)
* **Strengths:** High-fidelity simulation framework. Processes data packets sequentially as stream events, preventing look-ahead leakage. Mimics order books, position state machines, and precise margin tracking.
* **Limitations:** Significant implementation complexity and computational overhead. Requires strict configuration of instrument definitions and specific object wrangling.

### Broker API Engine (MetaTrader 5)
* **Strengths:** Direct integration with the point of execution. The data and engine constraints match what the strategy encounters in a live environment, factoring in real broker spread dynamics and commission schedules.
* **Limitations:** Tied to supported broker assets and specific infrastructure requirements (such as requiring an active desktop application instance in the OS workspace).

---

## 3. Engineering Challenges & Resolutions

During the implementation phase, several core technical roadblocks were encountered and resolved to ensure cross-framework parity:

### Python 3.13 Environment & Cython Compilation
* **Issue:** Initializing the environment under Python 3.13 resulted in strict type errors and compilation failures within the `NautilusTrader` backend when handling core trading configurations.
* **Resolution:** Diagnosed the issue as an underlying compatibility mismatch between the newer runtime and Nautilus's strict Cython extension requirements. Pinning the environment down to a stable Python 3.12 runtime resolved the compilation bottlenecks.

### API Refactoring & Manual Data Ingestion
* **Issue:** Documentation examples referencing `BarDataWrangler` failed with an `AttributeError` due to breaking API changes and deprecations in Nautilus version 1.228.0.
* **Resolution:** Bypassed the high-level wrangler entirely. Wrote a custom data pipeline to map the historical CSV into native Cython `Bar` objects manually, ensuring high-precision float casting via `Price.from_str()` to meet the internal engine format requirements.

### Market Liquidity and Order Synchronization
* **Issue:** Initial order runs within the event-driven simulator failed with a `no market for EURUSD.SIM` routing error, causing the engine to crash upon position exit signals.
* **Resolution:** Traced the error back to the instrument configuration setup. The initial import incorrectly flagged data as independent `BID` updates. Updating the ingestion flags to feed dual-sided data as `LAST` price prints successfully generated a simulated execution book.

---

## 4. Installation & Setup

This project utilizes `uv` for dependency management and environment isolation, ensuring strict reproducibility across environments.

### Prerequisites
* **Python 3.12** installed on your local machine.
* **MetaTrader 5 desktop terminal** installed and active (logged into a valid Demo account) if executing the MT5 broker script.

### Environment Initialization
Clone the repository and execute the following command from the root directory to automatically instantiate the virtual environment and install all pinned dependencies:

```bash
# Initialize and sync dependencies into a local .venv
uv sync
```
The data acquisition and backtesting engines operate independently. Execute the scripts sequentially using the `uv` workspace manager:

### **Step 1**: Pull Historical Baseline Data
Downloads the baseline 1-Hour historical bars for EURUSD via the Yahoo Finance API.

```bash
uv run data/pull.py
```

### **Step 2:** Run Vectorized Backtest (vectorbt)
Evaluates the ideal matrix performance assuming perfect fills and frictionless execution.

```Bash
uv run src/vectorbt_sim.py
```

### **Step 3**: Run Event-Driven Backtest (NautilusTrader)
Simulates state-machine processing using high-fidelity order queues and realistic execution matching.

```Bash
uv run src/nautilus_sim.py
```

### **Step 4**: Run Live Broker API Backtest (MetaTrader 5)
Executes the strategy logic directly against historical bars from the active MT5 broker database, incorporating spread friction. Ensure your MT5 application is open before running.

```Bash
uv run src/mt5_sim.py
```
---

## 5. Conclusion
While vectorized computing is superior for initial alpha discovery and fast validation filtering, an event-driven or broker-integrated framework is mandatory to confirm economic viability before deploying capital. As demonstrated by the MT5 friction metrics, an alpha that appears viable in a vector matrix can easily be rendered unprofitable when subjected to retail broker spreads and execution mechanics.

