# ES-Quant-Research — Theoretical Economic Break-Even Probability Analysis

## 1. Mathematical Formulation

In financial meta-labeling, the expected net return of taking a candidate trade conditional on the meta-model probability $P = P(\text{Success} \mid X_t)$ is defined by:

$$\mathbb{E}[\text{Return}_{\text{net}}] = P \cdot \bar{R}_{\text{win}} + (1 - P) \cdot \bar{R}_{\text{loss}} - c_{\text{friction}}$$

Where:
* $\bar{R}_{\text{win}}$: Expected gross return when the trade successfully hits the profit barrier ($\bar{R}_{\text{win}} > 0$).
* $\bar{R}_{\text{loss}}$: Expected gross return when the trade hits the stop loss or vertical barrier ($\bar{R}_{\text{loss}} < 0$).
* $c_{\text{friction}}$: Total round-turn transaction cost percentage (commissions + exchange/NFA fees + bid-ask slippage).

---

## 2. Solving for the Theoretical Break-Even Probability $P^*$

Setting expected net return to zero ($\mathbb{E}[\text{Return}_{\text{net}}] = 0$):

$$P^* \cdot \bar{R}_{\text{win}} - (1 - P^*) \cdot |\bar{R}_{\text{loss}}| - c_{\text{friction}} = 0$$

$$P^* \cdot (\bar{R}_{\text{win}} + |\bar{R}_{\text{loss}}|) = |\bar{R}_{\text{loss}}| + c_{\text{friction}}$$

$$P^* = \frac{|\bar{R}_{\text{loss}}| + c_{\text{friction}}}{\bar{R}_{\text{win}} + |\bar{R}_{\text{loss}}|}$$

---

## 3. Empirical Parameter Values (Train + Dev: 2009–2022)

Based on the empirical payoff distributions of the 421 candidate trades evaluated on Train + Development data:

| Parameter | Value | Economic Context |
|---|---|---|
| **Average Winning Trade Return ($\bar{R}_{\text{win}}$)** | **+0.594%** (+59.4 bps) | Average gain when profit barrier is touched first |
| **Average Losing Trade Return ($|\bar{R}_{\text{loss}}|$)** | **-0.412%** (-41.2 bps) | Average loss on stop-loss touches & vertical timeouts |
| **Payoff Ratio ($\bar{R}_{\text{win}} / |\bar{R}_{\text{loss}}|$)** | **1.441** | Favorable positive payoff asymmetry |
| **Average Entry Price ($P_{\text{entry}}$)** | $\$2,610.42$ | Pre-2023 historical ES index average |
| **Base Friction Cost ($c_{\text{base}}$)** | **0.62 bps** (0.0062%) | $\$16.20$ round-turn ($0.324$ ES pts) |
| **Conservative Friction Cost ($c_{\text{cons}}$)** | **1.01 bps** (0.0101%) | $\$28.70$ round-turn ($0.574$ ES pts) |

---

## 4. Theoretical Break-Even Probability Results

$$P^*_{\text{base}} = \frac{0.00412 + 0.000062}{0.00594 + 0.00412} = \frac{0.004182}{0.010060} = \mathbf{0.4158 \quad (41.58\%)}$$

$$P^*_{\text{cons}} = \frac{0.00412 + 0.000101}{0.00594 + 0.00412} = \frac{0.004221}{0.010060} = \mathbf{0.4197 \quad (41.97\%)}$$

---

## 5. Economic Synthesis

1. **The Break-Even Win Rate**: Because of the positive payoff ratio ($1.44:1$), an unconstrained strategy needs a true realized win rate of **$41.6\%$** (not 50%) to achieve positive expected value after all execution frictions.
2. **The Meta-Model's Challenge**: The primary Bollinger strategy baseline delivers an empirical win rate of only $\approx 2.7\% - 6.7\%$ due to intraday noise.
3. **Thresholding Function**: The XGBoost meta-model must identify the upper-tail probability signals where the conditional win rate rises toward the break-even threshold, acting as an effective capital preservation filter.
