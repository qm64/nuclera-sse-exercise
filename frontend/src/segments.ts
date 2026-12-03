import type { SequenceAnalysis } from './api'

export interface Segments { prefix: string; middle: string; postfix: string }

// A negative middle length means the prefix and postfix overlap, so no split marks them both.
// At 0 they meet: the split is still correct, with an empty middle.
export function splitSequence(analysis: SequenceAnalysis): Segments | null {
  const { sequence, middle_start, middle_length } = analysis
  if (middle_length < 0) return null
  const middleEnd = middle_start + middle_length
  return {
    prefix: sequence.slice(0, middle_start),
    middle: sequence.slice(middle_start, middleEnd),
    postfix: sequence.slice(middleEnd),
  }
}
