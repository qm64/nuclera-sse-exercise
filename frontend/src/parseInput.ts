export interface InputLine { text: string; lineNumber: number }

const LINE_BREAK = /\r\n|\r|\n/

// Blank lines are dropped, but line numbers still count them, so that
// error messages match the lines the user sees in the text box.
// The text stays unchanged because the backend normalises it.
export function parseSequenceInput(text: string): InputLine[] {
  return text
    .split(LINE_BREAK)
    .map((line, index) => ({ text: line, lineNumber: index + 1 }))
    .filter(line => line.text.trim() !== '')
}
