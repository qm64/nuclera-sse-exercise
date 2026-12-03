import { CreateForm } from './CreateForm'

// The list and detail screens are added in the next tasks.
function App() {
  return (
    <main className="page">
      <CreateForm onCreated={() => {}} onDuplicate={() => {}} />
    </main>
  )
}

export default App
