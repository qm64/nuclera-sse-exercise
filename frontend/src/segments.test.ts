import { expect, it } from 'vitest'
import { splitSequence } from './segments'

it('D9 splits a sequence into its three parts', () => {
  expect(splitSequence({ number: 1, sequence: 'ACDEFGHRSTVWKLMNPQ', middle_start: 7, middle_length: 5 }))
    .toEqual({ prefix: 'ACDEFGH', middle: 'RSTVW', postfix: 'KLMNPQ' })
})
it('C3 gives null when prefix and postfix overlap', () => {
  expect(splitSequence({ number: 1, sequence: 'ACDEF', middle_start: 5, middle_length: -5 })).toBeNull()
})
it('C3 marks prefix and postfix with an empty middle when they meet', () => {
  expect(splitSequence({ number: 1, sequence: 'ACDEFGHKLMNPQ', middle_start: 7, middle_length: 0 }))
    .toEqual({ prefix: 'ACDEFGH', middle: '', postfix: 'KLMNPQ' })
})
