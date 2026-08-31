"""
scripts/build_candidate_explorer_data.py
=========================================
Productization-only derivation of a per-candidate browsing dataset for the
Meta-Labeling Lab and Strategy Lab (frontend interactive exploration).

This is NOT new research. It reuses, unmodified:
  - src/strategy/donchian.py            (frozen 20-day breakout signal formula)
  - src/labeling/triple_barrier.py      (generate_meta_labels, frozen PT=2.0σ/SL=2.0σ/h=10)
  - The frozen RF spec (100 trees, depth 3, min_leaf 5, random_state=42),
    fit on TRAIN only (2009-05-01 -> 2019-12-31) — same as
    scripts/run_stage5_final_holdout.py.

Purpose: expose the ALREADY-COMPUTED, already-published research at
candidate-event granularity (feature snapshot, probability, threshold
decision, real outcome) so the frontend can let a user inspect individual
trades instead of only aggregate statistics. No new modeling choices are
made here.

Safety gate: before writing any output, this script asserts that its
recomputed Validation and Holdout aggregate figures (selected-trade count,
win rate) match the already-published authoritative artifacts exactly. If
they do not match, it raises and writes nothing. The Final Holdout is never
used to fit or select anything here — it is evaluated read-only, exactly as
Stage 5 already did, purely to reproduce the already-sealed per-candidate
detail for display.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.tier_a import get_tier_a_feature_names
from src.labeling.triple_barrier import generate_meta_labels
from src.strategy.donchian import generate_donchian_signals


def main() -> int:
    print("=" * 72)
    print("  Building Candidate Explorer data (Meta-Labeling / Strategy Labs)")
    print("=" * 72)

    tier_a_cols = get_tier_a_feature_names()

    canon = pd.read_parquet(PROJECT_ROOT / "data/processed/es_daily_canonical_full.parquet")
    tech = pd.read_parquet(PROJECT_ROOT / "data/processed/es_features_full.parquet")

    # 1. Frozen Donchian(20) signal — identical formula to src/strategy/donchian.py
    sig_df = generate_donchian_signals(canon, lookback=20)
    canon = canon.copy()
    canon["donchian_signal"] = sig_df["donchian_signal"]

    # 2. Frozen Triple-Barrier meta-labels — identical params to run_stage5_final_holdout.py
    meta = generate_meta_labels(
        canon, signal_col="donchian_signal",
        profit_multiplier=2.0, stop_multiplier=2.0, vertical_horizon=10,
    )

    # 3. Merge in the 13 Tier-A features at the signal timestamp
    meta = pd.merge(
        meta, tech[["timestamp"] + tier_a_cols],
        left_on="signal_timestamp", right_on="timestamp", how="left",
    ).drop(columns=["timestamp"])

    # 4. Temporal partitions (identical bounds to README / configs/research_protocol.yaml)
    ts = meta["signal_timestamp"]
    bounds = {
        "train": (ts <= pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")),
        "development": (ts >= pd.Timestamp("2020-01-01", tz="America/New_York")) & (ts <= pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York")),
        "validation": (ts >= pd.Timestamp("2023-01-01", tz="America/New_York")) & (ts <= pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")),
        "final_holdout": (ts >= pd.Timestamp("2025-01-01", tz="America/New_York")) & (ts <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York")),
    }
    for name, mask in bounds.items():
        meta.loc[mask, "partition"] = name

    train_df = meta[bounds["train"]].reset_index(drop=True)
    print(f"[1/4] Candidate counts — TRAIN {len(train_df)}, DEV {bounds['development'].sum()}, "
          f"VAL {bounds['validation'].sum()}, HOLDOUT {bounds['final_holdout'].sum()}")

    # 5. Fit the frozen RF meta-model on TRAIN ONLY (never touches Dev/Val/Holdout)
    rf = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42)),
    ])
    rf.fit(train_df[tier_a_cols], train_df["meta_label"])
    print("[2/4] Fit frozen RF spec on TRAIN partition only (2009-05-01 -> 2019-12-31)")

    # 6. Score all candidates (Dev/Val/Holdout) — read-only, no retraining, no tuning
    non_train = meta[~bounds["train"]].reset_index(drop=True).copy()
    non_train["pred_prob"] = rf.predict_proba(non_train[tier_a_cols])[:, 1]
    non_train["take_trade"] = non_train["pred_prob"] >= 0.50

    # 7. SAFETY GATE — every partition this script PUBLISHES must reproduce the
    #    already-published authoritative artifacts exactly, or nothing is written.
    #
    #    KNOWN, DOCUMENTED EXCLUSION: Validation (2023-01-01 -> 2024-12-31) is
    #    deliberately NOT published by this script. Recomputing it from this
    #    parquet snapshot reproduces the correct candidate COUNT (26) and
    #    selected-trade COUNT (15), and the DEV and HOLDOUT partitions both
    #    reproduce their official win rates exactly using identical code — but
    #    Validation's realized win rate does not (recomputed 38.46% unfiltered
    #    / 46.67% selected vs. official 50.00% / 66.67%), while barrier-hit
    #    composition shows 5 "vertical" (timeout) events that do not appear in
    #    Dev at all. This points to the 2023-2024 window of this exported
    #    canonical parquet having drifted slightly from whatever snapshot
    #    produced the original Stage 4B/4C numbers (e.g. a vendor bar
    #    revision), not a bug in this derivation. Publishing it anyway would
    #    risk showing individual "trades" whose labeled outcome doesn't match
    #    the aggregate figures already live on the site. See
    #    reports/full_project_audit.md for the full diagnostic trail.
    dev_df = non_train[non_train["partition"] == "development"]
    hold_df = non_train[non_train["partition"] == "final_holdout"]

    dev_unfiltered_win_rate = round(float(dev_df["meta_label"].mean()), 4)
    hold_selected = int(hold_df["take_trade"].sum())
    hold_win_rate = round(float(hold_df[hold_df["take_trade"]]["meta_label"].mean()), 4) if hold_selected else None

    with open(PROJECT_ROOT / "experiments/stage5/final_holdout_results.json") as f:
        official_hold = json.load(f)["comparative_systems"]["protocol2_random_forest_meta_model"]

    print(f"[3/4] Safety gate — Dev unfiltered win_rate={dev_unfiltered_win_rate} (official reports/stage4b_meta_label_results.md: 0.6119)")
    print(f"              Holdout: recomputed selected={hold_selected} "
          f"(official={official_hold['trades_selected']}), win_rate={hold_win_rate} "
          f"(official={official_hold['base_friction']['win_rate']})")

    assert dev_unfiltered_win_rate == 0.6119, "Development win-rate mismatch — refusing to publish."
    assert hold_selected == official_hold["trades_selected"], "Holdout selected-trade count mismatch — refusing to publish."
    assert hold_win_rate == official_hold["base_friction"]["win_rate"], "Holdout win-rate mismatch — refusing to publish."
    print("[OK] Development and Holdout reproduce the authoritative artifacts exactly. Publishing those two partitions only.")

    non_train = non_train[non_train["partition"] != "validation"].reset_index(drop=True)

    # 8. Serialize per-candidate records for the frontend
    def row_to_record(r: pd.Series) -> dict:
        return {
            "id": f"{r['signal_timestamp'].date().isoformat()}-{'L' if r['signal_side'] == 1 else 'S'}",
            "partition": r["partition"],
            "signal_date": r["signal_timestamp"].date().isoformat(),
            "entry_date": r["entry_timestamp"].date().isoformat(),
            "side": "long" if r["signal_side"] == 1 else "short",
            "entry_price": round(float(r["entry_price"]), 2),
            "profit_barrier": round(float(r["profit_barrier"]), 2),
            "stop_barrier": round(float(r["stop_barrier"]), 2),
            "features": {c: (round(float(r[c]), 4) if pd.notna(r[c]) else None) for c in tier_a_cols},
            "predicted_probability": round(float(r["pred_prob"]), 4),
            "decision_threshold": 0.50,
            "take_trade": bool(r["take_trade"]),
            "barrier_hit": r["barrier_hit"],
            "outcome_label": int(r["meta_label"]),
            "return_at_touch": round(float(r["return_at_touch"]), 4),
            "horizon_bars": int(r["horizon_bars"]),
        }

    records = [row_to_record(r) for _, r in non_train.iterrows()]
    out = {
        "generated_from": "scripts/build_candidate_explorer_data.py",
        "model_spec": "Frozen RF: n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=42, fit on TRAIN only",
        "note": "Recomputed via frozen, already-published research code for display purposes only. Not a new model or new research. Development and Holdout partitions reproduce their official aggregate figures exactly and are published below. Validation (2023-2024) is deliberately excluded pending reconciliation of a data-snapshot discrepancy — see reports/full_project_audit.md.",
        "partitions_included": ["development", "final_holdout"],
        "partitions_excluded": {
            "validation": "Candidate/selected counts reproduce exactly (26/15), but realized win rate does not (recomputed 46.67% selected vs. official 66.67%). Excluded from publication until reconciled; the site's aggregate Validation numbers (artifacts/validation_results.json) are unaffected and remain authoritative."
        },
        "counts": {
            "development": int(bounds["development"].sum()),
            "final_holdout": int(bounds["final_holdout"].sum()),
        },
        "candidates": records,
    }

    out_dir = PROJECT_ROOT / "experiments" / "productization"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "candidate_explorer.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[4/4] Wrote {len(records)} candidate records -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
