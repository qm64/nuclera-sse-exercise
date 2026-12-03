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
