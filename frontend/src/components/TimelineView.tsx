import { useEffect, useState } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { type Emotion, type Person, type Timeline, type TimelinePoint, api } from '../api/client'
import { MOOD_META, pct } from '../mood'

interface Props {
  personId: number | null
  onSelectPerson: (id: number | null) => void
}

const fmtDate = (iso: string) => new Date(iso).toLocaleString()

function MoodDot(props: { cx?: number; cy?: number; payload?: TimelinePoint }) {
  const { cx, cy, payload } = props
  if (cx === undefined || cy === undefined || !payload) return null
  return (
    <circle cx={cx} cy={cy} r={6} fill={MOOD_META[payload.mood].color} stroke="#fff" strokeWidth={2} />
  )
}

function PointTooltip({
  active,
  payload,
}: {
  active?: boolean
  payload?: readonly { payload: TimelinePoint }[]
}) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="tooltip">
      <strong>
        {MOOD_META[p.mood].emoji} {p.mood_label}
      </strong>{' '}
      ({pct(p.confidence)})
      <div className="muted">
        {fmtDate(p.occurred_at)} · {p.source_type}
      </div>
      <div className="tooltip-excerpt">
        {p.excerpt.slice(0, 140)}
        {p.excerpt.length > 140 ? '…' : ''}
      </div>
    </div>
  )
}

export function TimelineView({ personId, onSelectPerson }: Props) {
  const [people, setPeople] = useState<Person[]>([])
  const [loaded, setLoaded] = useState<Timeline | null>(null)
  const [error, setError] = useState<string | null>(null)
  const timeline = loaded && loaded.person.id === personId ? loaded : null

  useEffect(() => {
    api
      .people()
      .then(setPeople)
      .catch((e: Error) => setError(e.message))
  }, [])

  useEffect(() => {
    if (personId === null) return
    api
      .timeline(personId)
      .then(setLoaded)
      .catch((e: Error) => setError(e.message))
  }, [personId])

  async function remove() {
    if (!timeline || !confirm(`Delete ${timeline.person.name} and all their analyses?`)) return
    await api.deletePerson(timeline.person.id)
    setPeople((ps) => ps.filter((p) => p.id !== timeline.person.id))
    onSelectPerson(null)
  }

  const counts = timeline?.points.reduce<Partial<Record<Emotion, number>>>((acc, p) => {
    acc[p.mood] = (acc[p.mood] ?? 0) + 1
    return acc
  }, {})

  return (
    <section className="card">
      <div className="row">
        <label>
          Person
          <select
            value={personId ?? ''}
            onChange={(e) => onSelectPerson(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">Select a person…</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.analysis_count})
              </option>
            ))}
          </select>
        </label>
        {timeline && (
          <button type="button" className="danger" onClick={remove}>
            Delete person
          </button>
        )}
      </div>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {people.length === 0 && !error && (
        <p className="muted">No analyses yet. Analyze something first.</p>
      )}

      {timeline && (
        <>
          <h3>{timeline.person.name}'s mood over time</h3>
          <p className="muted">
            Line shows sentiment (−1 negative … +1 positive); dot colour shows the detected mood.
          </p>
          <div className="chart">
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={timeline.points} margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis
                  dataKey="occurred_at"
                  tickFormatter={(v: string) => new Date(v).toLocaleDateString()}
                />
                <YAxis domain={[-1, 1]} ticks={[-1, -0.5, 0, 0.5, 1]} />
                <ReferenceLine y={0} stroke="#9ca3af" />
                <Tooltip content={<PointTooltip />} />
                <Line
                  type="monotone"
                  dataKey="valence"
                  stroke="#6366f1"
                  strokeWidth={2}
                  dot={<MoodDot />}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {counts && (
            <div className="legend">
              {(Object.entries(counts) as [Emotion, number][]).map(([mood, n]) => (
                <span key={mood} className="chip" style={{ background: MOOD_META[mood].color }}>
                  {MOOD_META[mood].emoji} {MOOD_META[mood].label} × {n}
                </span>
              ))}
            </div>
          )}

          <ol className="history">
            {[...timeline.points].reverse().map((p) => (
              <li key={p.id}>
                <span>
                  {MOOD_META[p.mood].emoji} <strong>{p.mood_label}</strong> {pct(p.confidence)}
                </span>
                <span className="muted">
                  {' '}
                  · {fmtDate(p.occurred_at)} · {p.source_type}
                </span>
                <div className="muted excerpt">{p.excerpt.slice(0, 160)}</div>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  )
}
