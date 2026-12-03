import { useEffect, useState } from 'react'
import { getExperiment } from './api'
import type { ExperimentDetail as ExperimentDetailData } from './api'
import { formatViolations } from './errorDisplay'
import { createLatestOnly } from './latestOnly'
import { SequencePreview } from './SequencePreview'

interface ExperimentDetailProps {
  id: string
  // A new value loads the experiment again.
  reloadToken: number
}

// The state names the id it belongs to, so a result for an old id is never shown under a new id.
type DetailState =
  | { id: string; experiment: ExperimentDetailData }
  | { id: string; failure: string[] }

export function ExperimentDetail({ id, reloadToken }: ExperimentDetailProps) {
  const [state, setState] = useState<DetailState | null>(null)
  const [latestOnly] = useState(createLatestOnly)

  useEffect(() => {
    void latestOnly.run(signal => getExperiment(id, signal)).then(result => {
      if (!result) return
      setState(result.ok ? { id, experiment: result.value } : { id, failure: formatViolations(result.errors) })
    })
  }, [id, reloadToken, latestOnly])

  if (!state || state.id !== id) return <section className="experiment-detail"><p>Loading...</p></section>
  if ('failure' in state) {
    return (
      <section className="experiment-detail">
        <p role="alert" className="messages">{state.failure.join(' ')}</p>
      </section>
    )
  }
  const { experiment } = state
  return (
    <section className="experiment-detail">
      <h2>{experiment.id}</h2>
      <p className="experiment-name">{experiment.name}</p>
      <SequencePreview analysis={experiment.analysis} />
    </section>
  )
}
