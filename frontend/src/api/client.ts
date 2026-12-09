export type Emotion =
  | 'anger'
  | 'disgust'
  | 'fear'
  | 'joy'
  | 'neutral'
  | 'sadness'
  | 'surprise'

export interface Highlight {
  text: string
  emotion: Emotion
  score: number
}

export interface Segment extends Highlight {
  valence: number
}

export interface MoodResult {
  mood: Emotion
  mood_label: string
  confidence: number
  emotions: Record<Emotion, number>
  text_emotions: Record<Emotion, number>
  voice_emotions: Partial<Record<Emotion, number>> | null
  voice_weight: number
  voice_agrees: boolean | null
  sentiment: { negative: number; neutral: number; positive: number }
  valence: number
  highlights: Highlight[]
  segments: Segment[]
  explanation: { source: 'llm' | 'template'; text: string }
  transcript?: {
    language: string | null
    duration: number
    segments: { start: number; end: number; text: string }[]
  }
  metadata?: Record<string, string>
}

export interface Analysis {
  id: number
  person_id: number
  person_name: string
  source_type: 'text' | 'email' | 'chat' | 'audio'
  mood: Emotion
  mood_label: string
  confidence: number
  occurred_at: string
  created_at: string
  excerpt: string
  result: MoodResult
}

export interface AnalyzeResponse {
  analyses: Analysis[]
  speakers: string[]
  skipped: string[]
}

export interface Person {
  id: number
  name: string
  analysis_count: number
  latest_mood: Emotion | null
  latest_at: string | null
}

export interface TimelinePoint {
  id: number
  occurred_at: string
  source_type: string
  mood: Emotion
  mood_label: string
  confidence: number
  valence: number
  emotions: Record<Emotion, number>
  excerpt: string
}

export interface Timeline {
  person: Person
  points: TimelinePoint[]
}

export interface Health {
  status: string
  audio_enabled: boolean
  llm_enabled: boolean
}

export type SourceType = 'auto' | 'text' | 'chat' | 'email'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init)
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail))
        message = body.detail.map((d: { msg: string }) => d.msg).join('; ')
    } catch {
      /* non-JSON error body */
    }
    throw new Error(message)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

export const api = {
  health: () => request<Health>('/health'),

  analyzeText: (body: {
    text: string
    person?: string
    speaker?: string
    source_type: SourceType
    use_llm: boolean
  }) =>
    request<AnalyzeResponse>('/analyze/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),

  analyzeFile: (file: File, opts: { person?: string; speaker?: string; use_llm: boolean }) => {
    const form = new FormData()
    form.append('file', file)
    if (opts.person) form.append('person', opts.person)
    if (opts.speaker) form.append('speaker', opts.speaker)
    form.append('use_llm', String(opts.use_llm))
    return request<AnalyzeResponse>('/analyze/file', { method: 'POST', body: form })
  },

  people: () => request<Person[]>('/people'),
  timeline: (personId: number) => request<Timeline>(`/people/${personId}/timeline`),
  deletePerson: (personId: number) => request<void>(`/people/${personId}`, { method: 'DELETE' }),
}
