import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig, devices } from '@playwright/test'

// Its own ports and a throwaway database, so it never touches a server you already have running.
const API = 'http://localhost:18000'
const WEB = 'http://localhost:15173'
const database = join(tmpdir(), `snooplog-e2e-${process.ppid}.db`)

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  use: { baseURL: WEB, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'uv run uvicorn app.main:create_app --factory --port 18000',
      cwd: 'server',
      url: `${API}/api/health`,
      env: {
        SECRET_KEY: 'e2e-only',
        DATABASE_URL: `file:${database}`,
        DATABASE_AUTH_TOKEN: '',
        FRONTEND_URL: WEB,
        COOKIE_SECURE: 'false',
        DEV_LOGIN: 'true',
        SENTRY_DSN: '',
      },
    },
    { command: 'npx vite --port 15173 --strictPort', url: WEB, env: { API_URL: API, VITE_SENTRY_DSN: '' } },
  ],
})
