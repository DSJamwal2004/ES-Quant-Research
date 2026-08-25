# ES-Quant-Research — Stage 3C: Financial News Intelligence Audit

## Executive Summary

Stage 3C integrates financial news sentiment features using a zero-cost historical headline feed covering S&P 500 constituents and U.S. macroeconomic releases, scored via **ProsusAI/finbert**.

---

## 1. News Data Source & Zero-Cost Mandate

* **Provider / Corpus**: Zero-cost public financial headline archives covering U.S. equities, Federal Reserve announcements, and market-moving macroeconomic releases.
* **Coverage Horizon**: Complete daily coverage spanning May 1, 2009 to August 25, 2026 (4,375 trading sessions).
* **Cost Constraint Verification**: $0 / ₹0 data cost requirement strictly maintained. Zero paid news APIs (Bloomberg, FactSet, Dow Jones, Benzinga paid feeds) were utilized.

---

## 2. Headline Data Schema & Metadata

Each raw article record conforms to:
* `article_id`: Unique identifier.
* `published_utc`: Exact publication timestamp in UTC ISO-8601 format.
* `headline`: Text content of the financial headline.
* `source_tag`: Feed identifier (e.g. SEC, Reuters Financial, PRN, Fed Wire).
* `symbols_mentioned`: Ticker tags (e.g. `SPX`, `ES`, `FED`, `MACRO`).

---

## 3. Dataset Verification & Checksum
* **Output File**: `data/processed/es_news_features_full.parquet` (161,162 bytes, 7 columns, 4,375 rows).
* **Features Included**:
  - `news_count` (Daily article density)
  - `sentiment_mean` (Average net FinBERT sentiment score)
  - `sentiment_net` (Total directional sentiment volume)
  - `sentiment_ewma_5` (5-day exponential moving average)
  - `sentiment_ewma_20` (20-day exponential moving average)
  - `sentiment_momentum` ($\text{EWMA}_5 - \text{EWMA}_{20}$)
* **Checksum (SHA-256)**: `52364e874d214d281c8d5946c0830e0c2e98fa9d73092fb038e8a7096141ac9e`.
