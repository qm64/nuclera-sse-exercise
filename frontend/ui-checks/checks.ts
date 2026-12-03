// The user-interface checks from the README section "User-interface checks", for headless Chrome.
// The README list is the specification. Each check here has the same number and title, and its
// comments repeat the README steps, so that a reviewer can compare the two. sync.test.ts compares
// the numbers and titles.
import assert from 'node:assert/strict'
import type { Page, Response } from 'playwright-core'

// The same command as README set-up step 2, so that both ways use the same 20 sequences.
export const SEQUENCES_COMMAND =
  `python3 -c "import sys; sys.path.insert(0, 'backend'); from tests.sequence_sets import ACCEPT_SET; print('\\n'.join(ACCEPT_SET))"`

export interface CheckContext {
  window1: Page
  window2: Page
  // The 20 valid sequences, one per line.
  sequences: string
  // null sets "No throttling".
  setLatency: (page: Page, latencyMs: number | null) => Promise<void>
  setOffline: (page: Page, offline: boolean) => Promise<void>
  screenshot: (page: Page, name: string) => Promise<void>
}

export interface Check {
  number: number
  title: string
  run: (context: CheckContext) => Promise<void>
}

// The poll interval of the list (POLL_INTERVAL_MS) and the request time limit (REQUEST_TIMEOUT_MS).
const POLL_MS = 5000
const REQUEST_LIMIT_MS = 10000
// A request takes some time after the poll starts it, so a wait for "within N seconds" allows this much more.
const REQUEST_ALLOWANCE_MS = 1000

const sequencesBox = (page: Page) => page.locator('#experiment-sequences')
const nameBox = (page: Page) => page.locator('#experiment-name')
const createButton = (page: Page) => page.getByRole('button', { name: 'Create', exact: true })
const previewMessages = (page: Page) => page.locator('.create-form ul.messages li')
const previewRows = (page: Page) => page.locator('.create-form .sequence-row')
const submitAlert = (page: Page) => page.locator('.create-form [role=alert]')
const listRows = (page: Page) => page.locator('.experiment-list tbody tr')
const listRow = (page: Page, name: string) => listRows(page).filter({ has: page.getByRole('cell', { name, exact: true }) })
const listAlert = (page: Page) => page.locator('.experiment-list [role=alert]')
const detail = (page: Page) => page.locator('.experiment-detail')
const idButton = (page: Page, id: string) => page.locator('.experiment-list').getByRole('button', { name: id, exact: true })

// "Reset the sequences": replace all text in the box with the 20 valid sequences.
async function resetSequences(page: Page, sequences: string) {
  await sequencesBox(page).fill(sequences)
  await waitForPreview(page)
}

// "Select all text in the "Name" box, then enter ...".
async function enterName(page: Page, name: string) {
  await nameBox(page).fill(name)
}

// The preview calls the API after a pause in typing; wait for its rows or its messages.
async function waitForPreview(page: Page) {
  await page.locator('.create-form .sequence-row, .create-form ul.messages').first().waitFor()
}

async function create(page: Page, name: string) {
  await createButton(page).click()
  await listRow(page, name).waitFor()
}

function apiPath(response: Response) {
  return `${response.request().method()} ${new URL(response.url()).pathname}`
}

function withMiddleReplaced(sequences: string, lineIndex: number, replacement: string) {
  const lines = sequences.split('\n')
  lines[lineIndex] = replacement
  return lines.join('\n')
}

export const CHECKS: Check[] = [
  {
    number: 1,
    title: 'Empty list',
    // Before the first create, the list shows "No experiments yet".
    async run({ window1 }) {
      await window1.locator('.experiment-list').getByText('No experiments yet').waitFor()
    },
  },
  {
    number: 2,
    title: 'Valid preview',
    // After you paste the 20 sequences, the count shows "20 of 20 sequences". The preview shows no errors and marks the parts.
    async run({ window1, sequences }) {
      await resetSequences(window1, sequences)
      assert.equal(await window1.locator('.sequence-count').textContent(), '20 of 20 sequences')
      await previewRows(window1).nth(19).waitFor()
      assert.equal(await previewRows(window1).count(), 20)
      assert.equal(await previewMessages(window1).count(), 0)
      for (const part of ['prefix', 'middle', 'postfix']) {
        assert.equal(await window1.locator(`.create-form .sequence-row .part-${part}`).count(), 20, part)
      }
    },
  },
  {
    number: 3,
    title: 'Line numbers in errors',
    // Add a blank line before the fifth sequence. In the fifth sequence, replace the 9th character with 1.
    async run({ window1, sequences, screenshot }) {
      const lines = sequences.split('\n')
      lines[4] = lines[4].slice(0, 8) + '1' + lines[4].slice(9)
      lines.splice(4, 0, '')
      await sequencesBox(window1).fill(lines.join('\n'))
      // The only message is "Line 6: '1' at position 9 is not an allowed amino acid code".
      await previewMessages(window1).first().waitFor()
      assert.deepEqual(await previewMessages(window1).allTextContents(), [
        "Line 6: '1' at position 9 is not an allowed amino acid code",
      ])
      // The count still shows "20 of 20 sequences", because blank lines are not sequences.
      assert.equal(await window1.locator('.sequence-count').textContent(), '20 of 20 sequences')
      // The gutter numbers every line. Number 6 is next to line 6 when the gutter and the box have
      // the same line height, font, and top padding, and the same scroll position.
      const layout = await window1.evaluate(() => {
        const box = document.querySelector<HTMLTextAreaElement>('#experiment-sequences')!
        const numbers = document.querySelector<HTMLPreElement>('.line-gutter pre')!
        const style = (element: Element) => {
          const s = getComputedStyle(element)
          return [s.lineHeight, s.fontSize, s.fontFamily, s.paddingTop].join(' | ')
        }
        return {
          numbers: numbers.textContent!.split('\n'),
          lines: box.value.split('\n').length,
          boxStyle: style(box),
          numberStyle: style(numbers),
          lineHeight: parseFloat(getComputedStyle(box).lineHeight),
          boxHeight: box.clientHeight,
        }
      })
      assert.deepEqual(layout.numbers, Array.from({ length: layout.lines }, (_, index) => String(index + 1)))
      assert.equal(layout.numberStyle, layout.boxStyle)
      // The box stays 10 lines high and does not grow to fit all lines.
      assert.ok(layout.boxHeight < 11 * layout.lineHeight, `box is ${layout.boxHeight}px high`)
      // Scroll to the end of the box: the gutter scrolls with it.
      await sequencesBox(window1).evaluate(box => { box.scrollTop = box.scrollHeight })
      await window1.waitForFunction(() => {
        const box = document.querySelector('#experiment-sequences')!
        return box.scrollTop > 0 && document.querySelector('.line-gutter pre')!.scrollTop === box.scrollTop
      })
      await screenshot(window1, '03-line-numbers')
    },
  },
  {
    number: 4,
    title: 'Create',
    // Reset the sequences. Enter the name Run A and click "Create". The experiment is created and both inputs clear.
    async run({ window1, sequences }) {
      await resetSequences(window1, sequences)
      await enterName(window1, 'Run A')
      await create(window1, 'Run A')
      assert.equal(await nameBox(window1).inputValue(), '')
      assert.equal(await sequencesBox(window1).inputValue(), '')
    },
  },
  {
    number: 5,
    title: 'Duplicate name, other case',
    // Reset the sequences. Enter run a and click "Create". The message says that the name matches
    // EXP-0001, and the list selects that experiment.
    async run({ window1, sequences }) {
      await resetSequences(window1, sequences)
      await enterName(window1, 'run a')
      await createButton(window1).click()
      await submitAlert(window1).getByText('matches existing experiment EXP-0001').waitFor()
      await window1.locator('.experiment-list .selected-row').getByText('EXP-0001', { exact: true }).waitFor()
    },
  },
  {
    number: 6,
    title: 'One request for a double-click',
    // Reset the sequences. Enter Run B. Double-click "Create". The Network panel shows one POST to
    // experiments, with status 201. The list shows Run B one time.
    async run({ window1, sequences }) {
      const creates: number[] = []
      const record = (response: Response) => {
        if (apiPath(response) === 'POST /api/experiments') creates.push(response.status())
      }
      window1.on('response', record)
      try {
        await resetSequences(window1, sequences)
        await enterName(window1, 'Run B')
        await createButton(window1).dblclick()
        await listRow(window1, 'Run B').waitFor()
        // A second request, if there were one, would arrive in this time.
        await window1.waitForTimeout(1000)
      } finally {
        window1.off('response', record)
      }
      assert.deepEqual(creates, [201])
      assert.equal(await listRow(window1, 'Run B').count(), 1)
    },
  },
  {
    number: 7,
    title: 'Name too long',
    // Reset the sequences. Paste a name of 101 characters. The field keeps all of it. Click "Create".
    // The message says "Name is 101 characters; maximum is 100".
    async run({ window1, sequences }) {
      await resetSequences(window1, sequences)
      await enterName(window1, 'A'.repeat(101))
      assert.equal((await nameBox(window1).inputValue()).length, 101)
      await createButton(window1).click()
      await submitAlert(window1).getByText('Name is 101 characters; maximum is 100').waitFor()
    },
  },
  {
    number: 8,
    title: 'Other window updates',
    // Reset the sequences. Enter Run C. Click "Create" in window 1. Window 2 shows the experiment within 5 seconds.
    async run({ window1, window2, sequences }) {
      await resetSequences(window1, sequences)
      await enterName(window1, 'Run C')
      await create(window1, 'Run C')
      await listRow(window2, 'Run C').waitFor({ timeout: POLL_MS + REQUEST_ALLOWANCE_MS })
    },
  },
  {
    number: 9,
    title: 'Detail view',
    // Click EXP-0001 in the list. The detail view shows 20 sequences with the prefix, middle, and postfix marked.
    async run({ window1 }) {
      await idButton(window1, 'EXP-0001').click()
      await detail(window1).getByRole('heading', { name: 'EXP-0001' }).waitFor()
      assert.equal(await detail(window1).locator('.sequence-row').count(), 20)
      for (const part of ['prefix', 'middle', 'postfix']) {
        assert.equal(await detail(window1).locator(`.sequence-row .part-${part}`).count(), 20, part)
      }
    },
  },
  {
    number: 10,
    title: 'Name shown as text',
    // Reset the sequences. Enter <b>x</b>. Click "Create". The list shows those characters as text, not as bold text.
    async run({ window1, sequences, screenshot }) {
      await resetSequences(window1, sequences)
      await enterName(window1, '<b>x</b>')
      await create(window1, '<b>x</b>')
      assert.equal(await window1.locator('.experiment-list b').count(), 0)
      await screenshot(window1, '10-name-as-text')
    },
  },
  {
    number: 11,
    title: 'No middle section',
    // Reset the sequences. Replace the fifth line with ACDEFGHKLMNPQ. In the preview, row 5 marks the
    // prefix and the postfix and does not say "overlap". A message starts with "Line 5: There is no middle section".
    async run({ window1, sequences, screenshot }) {
      await sequencesBox(window1).fill(withMiddleReplaced(sequences, 4, 'ACDEFGHKLMNPQ'))
      await previewMessages(window1).first().waitFor()
      const messages = await previewMessages(window1).allTextContents()
      assert.ok(messages.some(message => message.startsWith('Line 5: There is no middle section')), messages.join('\n'))
      const row5 = previewRows(window1).nth(4)
      assert.equal(await row5.locator('.part-prefix').textContent(), 'ACDEFGH')
      assert.equal(await row5.locator('.part-middle').textContent(), '')
      assert.equal(await row5.locator('.part-postfix').textContent(), 'KLMNPQ')
      assert.equal(await window1.locator('.create-form .overlap-note').count(), 0)
      await screenshot(window1, '11-no-middle')
    },
  },
  {
    number: 12,
    title: 'List refresh after a duplicate name',
    // Reset the sequences. Enter RUN A. Click "Create". The 2 requests after the 409 are the list
    // (GET experiments) and the detail (GET EXP-0001). A poll never asks for EXP-0001.
    async run({ window1, sequences }) {
      const responses: { path: string; status: number; at: number }[] = []
      const record = (response: Response) => {
        if (response.url().includes('/api/experiments')) responses.push({ path: apiPath(response), status: response.status(), at: Date.now() })
      }
      window1.on('response', record)
      try {
        await resetSequences(window1, sequences)
        await enterName(window1, 'RUN A')
        await createButton(window1).click()
        await submitAlert(window1).getByText('matches existing experiment EXP-0001').waitFor()
        await window1.waitForTimeout(1000)
      } finally {
        window1.off('response', record)
      }
      const conflict = responses.findIndex(response => response.status === 409)
      assert.ok(conflict >= 0, 'no 409 response')
      // "At once": well before the next 5-second poll.
      const next = responses.slice(conflict + 1).filter(response => response.at - responses[conflict].at < 1000)
      const paths = next.map(response => `${response.path} ${response.status}`)
      assert.ok(paths.includes('GET /api/experiments 200'), paths.join(', '))
      assert.ok(paths.includes('GET /api/experiments/EXP-0001 200'), paths.join(', '))
    },
  },
  {
    number: 13,
    title: 'Detail retry after offline',
    // Click EXP-0001. Set "Offline". Click EXP-0002: the detail view shows "Cannot reach the server".
    // Set "No throttling". Click EXP-0002 again: the detail view shows the experiment.
    async run({ window1, setOffline }) {
      await idButton(window1, 'EXP-0001').click()
      await detail(window1).getByRole('heading', { name: 'EXP-0001' }).waitFor()
      await setOffline(window1, true)
      try {
        await idButton(window1, 'EXP-0002').click()
        await detail(window1).getByRole('alert').getByText('Cannot reach the server').waitFor()
      } finally {
        await setOffline(window1, false)
      }
      await idButton(window1, 'EXP-0002').click()
      await detail(window1).getByRole('heading', { name: 'EXP-0002' }).waitFor()
      assert.equal(await detail(window1).locator('.sequence-row').count(), 20)
    },
  },
  {
    number: 14,
    title: 'Read-only form during create',
    // Reset the sequences. Enter Run D. Set a latency of 3,000 ms. Click "Create", then try to type in
    // the "Name" box before the answer comes: the text does not change. When the experiment is created, both inputs clear.
    async run({ window1, sequences, setLatency }) {
      await resetSequences(window1, sequences)
      await enterName(window1, 'Run D')
      await setLatency(window1, 3000)
      try {
        await createButton(window1).click()
        await nameBox(window1).click()
        await window1.keyboard.type('x')
        assert.equal(await nameBox(window1).inputValue(), 'Run D')
        await listRow(window1, 'Run D').waitFor({ timeout: 3 * 3000 + REQUEST_ALLOWANCE_MS })
      } finally {
        await setLatency(window1, null)
      }
      assert.equal(await nameBox(window1).inputValue(), '')
      assert.equal(await sequencesBox(window1).inputValue(), '')
    },
  },
  {
    number: 15,
    title: 'Slow list is not cancelled',
    // Set a latency of 7,000 ms. Wait 20 seconds. GET /api/experiments requests finish with status 200,
    // not cancelled. In the other window, create Run E: this window shows it within 20 seconds.
    async run({ window1, window2, sequences, setLatency }) {
      const finished: number[] = []
      let cancelled = 0
      const onResponse = (response: Response) => {
        if (apiPath(response) === 'GET /api/experiments') finished.push(response.status())
      }
      const onFailed = (request: { url: () => string }) => {
        if (new URL(request.url()).pathname === '/api/experiments') cancelled += 1
      }
      window1.on('response', onResponse)
      window1.on('requestfailed', onFailed)
      await setLatency(window1, 7000)
      try {
        await window1.waitForTimeout(20000)
        assert.ok(finished.length > 0 && finished.every(status => status === 200), `statuses: ${finished.join(', ')}`)
        assert.equal(cancelled, 0)
        await resetSequences(window2, sequences)
        await enterName(window2, 'Run E')
        await create(window2, 'Run E')
        await listRow(window1, 'Run E').waitFor({ timeout: 20000 })
        assert.equal(cancelled, 0)
      } finally {
        await setLatency(window1, null)
        window1.off('response', onResponse)
        window1.off('requestfailed', onFailed)
      }
    },
  },
  {
    number: 16,
    title: 'List time limit',
    // Set a latency of 11,000 ms. Click "Refresh". After 10 seconds, the list shows
    // "Could not refresh the list. The server did not answer within 10 seconds".
    async run({ window1, setLatency }) {
      await setLatency(window1, 11000)
      try {
        await window1.getByRole('button', { name: 'Refresh' }).click()
        await listAlert(window1)
          .getByText('Could not refresh the list. The server did not answer within 10 seconds')
          .waitFor({ timeout: REQUEST_LIMIT_MS + REQUEST_ALLOWANCE_MS })
      } finally {
        await setLatency(window1, null)
      }
    },
  },
]
