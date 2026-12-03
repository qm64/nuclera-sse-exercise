import { useState } from 'react'
import { CreateForm } from './CreateForm'
import { ExperimentDetail } from './ExperimentDetail'
import { ExperimentList } from './ExperimentList'

function App() {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  return (
    <main className="page">
      <CreateForm
        onCreated={experiment => {
          setRefreshToken(token => token + 1)
          setSelectedId(experiment.id)
        }}
        // The name matches this experiment, so show it to the user.
        onDuplicate={setSelectedId}
      />
      <div className="experiment-screens">
        <ExperimentList refreshToken={refreshToken} selectedId={selectedId} onSelect={setSelectedId} />
        {selectedId && <ExperimentDetail id={selectedId} />}
      </div>
    </main>
  )
}

export default App
