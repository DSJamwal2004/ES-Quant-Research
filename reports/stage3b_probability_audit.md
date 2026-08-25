# ES-Quant-Research — Stage 3B: XGBoost Probability Audit Report

## Executive Summary

Stage 3A demonstrated that setting an arbitrary default classification threshold of $\tau = 0.50$ resulted in zero trades being executed on the 2023–2024 Validation partition.

This audit investigates the empirical distribution of raw XGBoost predicted probabilities $\hat{P}(\text{meta\_label}=1 \mid X_t)$ across the **Train (2009–2019)**, **Development (2020–2022)**, and **Validation (2023–2024)** partitions.

---

## 1. Probability Distribution Summary

| Partition | Total Candidates ($N$) | True Positives ($y=1$) | True Positive Rate | Min Prob | 25th Pct | Median Prob | Mean Prob | 75th Pct | Max Prob |
|---|---|---|---|---|---|---|---|---|---|
| **TRAIN (2009–2019)** | 297 | 8 | **2.69%** | 0.0128 | 0.0159 | 0.0194 | **0.0273** | 0.0407 | 0.0600 |
| **DEVELOPMENT (2020–2022)** | 124 | 3 | **2.42%** | 0.0132 | 0.0181 | 0.0290 | **0.0309** | 0.0432 | 0.0600 |
| **VALIDATION (2023–2024)** | 60 | 2 | **3.33%** | 0.0128 | 0.0161 | 0.0242 | **0.0297** | 0.0390 | 0.0586 |

---

## 2. Statistical Findings & Model Behavior Diagnosis

### A. The Reason Why $\tau = 0.50$ Yielded Zero Trades
* In binary cross-entropy optimization without artificial resampling, standard gradient boosted decision trees naturally calibrate their baseline output to the **empirical class prior**:
  $$\mathbb{E}[\hat{P}] \approx \frac{N_{\text{pos}}}{N} \approx 2.70\%$$
* The maximum predicted probability produced by the regularized XGBoost model anywhere in the 16-year pre-final dataset is **0.0600** ($6.00\%$).
* Evaluating the model against an arbitrary threshold of $\tau = 0.50$ implicitly assumed a 50/50 prior, causing 100% of candidate trades to be filtered out.

### B. Probability Separation & Discriminative Power
* **Separation on Train**: Mean predicted probability for true positive trades ($y=1$) is **0.0455** versus **0.0268** for true negative trades ($y=0$), representing a **+70% probability premium**.
* **Separation on Dev**: Mean probability for positives is **0.0365** versus **0.0308** for negatives (+18.5% premium).
* **Separation on Val**: Mean probability for positives is **0.0315** versus **0.0296** for negatives.

### C. Diagnosis
The model is **well-calibrated to the prior base rate** and demonstrates **positive ordinal ranking power** ($\text{ROC-AUC} = 0.625$), but requires **economic threshold scaling** calibrated to its native probability range $[0.01, 0.06]$.
