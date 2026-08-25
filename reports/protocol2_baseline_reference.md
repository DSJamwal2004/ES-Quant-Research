# ES-Quant-Research — Protocol 1.0 Baseline Reference & Freeze

## 1. Protocol 1.0 Architecture Summary

Protocol 1.0 established the foundational quant research pipeline for E-mini S&P 500 futures under Master Research Protocol Version 1.0.0.

### Core Protocol 1.0 Specifications:
* **Primary Trading Hypothesis**: Unconditioned Bollinger Band Mean Reversion (20-period lookback, 2.0σ standard deviation bands).
* **Signal Generation**: Evaluated at $\text{Close}[t]$ (17:00 ET).
* **Trade Execution**: Executed at $\text{Open}[t+1]$ (next session open).
* **Labeling / Exit Engine**: Marcos López de Prado's Triple-Barrier Method (PT $2.0\sigma_{\text{daily}}$, SL $2.0\sigma_{\text{daily}}$, max horizon $h=10$ sessions, conservative same-bar stop-first).
* **Champion Meta-Model**: **E4 (Tier-A Technical + ALFRED Macro XGBoost)**.
* **Economic Decision Threshold**: $\tau = 0.045$ (Top 20% ranking cutoff).

---

## 2. Protocol 1.0 Historical Performance & Limitations

### Historical Performance (2009–2024, 481 Candidate Trades)
* **Raw Primary Baseline**:
  - Win Rate: **24.32%** (Profit Factor: **0.301**).
  - Cumulative Net Return: **-88.70%** (Max Drawdown: **88.63%**, Sharpe: **-2.938**).
* **E4 Meta-Model Filtered**:
  - Win Rate: **14.29%** (Profit Factor: **0.336**).
  - Cumulative Net Return: **-11.97%** (Max Drawdown: **11.37%**, Sharpe: **-0.939**).
  - **E4 Loss Reduction**: Mitigated **87% of portfolio losses** and compressed drawdown from $88.6\%$ to $11.4\%$.

### Structural Limitations of Protocol 1.0:
1. **Flawed Mean-Reversion Hypothesis**: S&P 500 index futures on daily bars exhibit strong trend persistence and momentum rather than mean-reverting upon band touch.
2. **Severe Counter-Trend SHORT Asymmetry**: Baseline generated 2.6x more SHORT signals ($N=348$) than LONG signals ($N=133$), fighting the secular upward drift of the equity market.
3. **Negative Base Expected Value**: The meta-model serves as a powerful toxicity filter, but cannot create standalone positive alpha from a primary signal that is structurally broken.

---

## 3. Protocol 1.0 Status: PERMANENTLY FROZEN
Protocol 1.0 remains locked as the reference baseline. No parameters or historical conclusions will be modified. Protocol 2.0 begins as an independent research branch.
