"""成员 B/C 共用的数据契约。所有路径均可从任意工作目录解析。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DATA_PATH = "data/steam_indie_clean.csv"
ARTIFACTS_DIR = "code/artifacts"
RAW_DATA_PATH = ROOT / "raw_data" / "games.csv"
RANDOM_STATE = 42
TEST_SIZE = 0.2
TARGET_REG = "Log_Reviews"
TARGET_CLF = "Is_Hit"

REFERENCE_YEAR = 2026  # 文件中可见的 Last updated 年份。固定口径，跨年重跑结果相同。
RELEASE_YEARS = (2018, 2025)
MAX_PRICE = 60
MIN_REVIEWS = 10
HIT_REVIEW_CANDIDATES = (500, 300, 1000)
HIT_POSITIVE_RATIO = 0.80
HIT_RATE_RANGE = (0.08, 0.35)

# 在本地样本的 Genres 中按游戏数排名，剔除研究条件 Indie 和发行模式 Early Access。
GENRES = ("Adventure", "Casual", "Action", "Simulation", "RPG", "Strategy")
GENRE_COLS = [f"Genre_{genre}" for genre in GENRES]
FEATURE_COLS_BASE = [
    "Price", "Has_Chinese", "Language_Count", "Is_Early_Access", "Has_Multiplayer",
    "Has_Controller", "Has_Achievements", "Cross_Platform", *GENRE_COLS, "Game_Age",
]
FEATURE_COLS = FEATURE_COLS_BASE.copy()
FEATURE_COLS_EXTENDED = [*FEATURE_COLS_BASE, "Price_Sq", "Price_x_Multiplayer"]


def make_extended_features(base):
    """从基础场景生成训练/模拟器共有的扩展矩阵，保证列顺序一致。"""
    features = base.loc[:, FEATURE_COLS_BASE].copy()
    features["Price_Sq"] = features["Price"] ** 2
    features["Price_x_Multiplayer"] = features["Price"] * features["Has_Multiplayer"]
    return features.loc[:, FEATURE_COLS_EXTENDED]
