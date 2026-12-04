import { expect, it } from 'vitest'
import { countTextLines, parseSequenceInput } from './parseInput'

it('D5 splits on LF, CRLF and CR', () => {
  expect(parseSequenceInput('AAA\nBBB\r\nCCC\rDDD').map(l => l.text)).toEqual(['AAA', 'BBB', 'CCC', 'DDD'])
})
it('D5 drops blank lines and keeps text-box line numbers', () => {
  expect(parseSequenceInput('AAA\n\n  \nBBB\n')).toEqual([{ text: 'AAA', lineNumber: 1 }, { text: 'BBB', lineNumber: 4 }])
})
it('D5 leaves normalisation to the backend', () => {
  expect(parseSequenceInput(' aaa ')[0].text).toBe(' aaa ')
})
it('D5 treats as blank exactly the characters of Python str.isspace()', () => {
  // The backend list: python3 -c "print([hex(i) for i in range(0x110000) if chr(i).isspace()])"
  const pythonWhitespace = '\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005'
    + '\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'
  for (const character of pythonWhitespace.replace(/[\n\r]/g, '')) {
    expect(parseSequenceInput(`AAA\n${character}`), `U+${character.codePointAt(0)?.toString(16)}`).toHaveLength(1)
  }
})
it('D5 keeps a line with only a byte order mark, so that the backend rejects it', () => {
  expect(parseSequenceInput('\ufeff')).toEqual([{ text: '\ufeff', lineNumber: 1 }])
})
it('D4 counts every text-box line for the line-number gutter, blank lines too', () => {
  expect(countTextLines('')).toBe(1)
  expect(countTextLines('AAA\n\nBBB')).toBe(3)
  expect(countTextLines('AAA\r\nBBB\rCCC\n')).toBe(4)
})
