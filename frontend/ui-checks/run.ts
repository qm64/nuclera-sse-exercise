// Runs the README user-interface checks in headless Chrome against a new container.
// Usage, in the frontend directory: npm run ui-checks
// Set CHROME_PATH to use a Chrome or Chromium that is not in the standard place.
import { execFileSync } from 'node:child_process'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import type { Browser, CDPSession, Page } from 'playwright-core'
import { CHECKS, SEQUENCES_COMMAND } from './checks.ts'
import type { CheckContext } from './checks.ts'

const REPO_ROOT = fileURLToPath(new URL('../..', import.meta.url))
const SCREENSHOTS = fileURLToPath(new URL('./screenshots/', import.meta.url))
const IMAGE = 'nuclera-exercise-ui-checks'
const STARTUP_LIMIT_MS = 30000

function docker(...args: string[]): string {
  return execFileSync('docker', args, { cwd: REPO_ROOT, encoding: 'utf8' }).trim()
}

async function waitForHealth(baseUrl: string) {
  const deadline = Date.now() + STARTUP_LIMIT_MS
  while (Date.now() < deadline) {
    try {
      if ((await fetch(`${baseUrl}/api/health`)).ok) return
    } catch {
      // The server is not listening yet.
    }
    await new Promise(resolve => setTimeout(resolve, 250))
  }
  throw new Error(`The application did not start within ${STARTUP_LIMIT_MS / 1000} seconds`)
}

async function main() {
  const sequences = execFileSync('sh', ['-c', SEQUENCES_COMMAND], { cwd: REPO_ROOT, encoding: 'utf8' }).trim()

  console.log(`Building the image ${IMAGE} ...`)
  docker('build', '-q', '-t', IMAGE, '.')
  // A new container for each run: check 1 needs an empty store, and check 5 needs the ID EXP-0001.
  const container = docker('run', '-d', '--rm', '-p', '127.0.0.1::8000', IMAGE)
  let browser: Browser | undefined
  try {
    const baseUrl = `http://${docker('port', container, '8000/tcp').split('\n')[0]}`
    await waitForHealth(baseUrl)
    console.log(`Application started at ${baseUrl}`)

    browser = await chromium.launch(
      process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' },
    )
    // Two contexts, like two windows that the developer tools throttle one at a time.
    const window1 = await (await browser.newContext({ viewport: { width: 1200, height: 900 } })).newPage()
    const window2 = await (await browser.newContext({ viewport: { width: 1200, height: 900 } })).newPage()
    const sessions = new Map<Page, CDPSession>()
    for (const page of [window1, window2]) {
      page.setDefaultTimeout(10000)
      const session = await page.context().newCDPSession(page)
      await session.send('Network.enable')
      sessions.set(page, session)
      await page.goto(baseUrl)
    }
    mkdirSync(SCREENSHOTS, { recursive: true })

    const context: CheckContext = {
      window1,
      window2,
      sequences,
      // The same setting as a custom latency profile in the Network panel.
      setLatency: async (page, latencyMs) => {
        await sessions.get(page)!.send('Network.emulateNetworkConditions', {
          offline: false, latency: latencyMs ?? 0, downloadThroughput: -1, uploadThroughput: -1,
        })
      },
      setOffline: (page, offline) => page.context().setOffline(offline),
      screenshot: async (page, name) => {
        await page.screenshot({ path: `${SCREENSHOTS}${name}.png`, fullPage: true })
      },
    }

    for (const check of CHECKS) {
      const started = Date.now()
      try {
        await check.run(context)
      } catch (error) {
        console.log(`FAIL ${check.number}. ${check.title}`)
        console.log(error instanceof Error ? error.message : error)
        await context.screenshot(window1, `failed-${String(check.number).padStart(2, '0')}`)
        console.log(`Screenshot: ${SCREENSHOTS}failed-${String(check.number).padStart(2, '0')}.png`)
        // Later checks use the experiments that earlier checks create.
        process.exitCode = 1
        return
      }
      console.log(`pass ${check.number}. ${check.title} (${((Date.now() - started) / 1000).toFixed(1)} s)`)
    }
    console.log(`All ${CHECKS.length} checks passed. Screenshots: ${SCREENSHOTS}`)
  } finally {
    await browser?.close()
    docker('stop', container)
  }
}

await main()
