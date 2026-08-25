"""
scripts/quantconnect_export_prototype.py
========================================
Prototype script for extracting ES continuous futures data from the
QuantConnect Cloud Research Environment (QuantBook).

Instructions for Execution in QuantConnect:
-------------------------------------------
1. Log into your free QuantConnect account at https://www.quantconnect.com
2. Navigate to Research -> New Notebook (Python)
3. Paste and execute the code below in a cell.
4. The generated CSV files will appear in the notebook workspace.
5. Right-click the CSV and download it to data/raw/quantconnect_validation/
"""

# ==============================================================================
# QUANTCONNECT RESEARCH NOTEBOOK CODE (Run inside QuantConnect Cloud JupyterLab)
# ==============================================================================
QC_NOTEBOOK_CODE = '''
from AlgorithmImports import *
import pandas as pd
from datetime import datetime

# 1. Initialize QuantBook research environment
qb = QuantBook()

# 2. Add continuous E-mini S&P 500 Future with Backwards Ratio adjustment
# and Open Interest mapping
future = qb.AddFuture(
    Futures.Indices.SP500EMini,
    Resolution.Daily,
    dataNormalizationMode=DataNormalizationMode.BackwardsRatio,
    dataMappingMode=DataMappingMode.OpenInterest,
    contractDepthOffset=0
)

# Set filter for contract chain if individual contracts are needed
future.SetFilter(0, 180)

# 3. Retrieve Historical Daily Bars (Validation Period: 2024-01-01 to 2024-03-01)
start_date = datetime(2024, 1, 1)
end_date = datetime(2024, 3, 1)

history_daily = qb.History(future.Symbol, start_date, end_date, Resolution.Daily)

# 4. Format DataFrame
if not history_daily.empty:
    df_daily = history_daily.reset_index()
    # Ensure standard column naming
    # Expected columns: ['symbol', 'time', 'open', 'high', 'low', 'close', 'volume']
    df_daily.to_csv("es_quantconnect_daily_20240101_20240301.csv", index=False)
    print(f"Daily data exported successfully: {len(df_daily)} rows")
    print(df_daily.head())
else:
    print("Warning: No daily data returned for specified period.")

# 5. Retrieve Rollover / Contract Mapping Events
try:
    mapping_history = qb.History(SymbolChangedEvent, future.Symbol, start_date, end_date)
    if not mapping_history.empty:
        df_mapping = mapping_history.reset_index()
        df_mapping.to_csv("es_quantconnect_mapping_events.csv", index=False)
        print(f"Mapping events exported: {len(df_mapping)} events")
except Exception as e:
    print(f"Mapping event query note: {e}")

# 6. Retrieve Open Interest History (Optional)
try:
    oi_history = qb.History[OpenInterest](future.Symbol, start_date, end_date, Resolution.Daily)
    if not oi_history.empty:
        df_oi = oi_history.reset_index()
        df_oi.to_csv("es_quantconnect_oi_20240101_20240301.csv", index=False)
        print(f"Open interest exported: {len(df_oi)} rows")
except Exception as e:
    print(f"Open interest query note: {e}")
'''

if __name__ == "__main__":
    print("=" * 60)
    print("QuantConnect ES Futures Research Export Prototype")
    print("=" * 60)
    print("This prototype script is designed to run in QuantConnect Cloud Research.")
    print("Free tier access includes 1 research node with full US Futures history.")
    print("\nCode to execute in QuantConnect Cloud Notebook:\n")
    print(QC_NOTEBOOK_CODE)
