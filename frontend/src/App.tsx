import { useState } from 'react'
import { CreateForm } from './CreateForm'
import { ExperimentDetail } from './ExperimentDetail'
import { ExperimentList } from './ExperimentList'

function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  // Each select loads the detail again, so a click on the same row retries a failed load.
  const [detailToken, setDetailToken] = useState(0)

  function select(id: string) {
    setSelectedId(id)
    setDetailToken(token => token + 1)
  }

  return (
    <main className="page">
      <CreateForm
        onCreated={experiment => {
          setRefreshToken(token => token + 1)
          select(experiment.id)
        }}
        onDuplicate={existingId => {
          // The existing experiment can be newer than the last poll, so the list must fetch too.
          setRefreshToken(token => token + 1)
          // The name matches this experiment, so show it to the user.
          select(existingId)
        }}
      />
      <div className="experiment-screens">
        <ExperimentList refreshToken={refreshToken} selectedId={selectedId} onSelect={select} />
        {selectedId && <ExperimentDetail id={selectedId} reloadToken={detailToken} />}
      </div>
    </main>
  )
}

export default App
