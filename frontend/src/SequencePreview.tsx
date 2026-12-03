import type { Analysis } from './api'
import { splitSequence } from './segments'

interface SequencePreviewProps {
  analysis: Analysis
  // Text-box line number of each sequence, in request order. Without it, rows show the sequence number.
  lineNumbers?: number[]
}

export function SequencePreview({ analysis, lineNumbers }: SequencePreviewProps) {
  return (
    <div className="sequence-preview">
      <p className="legend">
        <span className="part part-prefix">prefix</span>
        <span className="part part-middle">middle</span>
        <span className="part part-postfix">postfix</span>
      </p>
      <ol className="sequence-rows">
        {analysis.sequences.map(item => {
          const segments = splitSequence(item)
          const label = lineNumbers ? (lineNumbers[item.number - 1] ?? item.number) : item.number
          return (
            <li key={item.number} className="sequence-row">
              <span className="row-label">{label}</span>
              {segments ? (
                <code className="sequence-text">
                  <span className="part part-prefix" title="prefix">{segments.prefix}</span>
                  <span className="part part-middle" title="middle">{segments.middle}</span>
                  <span className="part part-postfix" title="postfix">{segments.postfix}</span>
                </code>
              ) : (
                <>
                  <code className="sequence-text">{item.sequence}</code>
                  <span className="overlap-note">prefix and postfix overlap</span>
                </>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
