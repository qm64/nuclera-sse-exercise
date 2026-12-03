export interface InputLine { text: string; lineNumber: number }

const LINE_BREAK = /\r\n|\r|\n/
// The characters of Python str.isspace() (D5). JS trim() differs: it removes U+FEFF,
// which the backend rejects, and keeps U+001C-U+001F and U+0085, which the backend strips.
// oxlint-disable-next-line no-control-regex
const BLANK_LINE = /^[\t\n\v\f\r\x1c-\x1f \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]*$/

// Blank lines are dropped, but line numbers still count them, so that
// error messages match the lines the user sees in the text box.
// The text stays unchanged because the backend normalises it.
export function parseSequenceInput(text: string): InputLine[] {
  return text
    .split(LINE_BREAK)
    .map((line, index) => ({ text: line, lineNumber: index + 1 }))
    .filter(line => !BLANK_LINE.test(line.text))
}

// The gutter numbers every line, blank lines too, so its numbers match the error messages.
export function countTextLines(text: string): number {
  return text.split(LINE_BREAK).length
}
