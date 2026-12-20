import { test, expect } from '@playwright/test';

test('WorkSafe dashboard logs incident and runs PPE vision check', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'WorkSafe' })).toBeVisible();
  await expect(page.getByText('Risk Register & Corrective Actions')).toBeVisible();

  await page.getByRole('button', { name: 'Run PPE Camera Check' }).click();
  await expect(page.getByText('PPE check at Gate-South: COMPLIANT')).toBeVisible();

  await page.getByRole('button', { name: 'Log Incident' }).click();
  await expect(page.getByText('Incident logged for Foundry Floor 2.')).toBeVisible();
});
