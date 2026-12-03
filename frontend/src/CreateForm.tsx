import { useEffect, useMemo, useRef, useState } from 'react'
import { createExperiment, validateSequences } from './api'
import type { Analysis, ExperimentDetail } from './api'
import { PREVIEW_DEBOUNCE_MS, REQUIRED_SEQUENCE_COUNT } from './constants'
import { formatViolations } from './errorDisplay'
import { createLatestOnly } from './latestOnly'
import type { InputLine } from './parseInput'
import { countTextLines, parseSequenceInput } from './parseInput'
import { SequencePreview } from './SequencePreview'

interface CreateFormProps {
  onCreated: (experiment: ExperimentDetail) => void
  onDuplicate: (existingId: string) => void
}

// The preview keeps the lines it was made from, so its labels stay correct while the user types on.
interface PreviewState { analysis: Analysis; lines: InputLine[] }

export function CreateForm({ onCreated, onDuplicate }: CreateFormProps) {
  const [name, setName] = useState('')
  const [sequencesText, setSequencesText] = useState('')
  const [preview, setPreview] = useState<PreviewState | null>(null)
  const [previewFailure, setPreviewFailure] = useState<string[]>([])
  const [submitMessages, setSubmitMessages] = useState<string[]>([])
  const [isCreating, setIsCreating] = useState(false)
  // A ref changes at once. State would let a fast double click pass before the next render.
  const createInProgress = useRef(false)
  const [latestOnly] = useState(createLatestOnly)

  const lines = useMemo(() => parseSequenceInput(sequencesText), [sequencesText])
  const gutterNumbers = useMemo(
    () => Array.from({ length: countTextLines(sequencesText) }, (_, index) => index + 1).join('\n'),
    [sequencesText],
  )
  const gutter = useRef<HTMLPreElement>(null)

  useEffect(() => {
    // With no lines there is nothing to check. handleSequencesChange clears the old preview.
    if (lines.length === 0) return
    // The cleanup does not cancel a request that is in flight. It makes the code ignore that result when the user types on or the form clears.
    let cancelled = false
    const timer = setTimeout(async () => {
      const result = await latestOnly.run(signal => validateSequences(lines.map(line => line.text), signal))
      if (cancelled || !result) return
      if (result.ok) {
        setPreview({ analysis: result.value, lines })
        setPreviewFailure([])
      } else {
        setPreview(null)
        setPreviewFailure(formatViolations(result.errors, lines))
      }
    }, PREVIEW_DEBOUNCE_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [lines, latestOnly])

  function handleSequencesChange(text: string) {
    setSequencesText(text)
    if (parseSequenceInput(text).length === 0) {
      setPreview(null)
      setPreviewFailure([])
    }
  }

  const canCreate = name.trim() !== '' && lines.length === REQUIRED_SEQUENCE_COUNT && !isCreating

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!canCreate || createInProgress.current) return
    createInProgress.current = true
    setIsCreating(true)
    setSubmitMessages([])
    try {
      const result = await createExperiment(name, lines.map(line => line.text))
      if (result.ok) {
        setName('')
        setSequencesText('')
        setPreview(null)
        setPreviewFailure([])
        onCreated(result.value)
        return
      }
      setSubmitMessages(formatViolations(result.errors, lines))
      const duplicate = result.status === 409 && result.errors.find(error => error.rule === 'duplicate_name')
      const existing = duplicate ? (duplicate.details?.existing as { id?: string } | undefined) : undefined
      if (existing?.id) onDuplicate(existing.id)
    } finally {
      createInProgress.current = false
      setIsCreating(false)
    }
  }

  const previewMessages = preview ? formatViolations(preview.analysis.errors, preview.lines) : previewFailure

  return (
    <form className="create-form" onSubmit={handleSubmit}>
      <h2>New experiment</h2>
      <label htmlFor="experiment-name">Name</label>
      <input
        id="experiment-name"
        type="text"
        value={name}
        // A successful create clears the form, so edits made during the request would be lost.
        readOnly={isCreating}
        onChange={event => setName(event.target.value)}
      />
      <label htmlFor="experiment-sequences">Sequences (one per line)</label>
      <div className="sequences-box">
        {/* Errors name text-box lines ("Line 6: ..."), so the user must see the line numbers. */}
        <div className="line-gutter" aria-hidden="true">
          <pre ref={gutter}>{gutterNumbers}</pre>
        </div>
        <textarea
          id="experiment-sequences"
          className="sequences-input"
          rows={10}
          // A wrapped line would move the numbers out of line with the text.
          wrap="off"
          spellCheck={false}
          value={sequencesText}
          readOnly={isCreating}
          onChange={event => handleSequencesChange(event.target.value)}
          onScroll={event => {
            if (gutter.current) gutter.current.scrollTop = event.currentTarget.scrollTop
          }}
        />
      </div>
      <p className="sequence-count">{lines.length} of {REQUIRED_SEQUENCE_COUNT} sequences</p>
      {preview && (
        <SequencePreview analysis={preview.analysis} lineNumbers={preview.lines.map(line => line.lineNumber)} />
      )}
      {previewMessages.length > 0 && (
        <ul className="messages">
          {previewMessages.map((message, index) => <li key={index}>{message}</li>)}
        </ul>
      )}
      {submitMessages.length > 0 && (
        <div role="alert" className="messages submit-errors">
          {submitMessages.map((message, index) => <p key={index}>{message}</p>)}
        </div>
      )}
      <button type="submit" disabled={!canCreate}>Create</button>
    </form>
  )
}
