"""Create the Canvas submission ZIP from the final workspace files."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUT = DIST / "Canvas_提交包.zip"

TOP = [
    "README.md", "REPORT_NOTES.md", "HANDOFF_GUIDE.md", "MODELING_RESULTS.md",
    "PART1_REPORT_DRAFT.md", "requirements.txt", "requirements-build.txt",
    ".gitignore", ".gitattributes",
    ".streamlit", "code", "data", "tests", "tools", "deliverables",
]
SKIP_PARTS = {"__pycache__", ".DS_Store", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def iter_files():
    for name in TOP:
        path = ROOT / name
        if not path.exists():
            continue
        if path.is_file():
            yield path
            continue
        for file in sorted(path.rglob("*")):
            if not file.is_file():
                continue
            if file.name.startswith("~$"):
                continue
            if any(part in SKIP_PARTS for part in file.parts):
                continue
            if file.suffix in SKIP_SUFFIXES:
                continue
            yield file


def main():
    DIST.mkdir(exist_ok=True)
    files = list(iter_files())
    data = ROOT / "data" / "steam_indie_clean.csv"
    digest = hashlib.sha256(data.read_bytes()).hexdigest()
    manifest = [
        "Steam 独立游戏 · 统计分析与建模（2026）Canvas 提交包",
        f"files: {len(files)}",
        f"data/steam_indie_clean.csv: {data.stat().st_size} bytes",
        f"data SHA-256: {digest}",
        "",
        "报告: deliverables/report/",
        "答辩: deliverables/slides/",
        "视频: deliverables/video/",
        "系统截图: deliverables/screenshots/",
        "代码: code/",
        "测试: tests/",
        "数据: data/steam_indie_clean.csv",
        "",
        "不包含: raw_data/, .venv/, .git/, dist/",
    ]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("SUBMISSION_MANIFEST.txt", "\n".join(manifest) + "\n")
        for file in files:
            z.write(file, file.relative_to(ROOT).as_posix())
    print(OUT, OUT.stat().st_size, "bytes", len(files) + 1, "entries")
    print("data sha256", digest)


if __name__ == "__main__":
    main()
