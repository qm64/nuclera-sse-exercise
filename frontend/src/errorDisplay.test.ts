import { expect, it } from 'vitest'
import { formatViolations } from './errorDisplay'

const lines = [{ text: 'A', lineNumber: 1 }, { text: 'B', lineNumber: 4 }]
const middle = { rule: 'middle_length', message: 'Middle section is 11 amino acids; must be 2-9' }
it('D4 shows text-box line numbers', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [2] }], lines)).toEqual(['Line 4: Middle section is 11 amino acids; must be 2-9'])
})
it('D4 joins several lines', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [1, 2] }], lines)[0]).toMatch(/^Lines 1, 4: /)
})
it('D4 uses sequence numbers when there are no lines', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [2] }])[0]).toMatch(/^Sequence 2: /)
})
it('D4 shows set-level errors without a number', () => {
  expect(formatViolations([{ rule: 'prefix_too_short', message: 'Longest common prefix' }], lines)).toEqual(['Longest common prefix'])
})
