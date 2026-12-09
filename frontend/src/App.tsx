import { Suspense, lazy, useEffect, useState } from 'react'
import { type AnalyzeResponse, type Health, api } from './api/client'
import { AnalyzeForm } from './components/AnalyzeForm'
import { MoodResultCard } from './components/MoodResultCard'

// Recharts is large; only load it when the timeline tab is opened.
const TimelineView = lazy(() =>
  import('./components/TimelineView').then((m) => ({ default: m.TimelineView })),
)

type Tab = 'analyze' | 'timeline'

export default function App() {
  const [tab, setTab] = useState<Tab>('analyze')
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState(false)
  const [result, setResult] = useState<AnalyzeResponse | null>(null)
  const [personId, setPersonId] = useState<number | null>(null)

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch(() => setHealthError(true))
  }, [])

  function openTimeline(id: number) {
    setPersonId(id)
    setTab('timeline')
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>🧭 Mood Predictor</h1>
        <nav className="tabs">
          <button className={tab === 'analyze' ? 'active' : ''} onClick={() => setTab('analyze')}>
            Analyze
          </button>
          <button className={tab === 'timeline' ? 'active' : ''} onClick={() => setTab('timeline')}>
            Timeline
          </button>
        </nav>
      </header>

      {healthError && (
        <p className="error" role="alert">
          Can't reach the backend. Is it running on port 8000?
        </p>
      )}

      {tab === 'analyze' ? (
        <main className="analyze-layout">
          <AnalyzeForm
            audioEnabled={health?.audio_enabled ?? false}
            llmEnabled={health?.llm_enabled ?? false}
            onResult={setResult}
          />
          <div className="results">
            {result?.skipped.length ? (
              <p className="muted">Skipped (not enough text): {result.skipped.join(', ')}</p>
            ) : null}
            {result?.analyses.map((a) => (
              <MoodResultCard key={a.id} analysis={a} onViewTimeline={openTimeline} />
            ))}
          </div>
        </main>
      ) : (
        <main>
          <Suspense fallback={<p className="muted">Loading timeline…</p>}>
            <TimelineView personId={personId} onSelectPerson={setPersonId} />
          </Suspense>
        </main>
      )}

      <footer className="disclaimer">
        Mood estimates come from AI models reading tone. They can be wrong and are not a
        psychological or medical assessment. Only analyze messages you have permission to use.
      </footer>
    </div>
  )
}
