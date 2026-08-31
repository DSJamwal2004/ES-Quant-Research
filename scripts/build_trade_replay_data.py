"""
scripts/build_trade_replay_data.py
====================================
Attaches a real OHLCV price window to each already-published candidate in
experiments/productization/candidate_explorer.json, for the Trade Replay
view inside the Meta-Labeling Lab.

This performs NO new signal generation, labeling, or modeling. It only
slices real, unmodified rows out of data/processed/es_daily_canonical_full.parquet
around dates that were already independently verified in
scripts/build_candidate_explorer_data.py. If that file's candidate set ever
changes, re-running this script picks up the change automatically — the two
are never allowed to drift out of sync (enforced by the id-set check below).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

LEAD_BARS = 20   # real bars of context shown before the signal


def main() -> int:
    print("=" * 72)
    print("  Building Trade Replay price windows")
    print("=" * 72)

    candidates_path = PROJECT_ROOT / "experiments/productization/candidate_explorer.json"
    if not candidates_path.exists():
        print("[FAIL] candidate_explorer.json not found — run build_candidate_explorer_data.py first.")
        return 1
    explorer = json.loads(candidates_path.read_text())
    candidates = explorer["candidates"]

    canon = pd.read_parquet(PROJECT_ROOT / "data/processed/es_daily_canonical_full.parquet")
    canon["timestamp"] = pd.to_datetime(canon["timestamp"]).dt.tz_localize(None)
    canon = canon.sort_values("timestamp").reset_index(drop=True)
    print(f"[1/3] Canonical OHLCV: {len(canon)} real bars, {canon['timestamp'].min().date()} -> {canon['timestamp'].max().date()}")

    windows = {}
    skipped = 0
    for c in candidates:
        sig_date = pd.Timestamp(c["signal_date"])
        idx_matches = canon.index[canon["timestamp"] == sig_date]
        if len(idx_matches) == 0:
            print(f"[FAIL] signal_date {c['signal_date']} for {c['id']} not found in canonical series — refusing to publish this window.")
            skipped += 1
            continue
        i = idx_matches[0]

        # Desired: LEAD_BARS before signal, through resolution + a few bars of
        # visual padding. Padding is clamped to whatever the dataset actually
        # has past resolution (never invented) — see reports/p2_data_feasibility_audit.md
        # for the one candidate (right at the dataset's edge) this affects.
        desired_tail = c["horizon_bars"] + 3
        start = max(0, i - LEAD_BARS)
        end = min(len(canon) - 1, i + desired_tail)

        window = canon.iloc[start:end + 1]
        windows[c["id"]] = {
            "signal_index_in_window": int(i - start),
            "bars": [
                {
                    "date": row.timestamp.date().isoformat(),
                    "open": round(float(row.open), 2),
                    "high": round(float(row.high), 2),
                    "low": round(float(row.low), 2),
                    "close": round(float(row.close), 2),
                }
                for row in window.itertuples()
            ],
        }

    # Integrity check: the replay dataset must cover exactly the same
    # candidates as the already-verified candidate_explorer.json — never a
    # superset (would imply inventing new candidates) or an unexplained
    # subset (would imply silently dropping verified ones).
    candidate_ids = {c["id"] for c in candidates}
    window_ids = set(windows.keys())
    assert window_ids.issubset(candidate_ids), "Replay windows exist for candidates outside the verified set — refusing to publish."
    missing = candidate_ids - window_ids
    if missing:
        print(f"[WARN] {len(missing)} verified candidate(s) have no replay window: {sorted(missing)}")

    print(f"[2/3] Built {len(windows)} real price windows ({skipped} skipped) for {len(candidate_ids)} verified candidates")

    out = {
        "generated_from": "scripts/build_trade_replay_data.py",
        "note": "Real OHLCV bars sliced from data/processed/es_daily_canonical_full.parquet around each already-verified candidate in candidate_explorer.json. No price, feature, or outcome value here is computed or altered — only windowed.",
        "lead_bars": LEAD_BARS,
        "windows": windows,
    }
    out_path = PROJECT_ROOT / "experiments" / "productization" / "trade_replay_windows.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"[3/3] Wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
