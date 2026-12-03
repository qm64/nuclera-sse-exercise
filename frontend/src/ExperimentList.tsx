import { useCallback, useEffect, useRef, useState } from 'react'
import { listExperiments } from './api'
import type { ExperimentSummary } from './api'
import { LIST_POLL_INTERVAL_MS } from './constants'
import { formatViolations } from './errorDisplay'
import { createLatestOnly } from './latestOnly'
import { shouldPollNow } from './polling'

interface ExperimentListProps {
  // A new value tells the list to fetch at once (for example after a create).
  refreshToken: number
  selectedId: string | null
  onSelect: (id: string) => void
}

export function ExperimentList({ refreshToken, selectedId, onSelect }: ExperimentListProps) {
  const [experiments, setExperiments] = useState<ExperimentSummary[] | null>(null)
  const [failure, setFailure] = useState<string[]>([])
  // Overlapping fetches (poll, focus and button) must not apply an old answer over a new one.
  const [latestOnly] = useState(createLatestOnly)
  const fetchesInFlight = useRef(0)

  const refresh = useCallback(async () => {
    fetchesInFlight.current += 1
    const result = await latestOnly.run(signal => listExperiments(signal)).finally(() => {
      fetchesInFlight.current -= 1
    })
    if (!result) return
    if (result.ok) {
      setExperiments(result.value)
      setFailure([])
    } else {
      // Keep the last list: an old list is more useful than an empty one.
      setFailure(formatViolations(result.errors))
    }
  }, [latestOnly])

  // A poll or focus event must not abort a fetch in flight: on a slow link each
  // fetch would abort the one before it, and the list would never update.
  const refreshInBackground = useCallback(() => {
    if (fetchesInFlight.current === 0) void refresh()
  }, [refresh])

  // Runs on mount and on each new refreshToken.
  useEffect(() => {
    // The state is set after the network answer, not during the effect.
    // oxlint-disable-next-line react/set-state-in-effect
    void refresh()
  }, [refresh, refreshToken])

  useEffect(() => {
    const timer = setInterval(() => {
      if (shouldPollNow(document.visibilityState)) refreshInBackground()
    }, LIST_POLL_INTERVAL_MS)
    const handleFocus = () => refreshInBackground()
    window.addEventListener('focus', handleFocus)
    return () => {
      clearInterval(timer)
      window.removeEventListener('focus', handleFocus)
    }
  }, [refreshInBackground])

  return (
    <section className="experiment-list">
      <div className="list-header">
        <h2>Experiments</h2>
        <button type="button" onClick={() => void refresh()}>Refresh</button>
      </div>
      {failure.length > 0 && (
        <p role="alert" className="messages">Could not refresh the list. {failure.join(' ')}</p>
      )}
      {experiments !== null && experiments.length === 0 && (
        <p>No experiments yet. Use the form to create the first one.</p>
      )}
      {experiments !== null && experiments.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Created</th>
              <th>Sequences</th>
            </tr>
          </thead>
          <tbody>
            {experiments.map(experiment => (
              <tr
                key={experiment.id}
                className={experiment.id === selectedId ? 'selected-row' : undefined}
                aria-selected={experiment.id === selectedId}
              >
                <td>
                  <button type="button" className="link-button" onClick={() => onSelect(experiment.id)}>
                    {experiment.id}
                  </button>
                </td>
                <td>{experiment.name}</td>
                <td>{new Date(experiment.created_at).toLocaleString()}</td>
                <td>{experiment.sequence_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
