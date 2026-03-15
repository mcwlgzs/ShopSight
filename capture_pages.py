"""Capture specific pages for visual review."""
import asyncio
import os
import sys

async def main():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "-q"])
        from playwright.async_api import async_playwright

    out_dir = "screenshots"
    os.makedirs(out_dir, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 900})

        # 1. Homepage - full page
        print("1. Homepage...")
        await page.goto("http://localhost:8000/", wait_until="networkidle", timeout=15000)
        await page.screenshot(path=f"{out_dir}/page1-homepage.png", full_page=True)
        print(f"   Saved {out_dir}/page1-homepage.png")

        # 2. Analysis page
        print("2. Analysis page...")
        await page.goto("http://localhost:8000/analysis/task-1741240234?q=蓝牙耳机", wait_until="networkidle", timeout=15000)
        await page.screenshot(path=f"{out_dir}/page2-analysis.png", full_page=True)
        print(f"   Saved {out_dir}/page2-analysis.png")

        # 3. Report page
        print("3. Report page...")
        await page.goto("http://localhost:8000/report/task-1741240234?q=蓝牙耳机", wait_until="networkidle", timeout=15000)
        await page.screenshot(path=f"{out_dir}/page3-report.png", full_page=True)
        print(f"   Saved {out_dir}/page3-report.png")

        await browser.close()
        print("\nDone.")

if __name__ == "__main__":
    asyncio.run(main())
