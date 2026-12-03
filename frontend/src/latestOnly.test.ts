import { expect, it } from 'vitest'
import { createLatestOnly } from './latestOnly'

it('ignores a result that a later call superseded', async () => {  // Review Focus 5
  const latest = createLatestOnly()
  let resolveFirst!: (value: string) => void
  const first = latest.run(() => new Promise<string>(resolve => { resolveFirst = resolve }))
  const second = latest.run(async () => 'second')
  resolveFirst('first')
  expect(await first).toBeUndefined()
  expect(await second).toBe('second')
})
it('aborts the signal of a superseded call', async () => {
  const latest = createLatestOnly()
  let firstSignal!: AbortSignal
  const first = latest.run(signal => { firstSignal = signal; return new Promise(() => {}) })
  void latest.run(async () => 'second')
  expect(firstSignal.aborted).toBe(true)
  void first
})
