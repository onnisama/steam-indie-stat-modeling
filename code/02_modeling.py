"""统一训练回归、分类及可选的评论门槛敏感性分析。"""

import argparse
import json
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from config import ARTIFACTS_DIR, ROOT
from model_io import load_model, model_index, predict, write_json
from modeling_data import load_modeling_split


def sensitivity_index(destination, split_id, rebuilt):
    files = {kind: f"sensitivity_{kind}.csv" for kind in ("coefficients", "pr", "roc", "calibration")}
    files["metrics"] = "sensitivity_metrics.json"
    if rebuilt:
        return files
    if all((destination / name).is_file() for name in files.values()):
        summary = json.loads((destination / files["metrics"]).read_text(encoding="utf-8"))
        if summary["audit"]["shared_split_id"] == split_id:
            return files
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ARTIFACTS_DIR)
    parser.add_argument("--raw", type=Path, help="定版原始 games.csv；提供时同时完成十条评论门槛敏感性分析")
    args = parser.parse_args()
    destination = args.output.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    split = load_modeling_split()
    index = model_index(split)
    with TemporaryDirectory(dir=destination, prefix=".training-") as work:
        staged = Path(work)
        print("Fitting regression models...", flush=True)
        import_module("02_regression").run(split, staged, index)
        print("Fitting classification models...", flush=True)
        import_module("03_classification").run(split, staged, index)
        if args.raw is not None:
            print("Rebuilding and evaluating the zero-review-inclusive sample...", flush=True)
            import_module("04_sensitivity").run(split, staged, args.raw)
        write_json(staged / "modeling_split.json", split.manifest)
        write_json(staged / "model_index.json", index)
        write_json(staged / "model_evaluation_index.json", {
            "schema_version": 1,
            "split_id": index["split_id"],
            "regression": {
                "metrics": "regression_metrics.json", "price_effects": "regression_price_effects.csv",
                "ols_base": {kind: f"ols_base_{kind}.csv" for kind in ("coefficients", "qq", "vif")},
                "ols_extended": {kind: f"ols_extended_{kind}.csv" for kind in ("coefficients", "qq", "vif")},
            },
            "classification": {
                "metrics": "classification_metrics.json", "coefficients": "logit_coefficients.csv",
                "roc": "classification_roc.csv", "thresholds": "classification_thresholds.csv",
                "calibration": "classification_calibration.csv",
            },
            "sensitivity": sensitivity_index(destination, index["split_id"], args.raw is not None),
        })
        for name in index["models"]:
            estimator, entry = load_model(staged, name)
            predict(estimator, entry, entry["example"]["input"])
        for path in staged.rglob("*"):
            if path.is_file() and path.name != "model_index.json":
                target = destination / path.relative_to(staged)
                target.parent.mkdir(parents=True, exist_ok=True)
                path.replace(target)
        (staged / "model_index.json").replace(destination / "model_index.json")
    print(f"Wrote verified artifacts to {destination}")


if __name__ == "__main__":
    main()
