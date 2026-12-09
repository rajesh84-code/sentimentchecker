import type { Emotion } from '../api/client'
import { EMOTION_ORDER, MOOD_META, pct } from '../mood'

interface Props {
  emotions: Partial<Record<Emotion, number>>
  title?: string
}

export function EmotionBars({ emotions, title }: Props) {
  const keys = EMOTION_ORDER.filter((k) => emotions[k] !== undefined)
  return (
    <div className="emotion-bars">
      {title && <h4>{title}</h4>}
      {keys.map((k) => (
        <div key={k} className="bar-row">
          <span className="bar-label">
            {MOOD_META[k].emoji} {MOOD_META[k].label}
          </span>
          <div
            className="bar-track"
            role="meter"
            aria-label={MOOD_META[k].label}
            aria-valuenow={Math.round((emotions[k] ?? 0) * 100)}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="bar-fill"
              style={{ width: pct(emotions[k] ?? 0), background: MOOD_META[k].color }}
            />
          </div>
          <span className="bar-value">{pct(emotions[k] ?? 0)}</span>
        </div>
      ))}
    </div>
  )
}
