import { expect, it, vi } from 'vitest'
import { createExperiment, listExperiments } from './api'

it('D6 returns the error list for a 409', async () => {
  const errors = [{ rule: 'duplicate_name', message: 'm' }]
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ errors }), { status: 409 })))
  expect(await createExperiment('n', [])).toEqual({ ok: false, status: 409, errors })
})
it('gives status 0 when the server cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
  const result = await listExperiments()
  expect(result.ok === false && result.status).toBe(0)
})
it('gives a timeout error, not an abort, when the server does not answer in time', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => { throw new DOMException('timed out', 'TimeoutError') }))
  const result = await listExperiments()
  expect(result.ok === false && result.errors[0].rule).toBe('timeout')
})
it('passes a signal with a time limit to fetch', async () => {
  const fetchMock = vi.fn(async (_path: string, _init?: RequestInit) => new Response('[]'))
  vi.stubGlobal('fetch', fetchMock)
  const callerSignal = new AbortController().signal
  await listExperiments(callerSignal)
  const signal = fetchMock.mock.calls[0][1]?.signal
  expect(signal).toBeInstanceOf(AbortSignal)
  expect(signal).not.toBe(callerSignal)
})
