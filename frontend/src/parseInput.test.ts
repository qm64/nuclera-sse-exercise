import { expect, it } from 'vitest'
import { parseSequenceInput } from './parseInput'

it('D5 splits on LF, CRLF and CR', () => {
  expect(parseSequenceInput('AAA\nBBB\r\nCCC\rDDD').map(l => l.text)).toEqual(['AAA', 'BBB', 'CCC', 'DDD'])
})
it('D5 drops blank lines and keeps text-box line numbers', () => {
  expect(parseSequenceInput('AAA\n\n  \nBBB\n')).toEqual([{ text: 'AAA', lineNumber: 1 }, { text: 'BBB', lineNumber: 4 }])
})
it('D5 leaves normalisation to the backend', () => {
  expect(parseSequenceInput(' aaa ')[0].text).toBe(' aaa ')
})
