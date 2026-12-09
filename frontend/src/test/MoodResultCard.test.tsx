import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { Analysis } from '../api/client'
import { MoodResultCard } from '../components/MoodResultCard'

const analysis: Analysis = {
  id: 1,
  person_id: 7,
  person_name: 'Alice',
  source_type: 'audio',
  mood: 'anger',
  mood_label: 'Angry / Frustrated',
  confidence: 0.81,
  occurred_at: '2024-12-03T15:15:00Z',
  created_at: '2024-12-03T15:15:00Z',
  excerpt: 'I am furious',
  result: {
    mood: 'anger',
    mood_label: 'Angry / Frustrated',
    confidence: 0.81,
    emotions: { anger: 0.81, disgust: 0.02, fear: 0.02, joy: 0.02, neutral: 0.1, sadness: 0.02, surprise: 0.01 },
    text_emotions: { anger: 0.8, disgust: 0.02, fear: 0.02, joy: 0.02, neutral: 0.1, sadness: 0.02, surprise: 0.02 },
    voice_emotions: { anger: 0.7, neutral: 0.1, joy: 0.1, sadness: 0.1 },
    voice_weight: 0.35,
    voice_agrees: true,
    sentiment: { negative: 0.8, neutral: 0.15, positive: 0.05 },
    valence: -0.75,
    highlights: [{ text: 'I am furious about this delay.', emotion: 'anger', score: 0.88 }],
    segments: [{ text: 'I am furious about this delay.', emotion: 'anger', score: 0.88, valence: -0.75 }],
    explanation: { source: 'llm', text: 'Comes across as upset.' },
  },
}

describe('MoodResultCard', () => {
  it('shows mood, explanation, voice tone and cues', () => {
    render(<MoodResultCard analysis={analysis} />)
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Alice: Angry / Frustrated')
    expect(screen.getByText(/81% confidence/)).toBeInTheDocument()
    expect(screen.getByText('Comes across as upset.')).toBeInTheDocument()
    expect(screen.getByText('AI explanation')).toBeInTheDocument()
    expect(screen.getByText(/Voice tone \(matches words\)/)).toBeInTheDocument()
    expect(screen.getByText(/furious about this delay/)).toBeInTheDocument()
  })

  it('toggles the sentence breakdown and links to the timeline', async () => {
    const onViewTimeline = vi.fn()
    render(<MoodResultCard analysis={analysis} onViewTimeline={onViewTimeline} />)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()

    await userEvent.click(screen.getByText(/Show sentence-by-sentence/))
    expect(screen.getByRole('table')).toBeInTheDocument()

    await userEvent.click(screen.getByText(/View Alice's timeline/))
    expect(onViewTimeline).toHaveBeenCalledWith(7)
  })
})
