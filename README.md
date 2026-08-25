# ES-Quant-Research

## Project

**ES-Quant-Research** is an AI/ML-assisted quantitative research system focused exclusively on the **E-mini S&P 500 Futures (ES)** contract traded on the Chicago Mercantile Exchange (CME).

## Purpose

The research objective is to investigate whether **point-in-time macroeconomic information** and **financial-news sentiment** can improve the risk-adjusted performance of a simple ES futures technical strategy when an **XGBoost meta-model** filters its signals under leakage-resistant validation.

This project is designed to demonstrate rigorous quantitative research discipline: the combination of futures-market domain knowledge, machine learning, financial NLP, data engineering, risk management, and robust backtesting in a single reproducible system. Every design decision prioritises **research correctness** over computational speed, and **out-of-sample validity** over in-sample optimism.

The eventual research pipeline will be evaluated on genuine out-of-sample ES futures data. Any strategy that cannot survive walk-forward validation under realistic transaction costs and slippage assumptions will be considered a negative result and documented as such. Negative results are scientifically valid.

## ⚠️ Current Stage

> **Stage 0–1: Environment and Data Acquisition Readiness**

The repository is currently in its foundation stage. No features, labels, models, or backtests have been implemented yet. The current work establishes the clean, reproducible workspace and data-quality contracts that will underpin all future research.

**What exists now:**
- Professional repository structure
- Python virtual environment (Python 3.14.0)
- Baseline research dependencies installed and pinned
- Central YAML configuration system
- Reusable logging module
- Data quality validation module (`src/data/validation.py`)
- Abstract data provider interface (`src/data/providers/base.py`)
- Provider stubs for FirstRate and Databento (pending credentials)
- Data contract and data policy documents
- Synthetic test fixture with deliberate errors (for validation testing)
- 40+ pytest tests covering config, validation logic, and provider interfaces
- Environment check and data check scripts
- Comprehensive `.gitignore` covering secrets, raw data, and build artifacts

**What does NOT exist yet:**
- Actual ES futures data (pending provider subscription)
- Feature engineering
- Triple-Barrier labeling
- XGBoost meta-model
- FinBERT sentiment pipeline
- ALFRED macro data integration
- Purged K-Fold cross-validation
- Backtesting engine
- Risk management (volatility targeting, Kelly sizing)
- SHAP explainability
- Streamlit dashboard

## Planned Research Pipeline

> **Status: Planned — not yet implemented**

```
ES Futures (Daily OHLCV + Open Interest)
          ↓
  Data Validation & Quality Gates
          ↓
  Technical Feature Engineering
  (Moving averages, momentum, volatility, microstructure)
          ↓
  Triple-Barrier Labeling
  (Horizontal barriers: take-profit / stop-loss)
  (Vertical barrier: maximum holding period)
          ↓
  Macro Features (ALFRED point-in-time vintage data)
  (UNRATE, CPIAUCSL, FEDFUNDS, GDP, PMI)
          ↓
  News Sentiment (Tiingo → FinBERT)
  (Financial news → signed sentiment score per day)
          ↓
  XGBoost Meta-Model
  (Trained to filter technical signals using Purged K-Fold)
          ↓
  Risk Management
  (Volatility targeting, position sizing, Kelly fraction)
          ↓
  Walk-Forward Backtesting
  (Realistic costs: bid-ask spread, commission, slippage)
          ↓
  SHAP Explainability
  (Feature importance, directional contributions)
          ↓
  Research Report
```

## Research Principles

This project is conducted under the following non-negotiable research principles:

| Principle | Description |
|---|---|
| **No look-ahead bias** | Features are constructed using only information available at decision time. No future prices, no revised macro data, no forward-filled labels. |
| **No future leakage** | Labels derived from future price movements are never used in feature engineering windows. |
| **Realistic costs** | Every backtest includes bid-ask spread, commission, and slippage assumptions calibrated to current CME ES market microstructure. |
| **Reproducibility** | All code is version-controlled. All random seeds are fixed. All dependency versions are pinned. All data download dates are recorded. |
| **Out-of-sample evaluation** | Walk-forward validation on a strict hold-out period. In-sample results are not reported as the primary evaluation metric. |
| **No guaranteed-profit claims** | Quantitative research produces probabilistic evidence. No result in this repository constitutes financial advice or a guarantee of future profitability. |
| **Point-in-time macro data** | Macroeconomic features use ALFRED vintage data — not revised final values — to avoid data snooping via revised figures. |
| **Purged cross-validation** | K-Fold validation uses embargo periods to prevent leakage between training and validation folds. |

## Repository Structure

```
ES-Quant-Research/
│
├── app/                    # [future] Web application or API
├── configs/
│   ├── project.yaml        # Non-secret project configuration
│   └── data_sources.yaml   # Intended data providers (status: pending_verification)
│
├── data/
│   ├── raw/                # Raw vendor data (gitignored — never commit)
│   ├── interim/            # Intermediate processing artifacts
│   ├── processed/          # Research-ready datasets
│   └── external/           # Reference data (index constituents, contract specs)
│
├── experiments/            # [future] Experiment tracking
├── notebooks/              # Jupyter notebooks for research and exploration
├── reports/                # Research documents and data contracts
│
├── src/
│   ├── data/               # Data ingestion, validation, providers
│   │   ├── config_loader.py
│   │   ├── logger.py
│   │   ├── validation.py
│   │   └── providers/
│   │       ├── base.py     # Abstract provider interface
│   │       ├── firstrate.py # [stub] Primary ES data source
│   │       └── databento.py # [stub] Validation data source
│   ├── features/           # [planned Stage 2+] Feature engineering
│   ├── labeling/           # [planned Stage 3+] Triple-Barrier labeling
│   ├── models/             # [planned Stage 4+] XGBoost meta-model
│   ├── validation/         # [planned Stage 4+] Purged K-Fold
│   ├── backtesting/        # [planned Stage 5+] Backtesting engine
│   ├── risk/               # [planned Stage 5+] Risk management
│   └── evaluation/         # [planned Stage 6+] SHAP and reporting
│
├── tests/
│   ├── fixtures/
│   │   └── synthetic_es_ohlcv.csv  # Synthetic test data (never use for research)
│   ├── test_config.py
│   └── test_validation.py
│
├── scripts/
│   ├── check_environment.py
│   └── check_data.py
│
├── .gitignore
├── .env.example
├── pyproject.toml
└── requirements.txt
```

## Quick Start

### 1. Clone and set up environment

```bash
git clone <repository-url>
cd ES-Quant-Research
python -m venv .venv
```

**Windows:**
```bash
.venv\Scripts\activate
```

**macOS/Linux:**
```bash
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure credentials

```bash
cp .env.example .env
# Edit .env and add real API keys (never commit .env)
```

### 4. Verify environment

```bash
python scripts/check_environment.py
```

### 5. Check data availability

```bash
python scripts/check_data.py
```

### 6. Run tests

```bash
pytest
```

## Asset Note

The **only primary research asset** is the **E-mini S&P 500 Futures (ES)** contract.

- SPY is a valid benchmark for performance comparison only.
- No other asset will be substituted as the primary research target.
- The CME ES contract specification: tick size $0.25, tick value $12.50, multiplier $50.

## Data Status

| Source | Purpose | Status |
|---|---|---|
| FirstRate | Primary ES daily data | ⏳ Pending — subscription not yet obtained |
| Databento | Cross-validation | ⏳ Pending — credentials not yet configured |
| ALFRED/FRED | Point-in-time macro | ⏳ Planned for Stage 3+ |
| Tiingo | Financial news | ⏳ Planned for Stage 3+ |
| ProsusAI/finbert | NLP sentiment | ⏳ Planned for Stage 3+ |

**No ES data has been ingested yet.** Stage 2 will begin only after the actual ES dataset has been obtained, inspected, and validated.

---

*This repository is a research project. Nothing in it constitutes financial advice. Past performance of any described strategy does not guarantee future results.*
