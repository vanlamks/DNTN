"""Dựng models/v4/drift_reference.json: cạnh chia và tỷ lệ mong đợi của dữ liệu huấn luyện (train split, seed 42).
Chạy:  python -m scripts.build_drift_reference
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import RANDOM_STATE
from src.data.load_data import load_raw_data
from src.data.split import split_train_test
from src.monitoring.drift import build_reference

OUT = ROOT / "models" / "v4" / "drift_reference.json"


def main():
    df = load_raw_data()
    X_train, _, _, _ = split_train_test(df, RANDOM_STATE)
    ref = build_reference(X_train)
    ref["source"] = f"UCI Taiwan, tập huấn luyện (80%), seed {RANDOM_STATE}"
    OUT.write_text(json.dumps(ref, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {OUT} ({ref['n']} hồ sơ, {len(ref['features'])} biến)")


if __name__ == "__main__":
    main()
