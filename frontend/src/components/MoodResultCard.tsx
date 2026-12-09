import { useState } from 'react'
import type { Analysis } from '../api/client'
import { MOOD_META, pct } from '../mood'
import { EmotionBars } from './EmotionBars'

interface Props {
  analysis: Analysis
  onViewTimeline?: (personId: number) => void
}

function valenceText(v: number) {
  if (v > 0.2) return 'Positive'
  if (v < -0.2) return 'Negative'
  return 'Neutral'
}

export function MoodResultCard({ analysis, onViewTimeline }: Props) {
  const r = analysis.result
  const meta = MOOD_META[r.mood]
  const [showDetails, setShowDetails] = useState(false)

  return (
    <article className="card result-card" style={{ borderTopColor: meta.color }}>
      <header className="result-header">
        <span className="mood-emoji" aria-hidden>
          {meta.emoji}
        </span>
        <div>
          <h3>
            {analysis.person_name}: <span style={{ color: meta.color }}>{r.mood_label}</span>
          </h3>
          <p className="muted">
            {pct(r.confidence)} confidence · {analysis.source_type} · sentiment{' '}
            {valenceText(r.valence)} ({r.valence.toFixed(2)})
          </p>
        </div>
      </header>

      <p className="explanation">
        {r.explanation.text}
        <span className="badge">
          {r.explanation.source === 'llm' ? 'AI explanation' : 'Summary'}
        </span>
      </p>

      <div className="bars-grid">
        <EmotionBars emotions={r.emotions} title="Overall" />
        {r.voice_emotions && (
          <EmotionBars
            emotions={r.voice_emotions}
            title={`Voice tone ${r.voice_agrees ? '(matches words)' : '(differs from words)'}`}
          />
        )}
      </div>

      {r.highlights.length > 0 && (
        <div>
          <h4>Strongest cues</h4>
          <ul className="highlights">
            {r.highlights.map((h, i) => (
              <li key={i} style={{ borderLeftColor: MOOD_META[h.emotion].color }}>
                “{h.text}”{' '}
                <span className="muted">
                  {MOOD_META[h.emotion].label} {pct(h.score)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="row">
        <button type="button" className="link" onClick={() => setShowDetails((s) => !s)}>
          {showDetails ? 'Hide' : 'Show'} sentence-by-sentence breakdown
        </button>
        {onViewTimeline && (
          <button
            type="button"
            className="link"
            onClick={() => onViewTimeline(analysis.person_id)}
          >
            View {analysis.person_name}'s timeline →
          </button>
        )}
      </div>

      {showDetails && (
        <table className="segments">
          <thead>
            <tr>
              <th>Sentence</th>
              <th>Emotion</th>
              <th>Sentiment</th>
            </tr>
          </thead>
          <tbody>
            {r.segments.map((s, i) => (
              <tr key={i}>
                <td>{s.text}</td>
                <td>
                  {MOOD_META[s.emotion].emoji} {MOOD_META[s.emotion].label} {pct(s.score)}
                </td>
                <td>{s.valence.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  )
}
