# Hedge Fund Extreme Risk Early Warning System

> **Motivation:** In July 2026, Leopold Aschenbrenner's hedge fund *Situational Awareness* collapsed after a triple blow — an AI-sector crash, a short squeeze on its software shorts, and a coordinated attack by rival funds that triggered a margin-call death spiral. The fund went from a reported $45 B AUM to ~$10 B in weeks. I built this system because reading about that collapse made me ask: **what risk monitors, if they had been in place, would have flagged the danger before it was too late?**

This project reconstructs the reported portfolio of the fund and runs five independent risk-monitoring modules against it. Every module is designed to answer a specific question that *Situational Awareness* apparently never asked:

| Module | Question it answers | What SA got wrong |
|--------|--------------------|--------------------|
| **1. Leverage Monitor** | Is our leverage safe given current volatility? | Ran 4x leverage into 40%+ vol AI stocks with no vol-adjusted cap |
| **2. Concentration Risk** | Are we too concentrated in one sector? | ~90% of capital in AI infrastructure, zero sector diversification |
| **3. Liquidity Stress Test** | Can we exit if the market freezes? | Forced to sell the entire book at a >10% discount to Citadel |
| **4. Death Spiral Warning** | How close are we to a margin-call feedback loop? | Price drops → margin calls → forced selling → more price drops |
| **5. Backtest Engine** | Does the strategy survive realistic costs? | No slippage model, no liquidity discount, no naive benchmark |

---

## Quick Start

```bash
cd hedge-fund-risk-monitor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run all 5 modules on the reconstructed SA portfolio
python main.py

# Run a single module
python main.py --module leverage

# Run the full end-to-end analysis (includes stress backtest)
python examples/situational_awareness_analysis.py
```

---

## Project Structure

```
hedge-fund-risk-monitor/
├── main.py                          # CLI entry point
├── config.py                        # All risk thresholds (tuneable)
├── requirements.txt                 # numpy, pandas
├── src/
│   ├── portfolio.py                 # Position & Portfolio data models
│   ├── data_loader.py              # Sample SA portfolio + synthetic price generator
│   ├── reporter.py                  # Formatted console output
│   └── risk_modules/
│       ├── leverage_monitor.py      # Module 1: Dynamic vol-adjusted leverage cap
│       ├── concentration_risk.py    # Module 2: HHI + sector risk contribution
│       ├── liquidity_stress.py      # Module 3: 3-scenario liquidation stress test
│       ├── death_spiral.py          # Module 4: Margin-call feedback loop warning
│       └── backtest_engine.py       # Module 5: Backtest with slippage + risk overlay
├── examples/
│   └── situational_awareness_analysis.py  # End-to-end demo
└── tests/
    ├── test_leverage.py
    ├── test_concentration.py
    ├── test_liquidity.py
    ├── test_death_spiral.py
    └── test_backtest.py
```

---

## Module Details

### Module 1: Dynamic Leverage Monitor

**Core formula:** `Max Safe Leverage = Target Volatility / Realised Volatility`

When portfolio volatility rises (e.g. during an AI sell-off), the allowable leverage shrinks automatically. If actual gross leverage exceeds the dynamic cap, a breach is flagged and the system recommends a specific dollar amount of deleveraging.

Portfolio volatility is estimated via a full correlation matrix:
- Same-sector positions: 0.55 correlation
- Cross-sector: 0.20
- Long-short within same sector: -0.25 (partial hedge)

**SA failure this addresses:** The fund ran ~4x leverage. With portfolio volatility around 27%, the dynamic cap would have been ~0.55x — meaning the fund was **8x over its safe leverage limit**.

### Module 2: Concentration Risk Monitor

Measures diversification using:
- **HHI (Herfindahl-Hirschman Index):** 0 = perfectly diversified, 1 = single position. Effective number of positions = 1/HHI.
- **Sector risk contribution:** What % of total portfolio risk comes from each sector? If any sector exceeds 30%, breach.
- **Single-position cap:** No position should exceed 15% of gross exposure.

**SA failure this addresses:** Semiconductors alone contributed ~39% of risk. With HHI ~0.12, the effective number of positions was only ~8, despite holding 11 stocks — because they were all in the same trade.

### Module 3: Liquidity Stress Test

Simulates forced liquidation under three market-depth scenarios:

| Scenario | Participation Rate | Impact Coefficient |
|----------|-------------------|-------------------|
| Normal | 10% of ADV | 0.10 |
| Stressed | 5% of ADV | 0.30 |
| Crisis | 2% of ADV | 0.50 |

For each position, estimates:
- **Liquidation days** = shares / (ADV × participation rate)
- **Price impact** = coefficient × √(shares / ADV)  (square-root model)
- **Dollar cost** = market value × price impact

**SA failure this addresses:** The fund was forced to sell its entire public book at a >10% discount because positions were too large relative to market depth. In the crisis scenario, our model shows liquidation costs of **180% of NAV**.

### Module 4: Death Spiral Early Warning

Monitors the self-reinforcing feedback loop:

```
Price drop → margin call → forced selling → further price drop → more margin calls → ...
```

Key metrics:
- **Margin ratio:** Pledged collateral / maintenance margin required. Below 1.1 = imminent call.
- **Trigger drops:** How much each position must fall before a margin call is triggered.
- **Feedback score:** Composite 0–1 score combining margin buffer, leverage, concentration, and short interest.
- **Warning level:** GREEN (<0.3) / YELLOW (0.3–0.6) / RED (>0.6).

**SA failure this addresses:** Aschenbrenner himself described the dynamic as "similar to a bank run." Our model flags YELLOW for the reconstructed portfolio, showing the vulnerability was detectable ex-ante.

### Module 5: Backtest Engine with Risk Constraints

Extends standard backtesting with three features SA lacked:

1. **Naive-model benchmark:** Every strategy is compared against equal-weight buy-and-hold. If the strategy can't beat it after costs, it has no edge.
2. **Realistic cost model:** Basis-point slippage + square-root liquidity discount on every trade.
3. **Risk-constraint overlay:** At each rebalance checkpoint (every 20 days), leverage is checked. If it exceeds the hard cap, positions are automatically trimmed.

**SA failure this addresses:** The backtested strategy loses 95% vs the benchmark's 34% loss — demonstrating that with realistic costs and leverage, the strategy was fundamentally unviable.

---

## Configuration

All thresholds live in [`config.py`](config.py) and can be tuned:

```python
TARGET_ANNUAL_VOL = 0.15          # 15% target portfolio volatility
MAX_GROSS_LEVERAGE = 5.0          # hard leverage cap
MAX_SECTOR_RISK_PCT = 0.30        # max 30% risk from one sector
MAX_SINGLE_POSITION_PCT = 0.15    # max 15% in one position
MAX_LIQUIDATION_DAYS = 5.0        # must exit in 5 days
MAINTENANCE_MARGIN_PCT = 0.25     # 25% maintenance margin
WEEKLY_LOSS_LIMIT = 0.10          # 10% weekly max loss
```

---

## Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

---

## Sample Output

Running `python main.py` on the reconstructed SA portfolio produces:

```
======================================================================
  Portfolio: Situational Awareness (Reconstructed)
======================================================================
  NAV             : $1,000,000,000
  Gross Exposure  : $4,727,900,000
  Gross Leverage  : 4.73x
======================================================================

--- Module 1: Leverage Monitor [!] BREACH ---
  Gross Leverage          : 4.73x
  Portfolio Volatility    : 27.3% (annualised)
  Dynamic Leverage Cap    : 0.55x  (Target Vol / Realised Vol)
  EXCESS LEVERAGE         : 4.18x over cap
  RECOMMENDED DELEVERAGING: $4,181,000,000

--- Module 2: Concentration Risk [!] BREACH ---
  HHI                    : 0.1150
  Effective Positions    : 8.7
  Max Sector Risk        : 39.3% (Semiconductors)
  [!] Sector concentration breach: Semiconductors exceeds 30% risk contribution

--- Module 3: Liquidity Stress Test [CRISIS] [!] BREACH ---
  Total Liquidation Cost : $1,798,000,000  (179.81% of NAV)
  Max Liquidation Days   : 125.0  (worst: HIVE)

--- Module 4: Death Spiral Early Warning [~] YELLOW ---
  Feedback Loop Score    : 0.35
  Margin Call Imminent   : No
```

---

## Key Takeaway

**This portfolio would have triggered multiple risk warnings before the actual blow-up.** A systematic risk monitor — checking leverage against a volatility-adjusted cap, measuring sector concentration, stress-testing liquidity, and watching for margin-call feedback loops — would have flagged the danger months before July 2026.

The collapse of Situational Awareness wasn't unpredictable. It was unmonitored.

---

## Data Disclaimer

The portfolio data is **illustrative**, modelled on publicly reported 13F filings and press coverage. Position sizes, prices, and volatilities are approximations for educational purposes. Price history is generated synthetically via geometric Brownian motion with a shared market factor for cross-sectional correlation.

This project is for learning and demonstration only — not financial advice.
