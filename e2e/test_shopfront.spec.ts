"""
ShopSight E2E 测试 (Playwright)

运行方式：
    playwright test e2e/ -g "test_name"
    playwright test e2e/ --reporter=html
"""

import { test, expect } from '@playwright/test';

// 测试配置
test.describe.configure({ mode: 'parallel' });
// 全局超时
test.setTimeout(60000);

test.describe('ShopSight E2E 测试', () => {

  // 首页测试
  test.describe('首页', () => {
    test.beforeEach(async ({ page }) => {
      await page.goto('/');
    });

    test('应该正确加载首页', async ({ page }) => {
      await expect(page.locator('.main-title')).toContainText('输入商品关键词');
      await expect(page.locator('.cta-btn')).toContainText('开始分析');
    });

    test('应该显示系统状态', async ({ page }) => {
      await expect(page.locator('.dashboard-wrapper')).toBeVisible();
    });

    test('应该可以查看历史记录', async ({ page }) => {
      await expect(page.locator('.history-panel')).toBeVisible();
    });
  });

  // 分析流程测试
  test.describe('分析流程', () => {
    test('应该可以启动新分析', async ({ page }) => {
      await page.goto('/');
      await page.click('.cta-btn');
      await expect(page.url()).toContain('/start');
    });

    test('应该显示分析进度', async ({ page }) => {
      await page.goto('/analysis/test-123?q=筋膜枪');
      await expect(page.locator('.top-status')).toBeVisible();
      await expect(page.locator('.agent-grid')).toBeVisible();
    });

    test('应该正确处理 Agent 状态', async ({ page }) => {
      await page.goto('/analysis/test-123?q=筋膜枪');
      await expect(page.locator('.agent-card').first()).toBeVisible();
    });

    test('应该显示 RAG 状态', async ({ page }) => {
      await page.goto('/analysis/test-123?q=筋膜枪');
      await expect(page.locator('.rag-panel')).toBeVisible();
    });
  });

  // 报告页面测试
  test.describe('报告页面', () => {
    test('应该显示分析报告', async ({ page }) => {
      await page.goto('/report/test-123?q=筋膜枪');
      await expect(page.locator('.report-heading')).toBeVisible();
    });

    test('应该有导出功能', async ({ page }) => {
      await page.goto('/report/test-123?q=筋膜枪');
      await expect(page.locator('.export-dropdown')).toBeVisible();
    });

    test('应该有重新分析按钮', async ({ page }) => {
      await page.goto('/report/test-123?q=筋膜枪');
      await expect(page.getByText('重新分析')).toBeVisible();
    });

    test('应该有打印功能', async ({ page }) => {
      await page.goto('/report/test-123?q=筋膜枪');
      await expect(page.getByText('打印')).toBeVisible();
    });
  });

  // 取消功能测试
  test.describe('取消分析', () => {
    test('应该显示取消按钮', async ({ page }) => {
      await page.goto('/analysis/test-123?q=筋膜枪');
      await expect(page.locator('.cancel-btn')).toBeVisible();
    });
  });

  // 设置页面测试
  test.describe('设置页面', () => {
    test('应该可以访问设置页面', async ({ page }) => {
      await page.goto('/settings');
      await expect(page.locator('.settings-panel')).toBeVisible();
    });
  });

});
