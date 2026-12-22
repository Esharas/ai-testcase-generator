
const { test, expect } = require('@playwright/test');

test('Playwright integration is working', async ({ page }) => {
  await page.goto('https://playwright.dev/');

  await expect(
    page.getByRole('link', { name: 'Get started' })
  ).toBeVisible();
});
