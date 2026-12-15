"""从课程原始 CSV 重建成员 1 的数据和诊断结果。运行 python code/01_data_prep.py。"""
import csv
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from statsmodels.stats.outliers_influence import variance_inflation_factor

import config as cfg
from eda_module import analysis_summary

KEYS = ["Name", "Release date", "Price", "Positive", "Negative"]
FIELDS = ["AppID", *KEYS, "Supported languages", "Genres", "Tags",
          "Categories", "Achievements", "Mac", "Linux"]
SNAPSHOT_FIELDS = ("Discount", "Discount percent", "Initial price", "Last updated")


def read_source(path):
    """只保留必要列。按 CSV 逻辑记录检查宽度，兼容引号内换行和旧版粘连表头。"""
    csv.field_size_limit(32 * 1024 * 1024)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader)
        repaired = "DiscountDLC count" in header
        if repaired:
            idx = header.index("DiscountDLC count")
            header[idx:idx + 1] = ["Discount", "DLC count"]
        if len(set(header)) != len(header) or not set(FIELDS + ["Discount", "DLC count"]) <= set(header):
            raise ValueError("缺少预期字段或存在重复表头")
        columns = [*FIELDS, *(name for name in SNAPSHOT_FIELDS if name in header)]
        indexes = [header.index(name) for name in columns]
        rows = []
        for i, row in enumerate(reader, 1):
            if len(row) != len(header):
                raise ValueError(f"CSV 第 {i} 条记录有 {len(row)} 列，表头有 {len(header)} 列")
            rows.append([row[j] for j in indexes])
    raw = pd.DataFrame(rows, columns=columns)
    audit = dict(glued_header_detected=repaired, header_repaired=repaired,
                 checked_columns=len(header), preview=raw[KEYS].head().to_dict("records"))
    return raw, audit


def describe_price(values):
    return dict(n=int(len(values)), minimum=float(values.min()), q1=float(values.quantile(.25)),
                median=float(values.median()), q3=float(values.quantile(.75)),
                p99=float(values.quantile(.99)), maximum=float(values.max()), mean=float(values.mean()))


def token_sets(series):
    return series.map(lambda s: {v.strip().casefold() for v in s.split(",") if v.strip()})


def language_tokens(value):
    # 源文件是方括号包裹的逗号分隔语言名，偶见未转义的 K'iche'。
    # 只清除两端引号，保留语言名内的撇号；空列表代表未列出语言。
    return {s.strip().strip("'\u0022").strip().casefold()
            for s in value.strip().strip("[]").split(",") if s.strip().strip("'\u0022").strip()}


def describe_snapshot_metadata(df):
    """记录快照的辅助字段覆盖情况，辅助字段只用于诊断。"""
    audit = {"available_source_fields": [name for name in SNAPSHOT_FIELDS if name in df]}
    discounts = df.filter(items=["Discount", "Discount percent"]).apply(pd.to_numeric, errors="coerce")
    audit["rows_with_reported_discount"] = int(discounts.gt(0).any(axis=1).sum())
    if "Initial price" in df:
        initial = pd.to_numeric(df["Initial price"], errors="coerce")
        observed = np.isfinite(initial) & initial.ge(0)
        audit["initial_price_rows"] = int(observed.sum())
        audit["initial_price_differs_from_price"] = int((observed & initial.ne(df["Price"])).sum())
    if "Last updated" in df:
        timestamps = pd.to_datetime(df["Last updated"], format="ISO8601", utc=True, errors="coerce").dropna()
        audit["last_updated_rows"] = len(timestamps)
        if not timestamps.empty:
            audit["last_updated_min_utc"] = timestamps.min().isoformat()
            audit["last_updated_max_utc"] = timestamps.max().isoformat()
    return audit


def filter_sample(raw, summary, *, min_reviews=cfg.MIN_REVIEWS):
    funnel = [dict(stage="原始记录", removed=0, remaining=len(raw))]
    df = raw.copy()
    if df["AppID"].eq("").any() or df["AppID"].duplicated().any():
        raise ValueError("AppID 缺失或重复，请核查源文件粒度")
    for col in ["Price", "Positive", "Negative", "Achievements"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["date"] = pd.to_datetime(df["Release date"], format="%b %d, %Y", errors="coerce")
    summary["invalid_date_raw"] = int(df["date"].isna().sum())
    df["genres"] = token_sets(df["Genres"])
    df["tags"] = token_sets(df["Tags"])

    def keep(mask, stage):
        nonlocal df
        previous = len(df)
        df = df.loc[mask].copy()
        funnel.append(dict(stage=stage, removed=previous-len(df), remaining=len(df)))

    keep(["indie" in g or "indie" in t for g, t in zip(df["genres"], df["tags"])], "独立游戏")
    keep(df["date"].dt.year.between(*cfg.RELEASE_YEARS), "2018–2025 年发售")
    keep(df["Price"].gt(0) & np.isfinite(df["Price"]), "付费游戏")
    before = describe_price(df["Price"])
    keep(df["Price"].le(cfg.MAX_PRICE), f"价格 ≤ {cfg.MAX_PRICE} 美元")
    summary["price"] = dict(before=before, after=describe_price(df["Price"]), removed=funnel[-1]["removed"])
    counts = df[["Positive", "Negative"]]
    valid = (counts.ge(0) & counts.mod(1).eq(0)).all(axis=1)
    summary["invalid_review_counts_before_cut"] = int((~valid).sum())
    df["Total_Reviews"] = counts.sum(axis=1, skipna=False)
    keep(valid & df["Total_Reviews"].ge(min_reviews), f"至少 {min_reviews} 条评论")
    summary["funnel"] = funnel
    summary["source_empty_final_sample"] = {
        k: int(raw.loc[df.index, k].eq("").sum()) for k in FIELDS
    }
    summary["snapshot_metadata"] = describe_snapshot_metadata(df)
    return df


def build_features(df, summary, *, verify_top_genres=True):
    base = df[["Price"]].copy()
    langs = df["Supported languages"].map(language_tokens)
    categories = df["Categories"].str.casefold()
    base["Has_Chinese"] = langs.map(lambda group: any("chinese" in name for name in group))
    base["Language_Count"] = langs.map(len)
    base["Is_Early_Access"] = ["early access" in g or "early access" in t
                               for g, t in zip(df["genres"], df["tags"])]
    base["Has_Multiplayer"] = categories.str.contains(r"multi-player|co-op")
    base["Has_Controller"] = categories.str.contains("controller", regex=False)
    if df["Achievements"].isna().any() or df["Achievements"].lt(0).any():
        raise ValueError("研究样本的成就数缺失或为负数")
    base["Has_Achievements"] = df["Achievements"].gt(0)
    platform = df[["Mac", "Linux"]].apply(lambda s: s.str.strip().str.casefold())
    if not platform.isin(["true", "false"]).all().all():
        raise ValueError("平台字段有未知取值")
    base["Cross_Platform"] = platform.eq("true").any(axis=1)
    counts = df["genres"].explode().dropna().value_counts().drop(["indie", "early access"], errors="ignore")
    top = set(counts.head(6).index)
    if verify_top_genres and top != {genre.casefold() for genre in cfg.GENRES}:
        raise ValueError(f"本快照前六题材已改变，请同步配置与队友接口：{counts.head(6).to_dict()}")
    for genre in cfg.GENRES:
        base[f"Genre_{genre}"] = df["genres"].map(lambda group: genre.casefold() in group)
    summary["top_genre_counts"] = {g: int(counts.get(g.casefold(), 0)) for g in cfg.GENRES}
    summary["unlisted_languages"] = int(base["Language_Count"].eq(0).sum())
    summary["early_access_tag_only"] = int(sum("early access" in t and "early access" not in g
                                               for g, t in zip(df["genres"], df["tags"])))
    base["Game_Age"] = cfg.REFERENCE_YEAR - df["date"].dt.year
    for col in base.columns.difference(["Price"]):
        base[col] = base[col].astype(int)
    return base, langs


def build_dataset(df, summary):
    base, langs = build_features(df, summary)
    clean = df[["AppID", "Name"]].copy()
    clean["Release_Date"] = df["date"].dt.strftime("%Y-%m-%d")
    clean = clean.join(cfg.make_extended_features(base))
    clean["Has_Simplified_Chinese"] = langs.map(lambda group: "simplified chinese" in group).astype(int)
    clean["Total_Reviews"] = df["Total_Reviews"].astype(int)
    clean["Positive_Ratio"] = df["Positive"] / clean["Total_Reviews"]
    clean[cfg.TARGET_REG] = np.log(clean["Total_Reviews"])
    ratio_ok = clean["Positive_Ratio"].ge(cfg.HIT_POSITIVE_RATIO)
    candidates = {}
    for threshold in cfg.HIT_REVIEW_CANDIDATES:
        hit = clean["Total_Reviews"].ge(threshold) & ratio_ok
        rate = float(hit.mean())
        candidates[threshold] = rate
        if cfg.HIT_RATE_RANGE[0] <= rate <= cfg.HIT_RATE_RANGE[1]:
            clean[cfg.TARGET_CLF] = hit.astype(int)
            break
    else:
        raise ValueError(f"已有阈值未产生要求的正例占比，请复核标签定义：{candidates}")
    summary["label"] = dict(review_threshold=threshold, positive_ratio_threshold=cfg.HIT_POSITIVE_RATIO,
                            candidates_tried=candidates, positives=int(hit.sum()), negatives=int((~hit).sum()),
                            positive_rate=rate, reason="按预设顺序采用首个正例占比在 8%–35% 内的阈值")
    summary["skewness"] = dict(raw=float(clean["Total_Reviews"].skew()), log=float(clean[cfg.TARGET_REG].skew()))
    if clean.isna().any().any() or not np.isfinite(clean.select_dtypes("number")).all().all():
        raise ValueError("建模表含缺失或非有限数值")
    return clean.sort_values("AppID", key=lambda s: pd.to_numeric(s)).reset_index(drop=True)


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    source = cfg.RAW_DATA_PATH
    raw, header = read_source(source)
    print("表头修复：", header["header_repaired"])
    print(raw[KEYS].head().to_string(index=False))
    summary = dict(source_sha256=digest(source), source_bytes=source.stat().st_size,
                   reference_year=cfg.REFERENCE_YEAR, header=header,
                   source_empty_raw={k: int(raw[k].eq("").sum()) for k in FIELDS})
    sample = filter_sample(raw, summary)
    print("样本清洗漏斗")
    for step in summary["funnel"]:
        print(f"  {step['stage']}：剔除 {step['removed']:,} 条，剩余 {step['remaining']:,} 条")
    clean = build_dataset(sample, summary)
    dest = cfg.ROOT / cfg.CLEAN_DATA_PATH
    artifacts = cfg.ROOT / cfg.ARTIFACTS_DIR
    dest.parent.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    # 先完成计算及验收，再替换上一次可用的输出。
    with TemporaryDirectory(dir=cfg.ROOT, prefix=".part1-") as folder:
        staged = Path(folder)
        csv_path = staged / dest.name
        clean.to_csv(csv_path, index=False, encoding="utf-8", lineterminator="\n", float_format="%.15g")
        size = csv_path.stat().st_size
        if not 2_000_000 <= size <= 8_000_000:
            raise ValueError(f"建模数据体积不在 2–8 MB 内：{size:,} 字节")
        clean = pd.read_csv(csv_path, keep_default_na=False)
        if clean.isna().any().any() or clean.eq("").any().any():
            raise ValueError("落盘后的表含缺失或空串")
        summary["output"] = dict(rows=len(clean), columns=len(clean.columns), bytes=size,
                                 sha256=digest(csv_path), missing=clean.isna().sum().to_dict())
        x = clean[cfg.FEATURE_COLS_BASE].to_numpy(float)
        design = np.column_stack([np.ones(len(clean)), x])
        vif = pd.DataFrame({"feature": cfg.FEATURE_COLS_BASE, "VIF": [
            variance_inflation_factor(design, i+1) for i in range(x.shape[1])]})
        vif = vif.sort_values("VIF", ascending=False)
        vif.to_csv(staged / "vif_table.csv", index=False, lineterminator="\n")
        summary["highest_vif"] = vif.iloc[0].to_dict()
        save_json(staged / "preprocessing_summary.json", summary)
        save_json(staged / "eda_summary.json", analysis_summary(clean, summary))
        csv_path.replace(dest)
        for path in staged.iterdir():
            path.replace(artifacts / path.name)
    print(f"{len(clean):,} 行 × {len(clean.columns)} 列，{size:,} 字节；正例 {summary['label']['positives']:,}。")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
