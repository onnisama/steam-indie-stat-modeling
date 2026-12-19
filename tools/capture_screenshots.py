"""Capture the five app pages with headless Chrome for README / report / slides."""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "screenshots"
PORT = 8773
PAGES = [
    ("数据探索", 5, "01_explore.png"),
    ("质量校验", 2, "02_quality.png"),
    ("模型评估", 3, "03_evaluation.png"),
    ("参数与定价效应", 3, "04_effects.png"),
    ("发行模拟器", 1, "05_simulator.png"),
]
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "code/app.py",
         "--server.headless", "true", "--server.port", str(PORT),
         "--browser.gatherUsageStats", "false"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(80):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/_stcore/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(.5)
        else:
            raise RuntimeError("Streamlit did not become healthy")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME, headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000},
                                    device_scale_factor=1)
            page.goto(f"http://127.0.0.1:{PORT}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector(".hero h1", timeout=60000)
            for i, (name, charts, filename) in enumerate(PAGES):
                if i:
                    page.locator('[data-testid="stSidebar"] [data-testid="stRadioOption"]').filter(
                        has_text=name).click()
                    page.wait_for_function(
                        "(name) => document.querySelector('.hero h1')?.textContent === name",
                        arg=name, timeout=30000)
                page.wait_for_function(
                    "(n) => document.querySelectorAll('[data-testid=\"stPlotlyChart\"]').length >= n",
                    arg=charts, timeout=40000)
                page.wait_for_timeout(900)
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(300)
                page.screenshot(path=str(OUT / filename))
                print(filename, (OUT / filename).stat().st_size)
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
