"""Capture screenshots of localhost:8000 for layout verification.

Workflow:
1. Homepage screenshot
2. Type "蓝牙耳机", click start, wait ~15s for analysis
3. Screenshot analysis page (graph + work panel)
4. Wait for auto-redirect to report, screenshot report page
"""
import asyncio
import os
import sys

async def main():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("Installing playwright...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "-q"])
        from playwright.async_api import async_playwright

    out_dir = "screenshots"
    os.makedirs(out_dir, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 900})

        # ===== Step 1: Homepage =====
        print("1. Loading homepage...")
        await page.goto("http://localhost:8000/", wait_until="networkidle", timeout=15000)
        await page.screenshot(path=f"{out_dir}/01-homepage.png", full_page=True)
        print(f"   Saved {out_dir}/01-homepage.png")

        # ===== Step 2: Type in input and click start =====
        print("2. Typing '蓝牙耳机' and clicking start...")
        input_el = page.locator('input.code-input')
        await input_el.fill("蓝牙耳机")
        start_btn = page.locator('button.start-btn')
        await start_btn.click()

        # ===== Step 3: Wait for analysis page =====
        print("3. Waiting for analysis page...")
        await page.wait_for_url("**/analysis/**", timeout=10000)
        await page.wait_for_load_state("networkidle")

        # ===== Step 4: Wait 8s, capture analysis page (graph + work panel) =====
        # Screenshot before redirect (demo typically completes in 10-15s)
        print("4. Waiting 8 seconds, capturing analysis page (graph + work panel)...")
        await asyncio.sleep(8)
        if "/analysis/" in page.url:
            await page.screenshot(path=f"{out_dir}/02-analysis-page.png", full_page=True)
            print(f"   Saved {out_dir}/02-analysis-page.png")
        else:
            await page.screenshot(path=f"{out_dir}/02-analysis-page.png", full_page=True)
            print(f"   Saved {out_dir}/02-analysis-page.png (redirected early)")

        # ===== Step 5: Wait for report page (auto-redirect after "报告已生成") =====
        print("5. Waiting for report page (auto-redirect, max 25s)...")
        try:
            await page.wait_for_url("**/report/**", timeout=25000)
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(1)
            await page.screenshot(path=f"{out_dir}/03-report-page.png", full_page=True)
            print(f"   Saved {out_dir}/03-report-page.png")
        except Exception as e:
            print(f"   Report page not reached: {e}")
            if "/report/" not in page.url:
                url = page.url
                if "/analysis/" in url:
                    task_id = url.split("/analysis/")[-1].split("?")[0]
                    report_url = f"http://localhost:8000/report/{task_id}?q=蓝牙耳机"
                    print(f"   Navigating manually to report...")
                    await page.goto(report_url, wait_until="networkidle", timeout=10000)
                    await page.screenshot(path=f"{out_dir}/03-report-page.png", full_page=True)
                    print(f"   Saved {out_dir}/03-report-page.png")

        await browser.close()
        print("\nDone. Screenshots saved to", out_dir)

if __name__ == "__main__":
    asyncio.run(main())
