"""Capture screenshots for layout verification at localhost:8000.

1. Homepage
2. Analysis page (after typing 蓝牙耳机, clicking start, waiting ~15s)
3. Report page (after analysis completes, click through to report)
"""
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

        # ===== 1. Homepage =====
        print("1. Loading homepage...")
        await page.goto("http://localhost:8000/", wait_until="networkidle", timeout=15000)
        await page.screenshot(path=f"{out_dir}/01-homepage.png", full_page=True)
        print(f"   Saved {out_dir}/01-homepage.png")

        # ===== 2. Type, click start, wait for analysis =====
        print("2. Typing '蓝牙耳机' and clicking start...")
        await page.locator('input.code-input').fill("蓝牙耳机")
        await page.locator('button.start-btn').click()

        print("   Waiting for analysis page...")
        await page.wait_for_url("**/analysis/**", timeout=10000)
        await page.wait_for_load_state("networkidle")

        print("   Waiting ~15 seconds for analysis to complete...")
        await asyncio.sleep(15)

        # Screenshot analysis page (graph + work panel)
        await page.screenshot(path=f"{out_dir}/02-analysis-page.png", full_page=True)
        print(f"   Saved {out_dir}/02-analysis-page.png")

        # ===== 3. Navigate to report page =====
        # AnalysisView auto-redirects to Report on completion. If still on analysis,
        # wait for redirect. Otherwise look for report link/button.
        url = page.url
        if "/report/" in url:
            print("   Already on report page (auto-redirected)")
        else:
            # Wait for redirect to report (up to 30s more)
            try:
                await page.wait_for_url("**/report/**", timeout=30000)
            except Exception:
                pass

        url = page.url
        if "/report/" not in url:
            # Manual nav: get taskId from analysis URL
            if "/analysis/" in url:
                task_id = url.split("/analysis/")[-1].split("?")[0]
                report_url = f"http://localhost:8000/report/{task_id}?q=蓝牙耳机"
                print(f"   Navigating to report: {report_url}")
                await page.goto(report_url, wait_until="networkidle", timeout=10000)

        await asyncio.sleep(1)
        await page.screenshot(path=f"{out_dir}/03-report-page.png", full_page=True)
        print(f"   Saved {out_dir}/03-report-page.png")

        await browser.close()
        print("\nDone. Screenshots in", out_dir)

if __name__ == "__main__":
    asyncio.run(main())
