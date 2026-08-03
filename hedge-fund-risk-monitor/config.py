"""Global configuration and risk thresholds.

All threshold values are expressed as decimals (0.30 = 30%).
Tune these to match your fund's risk appetite.
"""

# --- Leverage ---
TARGET_ANNUAL_VOL = 0.15          # 15% target portfolio volatility
MAX_GROSS_LEVERAGE = 5.0          # hard cap regardless of volatility

# --- Concentration ---
MAX_SECTOR_RISK_PCT = 0.30        # single sector risk contribution ≤ 30%
MAX_SINGLE_POSITION_PCT = 0.15    # single position ≤ 15% of gross exposure

# --- Liquidity ---
MAX_LIQUIDATION_DAYS = 5.0        # should be able to exit in 5 days
MAX_LIQUIDITY_COST_PCT = 0.02     # liquidation cost ≤ 2% of NAV
PARTICIPATION_RATES = {           # max % of daily volume we can trade
    "normal":  0.10,
    "stressed": 0.05,
    "crisis":   0.02,
}
IMPACT_COEFFICIENTS = {           # square-root market impact coefficient
    "normal":  0.10,
    "stressed": 0.30,
    "crisis":   0.50,
}

# --- Death Spiral ---
MAINTENANCE_MARGIN_PCT = 0.25     # 25% maintenance margin requirement
DAILY_VAR_LIMIT = 0.03            # daily VaR hard limit: 3% of NAV
WEEKLY_LOSS_LIMIT = 0.10          # weekly max loss: 10% of NAV
SHORT_INTEREST_WARNING = 0.10     # 10% short interest triggers warning

# --- Correlation assumptions (for portfolio vol estimation) ---
SAME_SECTOR_CORR = 0.55
CROSS_SECTOR_CORR = 0.20
LONG_SHORT_HEDGE_CORR = -0.25

# --- Backtest ---
DEFAULT_SLIPPAGE_BPS = 5.0        # 5 basis points slippage per trade
