"""固定回归和分类共用的 AppID 切分与特征矩阵。"""

import hashlib
import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from config import (
    ARTIFACTS_DIR,
    CLEAN_DATA_PATH,
    FEATURE_COLS_BASE,
    RANDOM_STATE,
    ROOT,
    TARGET_CLF,
    TARGET_REG,
    TEST_SIZE,
    make_extended_features,
)


@dataclass(frozen=True)
class ModelingPartition:
    X_base: pd.DataFrame
    X_extended: pd.DataFrame
    y_reg: pd.Series
    y_clf: pd.Series


@dataclass(frozen=True)
class ModelingSplit:
    train: ModelingPartition
    test: ModelingPartition
    manifest: dict


def load_modeling_split(data_path: Path = ROOT / CLEAN_DATA_PATH) -> ModelingSplit:
    """按数值 AppID 排序后切分，返回与双目标对齐的有序白名单特征。"""
    source = data_path.read_bytes()
    table = pd.read_csv(
        BytesIO(source), index_col="AppID", dtype={"AppID": "int64"},
        keep_default_na=False,
    ).sort_index()
    if not table.index.is_unique or (table.index <= 0).any():
        raise ValueError("AppID 必须是唯一的正整数。")

    required = [*FEATURE_COLS_BASE, TARGET_REG, TARGET_CLF]
    missing = set(required).difference(table.columns)
    if missing:
        raise ValueError(f"建模数据缺少字段：{', '.join(sorted(missing))}")
    if not np.isfinite(table.loc[:, required].to_numpy(dtype=float)).all():
        raise ValueError("模型输入及目标必须是有限数值。")
    if set(table[TARGET_CLF].unique()) != {0, 1}:
        raise ValueError(f"{TARGET_CLF} 必须同时包含 0 和 1 两类。")

    train_ids, test_ids = train_test_split(
        table.index, test_size=TEST_SIZE, random_state=RANDOM_STATE,
        stratify=table[TARGET_CLF],
    )
    combined = train_ids.append(test_ids)
    if not combined.is_unique or not combined.sort_values().equals(table.index):
        raise ValueError("训练集与保留集必须无重复、无交集，并覆盖所有 AppID。")

    train = _partition(table.loc[train_ids])
    test = _partition(table.loc[test_ids])
    membership = {"train": train_ids.tolist(), "test": test_ids.tolist()}
    membership_bytes = json.dumps(membership, separators=(",", ":")).encode("utf-8")
    manifest = {
        "schema_version": 1,
        "dataset_sha256": hashlib.sha256(source).hexdigest(),
        "split_id": hashlib.sha256(membership_bytes).hexdigest(),
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "stratify_by": TARGET_CLF,
        "feature_columns": {"base": list(train.X_base), "extended": list(train.X_extended)},
        "targets": {"regression": TARGET_REG, "classification": TARGET_CLF},
        "partitions": {
            "train": _partition_summary(train),
            "test": _partition_summary(test),
        },
    }
    return ModelingSplit(train, test, manifest)


def _partition(rows: pd.DataFrame) -> ModelingPartition:
    X_base = rows.loc[:, FEATURE_COLS_BASE]
    return ModelingPartition(
        X_base, make_extended_features(X_base), rows[TARGET_REG], rows[TARGET_CLF],
    )


def _partition_summary(partition: ModelingPartition) -> dict:
    return {
        "row_count": len(partition.X_base),
        "class_counts": {str(label): int(partition.y_clf.eq(label).sum()) for label in (0, 1)},
    }


if __name__ == "__main__":
    split = load_modeling_split()
    destination = ROOT / ARTIFACTS_DIR / "modeling_split.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=destination.parent, delete=False)
    pending_path = Path(pending.name)
    try:
        with pending:
            json.dump(split.manifest, pending, indent=2)
            pending.write("\n")
        pending_path.replace(destination)
    finally:
        pending_path.unlink(missing_ok=True)
    print(f"{destination}: {split.manifest['split_id']}")
