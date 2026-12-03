import type { RuleViolation } from './api'
import type { InputLine } from './parseInput'

// Sequence numbers count the sequences sent (from 1). With the input lines,
// show the text-box line of each sequence, because that is what the user sees.
function describeLocation(sequenceNumbers: number[], lines?: InputLine[]): string {
  if (!lines) {
    return `${sequenceNumbers.length === 1 ? 'Sequence' : 'Sequences'} ${sequenceNumbers.join(', ')}`
  }
  const lineNumbers = sequenceNumbers.map(number => lines[number - 1]?.lineNumber ?? number)
  return `${lineNumbers.length === 1 ? 'Line' : 'Lines'} ${lineNumbers.join(', ')}`
}

export function formatViolations(violations: RuleViolation[], lines?: InputLine[]): string[] {
  return violations.map(violation => {
    const numbers = violation.sequence_numbers
    if (!numbers || numbers.length === 0) return violation.message
    return `${describeLocation(numbers, lines)}: ${violation.message}`
  })
}
