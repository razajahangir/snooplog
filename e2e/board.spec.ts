import { expect, test, type Page } from '@playwright/test'

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: /test user/ }).click()
  await expect(page.getByRole('button', { name: 'Account menu' })).toBeVisible()
}

test.describe.configure({ mode: 'serial' })

test('a card that was created and moved is still there after a reload', async ({ page }) => {
  await signIn(page)
  await page.getByRole('button', { name: 'New board' }).click()
  await page.getByLabel('Board name').fill('Road trip')
  await page.getByRole('button', { name: 'Create board' }).click()
  await expect(page).toHaveURL(/\/b\//)

  await page.getByRole('button', { name: 'New card' }).click()
  await page.getByLabel('Title').fill('Pack the car')
  await page.getByRole('button', { name: /^Add to/ }).click()
  const status = page.getByRole('combobox', { name: /^Status of/ })
  await expect(status).toBeVisible()

  const saved = page.waitForResponse((r) => r.url().endsWith('/move') && r.request().method() === 'POST')
  await status.selectOption({ label: 'In progress' })
  expect((await saved).ok()).toBe(true)

  await page.reload()
  await page.getByRole('tab', { name: /In progress/ }).click()
  await expect(page.getByText('Pack the car')).toBeVisible()
  await expect(status).toHaveValue('in_progress')
})

test('the privacy page opens without signing in', async ({ page }) => {
  await page.goto('/privacy')
  await expect(page.getByRole('heading', { name: 'Privacy' })).toBeVisible()
})

test('deleting the account removes its boards and signs out', async ({ page }) => {
  await signIn(page)
  await expect(page.getByRole('button', { name: /Road trip/ }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Account menu' }).click()
  await page.getByRole('button', { name: 'Delete account' }).click()
  await page.getByLabel('Your email').fill('dev@snooplog.local')
  await page.getByRole('button', { name: 'Delete forever' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()

  await signIn(page)
  await expect(page.getByText('Nothing to sniff yet')).toBeVisible()
})
