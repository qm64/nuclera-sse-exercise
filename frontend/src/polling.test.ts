import { describe, expect, it } from 'vitest'
import { shouldPollNow } from './polling'

describe('shouldPollNow', () => {
  it('d8_polls_while_the_page_is_visible', () => {
    expect(shouldPollNow('visible')).toBe(true)
  })

  it('d8_does_not_poll_while_the_page_is_hidden', () => {
    expect(shouldPollNow('hidden')).toBe(false)
  })
})
