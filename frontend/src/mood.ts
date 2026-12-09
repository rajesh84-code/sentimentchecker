import type { Emotion } from './api/client'

export const MOOD_META: Record<Emotion, { emoji: string; color: string; label: string }> = {
  joy: { emoji: '😊', color: '#f5b700', label: 'Happy' },
  neutral: { emoji: '😐', color: '#8a94a6', label: 'Neutral' },
  sadness: { emoji: '😢', color: '#4a7fd6', label: 'Sad' },
  anger: { emoji: '😠', color: '#e04f3a', label: 'Angry' },
  fear: { emoji: '😟', color: '#8e5bd1', label: 'Anxious' },
  surprise: { emoji: '😮', color: '#1fb5a8', label: 'Surprised' },
  disgust: { emoji: '🤢', color: '#5d9c3a', label: 'Disgusted' },
}

export const EMOTION_ORDER: Emotion[] = [
  'joy',
  'neutral',
  'surprise',
  'sadness',
  'fear',
  'anger',
  'disgust',
]

export const pct = (v: number) => `${Math.round(v * 100)}%`
